from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError
from core.services import log_action
from core.services import notify_user
from tasks.dependency_service import DependencyService
from .models import Task


def clear_dashboard_caches():
    from django.core.cache import cache
    from django.contrib.auth.models import User
    cache.delete("project_progress")
    cache.delete("team_progress_Operations")
    cache.delete("team_progress_Technical")
    for u in User.objects.filter(is_active=True):
        cache.delete(f"member_progress_{u.id}")


class TaskService:
    @staticmethod
    @transaction.atomic
    def create_task(
            *,
            title,
            description,
            assignee,
            assigned_by,
            team,
            due_date,
            priority="Medium",
            blocked_by=None,
            assigned_to_users=None,
            task_type="TEAM",
            created_by=None
    ):
        # Service-level validation for member task creation
        creator = created_by or assigned_by
        from accounts.utils import is_ceo
        if creator and not is_ceo(creator):
            if assignee != creator:
                raise ValidationError("Members can only assign tasks to themselves.")
            if task_type != Task.PERSONAL:
                raise ValidationError("Member-created tasks must be Personal tasks.")
            if assigned_to_users is not None:
                assigned_list = list(assigned_to_users)
                if assigned_list and (len(assigned_list) > 1 or assigned_list[0] != creator):
                    raise ValidationError("Members cannot assign tasks to other users.")

        # Initialize and save the standard fields first
        task = Task(
            task_type=task_type,
            title=title,
            description=description,
            assignee=assignee,
            assigned_by=assigned_by,
            created_by=created_by or assigned_by,
            team=team,
            due_date=due_date,
            priority=priority,
            blocked_by=blocked_by
        )
        
        # System-owned fields for creation and assignment
        if assignee:
            task.assigned_at = timezone.now()

        task.full_clean()
        task.save()

        # Use 'is not None' to allow clearing or passing empty lists safely
        if assigned_to_users is not None:
            task.assigned_to.set(assigned_to_users)
            if not task.assigned_at and task.assigned_to.exists():
                task.assigned_at = timezone.now()
                task.save(update_fields=["assigned_at"])

        # Map assigned usernames into the log string. Fallback to primary if co-assignees are empty.
        assigned_names = ", ".join(
            user.username for user in task.assigned_to.all()
        )
        if not assigned_names and assignee:
            assigned_names = assignee.username

        log_action(
            action="TASK_CREATED",
            user=assigned_by,
            target=task.title,
            new_value=f"Assigned to: {assigned_names}"
        )

        if task.assigned_at:
            log_action(
                action="TASK_ASSIGNED",
                user=assigned_by,
                target=task.title,
                new_value=f"Assigned to: {assigned_names}"
            )

        # Primary assignee notification with TASK_ASSIGNMENT_NOTIFICATION tag
        if assignee:
            notify_user(assignee, f"TASK_ASSIGNMENT_NOTIFICATION: New task assigned: {task.title}")

        # Notify multi-user co-assignees with TASK_ASSIGNMENT_NOTIFICATION tag
        if assigned_to_users is not None:
            for user in assigned_to_users:
                if assignee and user.id != assignee.id:
                    notify_user(user, f"TASK_ASSIGNMENT_NOTIFICATION: New task assigned: {task.title}")

        clear_dashboard_caches()
        return task

    @staticmethod
    @transaction.atomic
    def update_task(*, task, updated_by, **fields):
        # Prevent manual/tampered timestamp writes - reject all input for these fields
        for tf in ["created_at", "assigned_at", "started_at", "completed_at", "updated_at"]:
            fields.pop(tf, None)

        # Fetch old assigned users prior to any updates
        old_assigned = ", ".join(user.username for user in task.assigned_to.all())
        if not old_assigned and task.assignee:
            old_assigned = task.assignee.username

        old_value = (
            f"{task.title} | {task.status} | "
            f"{task.priority} | "
            f"{task.assignee_id} | "
            f"{task.due_date} | "
            f"Assigned to: {old_assigned}"
        )

        old_assignee = task.assignee
        old_co_assignees = set(task.assigned_to.all())

        # Pop assigned_to from fields to avoid setattr type crashes on the ManyToMany field relation
        assigned_to_users = fields.pop("assigned_to", None)

        # Service-level validation for member task updates (Defense-in-Depth)
        from accounts.utils import is_ceo
        if updated_by and not is_ceo(updated_by):
            if (
                task.created_by_id != updated_by.id
                or task.assigned_by_id != updated_by.id
                or task.assignee_id != updated_by.id
            ):
                raise ValidationError("You are not authorized to update this task.")

            new_assignee = fields.get("assignee")
            if new_assignee is not None and new_assignee != updated_by:
                raise ValidationError("Members can only assign tasks to themselves.")

            if assigned_to_users is not None:
                assigned_list = list(assigned_to_users)
                if assigned_list and (len(assigned_list) > 1 or assigned_list[0] != updated_by):
                    raise ValidationError("Members cannot assign tasks to other users.")

            new_task_type = fields.get("task_type")
            if new_task_type is not None and new_task_type != Task.PERSONAL:
                raise ValidationError("Member-created tasks must be Personal tasks.")

        for field, value in fields.items():
            setattr(task, field, value)

        new_assignee = task.assignee

        # Detect reassignment change
        reassigned = False
        if new_assignee != old_assignee:
            reassigned = True

        task.full_clean()
        task.save()

        # Safe update for the ManyToMany field relation if provided (supports clearing fields)
        if assigned_to_users is not None:
            if set(assigned_to_users) != old_co_assignees:
                reassigned = True
            task.assigned_to.set(assigned_to_users)

        new_assigned = ", ".join(user.username for user in task.assigned_to.all())
        if not new_assigned and task.assignee:
            new_assigned = task.assignee.username

        if reassigned:
            task.assigned_at = timezone.now()
            task.save(update_fields=["assigned_at"])
            
            # Log structured TASK_REASSIGNED event
            log_action(
                action="TASK_REASSIGNED",
                user=updated_by,
                target=task.title,
                old_value=f"Old Assignee: {old_assigned}",
                new_value=f"New Assignee: {new_assigned} | Changed By: {updated_by.username} | Timestamp: {task.assigned_at}"
            )
            
            # Reassignment notifications
            if task.assignee:
                notify_user(task.assignee, f"TASK_REASSIGNMENT_NOTIFICATION: Task reassigned: {task.title}")
            for user in task.assigned_to.all():
                if not task.assignee or user.id != task.assignee_id:
                    notify_user(user, f"TASK_REASSIGNMENT_NOTIFICATION: Task reassigned: {task.title}")
        else:
            log_action(
                action="Task Updated",
                user=updated_by,
                target=task.title,
                old_value=old_value,
                new_value=(
                    f"{task.title} | {task.status} | {task.priority} | "
                    f"{task.assignee_id} | {task.due_date} | "
                    f"Assigned to: {new_assigned}"
                ),
            )

            # Standard notifications
            if task.assignee:
                notify_user(task.assignee, f"Task updated: {task.title}")
            for user in task.assigned_to.all():
                if not task.assignee or user.id != task.assignee_id:
                    notify_user(user, f"Task updated: {task.title}")

        clear_dashboard_caches()
        return task

    @staticmethod
    @transaction.atomic
    def update_status(
            *,
            task,
            status,
            updated_by,
            remarks=None
    ):
        if status not in dict(Task.STATUS_CHOICES):
            raise ValueError("Invalid task status.")

        unresolved = DependencyService.unresolved_dependency(task)
        if status == "In Progress" and unresolved:
            raise ValueError(
                f"Cannot start. Waiting on: {unresolved.title}"
            )
        if status == "Completed" and unresolved:
            raise ValueError(
                f"Cannot complete. Waiting on: {unresolved.title}"
            )

        old_status = task.status
        task.status = status

        started_now = False
        completed_now = False
        reopened_now = False

        if status == "In Progress" and not task.started_at:
            task.started_at = timezone.now()
            task.start_date = timezone.localdate()
            started_now = True

        if status == "Completed":
            # If completed directly from Pending/Blocked, set started_at to now
            if not task.started_at:
                task.started_at = timezone.now()
                task.start_date = timezone.localdate()
                started_now = True
            task.completed_at = timezone.now()
            task.completion_date = timezone.localdate()
            completed_now = True
        elif old_status == "Completed" and status != "Completed":
            task.completed_at = None
            task.completion_date = None
            reopened_now = True

        if remarks is not None:
            task.remarks = remarks

        task.full_clean()
        task.save()

        # Log appropriate lifecycle event
        if started_now:
            log_action(
                action="TASK_STARTED",
                user=updated_by,
                target=task.title,
                old_value=old_status,
                new_value="In Progress"
            )
        
        if completed_now:
            import json
            payload = {
                "event": "TASK_COMPLETED",
                "task_id": task.id,
                "completed_by": updated_by.username,
                "started_at": str(task.started_at),
                "completed_at": str(task.completed_at),
                "duration_minutes": task.duration_minutes
            }
            log_action(
                action="TASK_COMPLETED",
                user=updated_by,
                target=task.title,
                old_value=old_status,
                new_value=json.dumps(payload)
            )

        if reopened_now:
            log_action(
                action="TASK_REOPENED",
                user=updated_by,
                target=task.title,
                old_value=old_status,
                new_value=status
            )

        if not (started_now or completed_now or reopened_now):
            log_action(
                action="Task Status Updated",
                user=updated_by,
                target=task.title,
                old_value=old_status,
                new_value=status
            )

        # Protect against a missing/None assignee when generating unique sets
        all_assignees = set(task.assigned_to.all())
        if task.assignee:
            all_assignees.add(task.assignee)

        if status == "Blocked":
            if task.assigned_by:
                notify_user(task.assigned_by, f"Task blocked: {task.title}")
            for user in all_assignees:
                notify_user(user, f"Task blocked: {task.title}")

        elif status == "Completed":
            for user in all_assignees:
                notify_user(user, f"Task completed: {task.title}")

            # Broadcast notification to downstream blockees
            for blocked_task in task.blocking_tasks.exclude(status="Completed"):
                if blocked_task.assignee:
                    notify_user(
                        blocked_task.assignee,
                        f"Dependency completed. You can start: {blocked_task.title}",
                    )
        else:
            for user in all_assignees:
                notify_user(user, f"{task.title} status changed to {status}")

        clear_dashboard_caches()
        return task

    @staticmethod
    @transaction.atomic
    def complete_task(
            *,
            task,
            completed_by
    ):
        return TaskService.update_status(
            task=task,
            status="Completed",
            updated_by=completed_by,
            remarks=task.remarks,
        )

    @staticmethod
    @transaction.atomic
    def block_task(
            *,
            task,
            blocked_by_user,
            remarks=None
    ):
        old_status = task.status
        task.status = "Blocked"
        if remarks:
            task.remarks = remarks
        task.save()

        log_action(
            action="Task Blocked",
            user=blocked_by_user,
            target=task.title,
            old_value=old_status,
            new_value="Blocked"
        )

        if task.assigned_by:
            notify_user(
                task.assigned_by,
                f"Task blocked: {task.title}"
            )

        # Apply identical protective set collection logic here
        all_assignees = set(task.assigned_to.all())
        if task.assignee:
            all_assignees.add(task.assignee)

        for user in all_assignees:
            notify_user(user, f"Task blocked: {task.title}")

        clear_dashboard_caches()
        return task

    @staticmethod
    @transaction.atomic
    def delete_task(*, task, deleted_by):
        title = task.title
        task.delete()
        log_action(
            action="Task Deleted",
            user=deleted_by,
            target=title,
        )
        clear_dashboard_caches()