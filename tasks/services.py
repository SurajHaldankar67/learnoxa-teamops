from django.db import transaction
from django.utils import timezone
from core.services import log_action
from core.services import notify_user
from tasks.dependency_service import DependencyService
from .models import Task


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
            weight_percentage=1,
            blocked_by=None,
            assigned_to_users=None,
            task_type="TEAM",
            created_by=None
    ):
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
            weight_percentage=weight_percentage,
            blocked_by=blocked_by
        )
        task.full_clean()
        task.save()

        # Use 'is not None' to allow clearing or passing empty lists safely
        if assigned_to_users is not None:
            task.assigned_to.set(assigned_to_users)

        # Map assigned usernames into the log string. Fallback to primary if co-assignees are empty.
        assigned_names = ", ".join(
            user.username for user in task.assigned_to.all()
        )
        if not assigned_names and assignee:
            assigned_names = assignee.username

        log_action(
            action="Task Created",
            user=assigned_by,
            target=task.title,
            new_value=f"Assigned to: {assigned_names}"
        )

        # Primary assignee notification
        if assignee:
            notify_user(assignee, f"New task assigned: {task.title}")

        # Notify multi-user co-assignees (excluding primary assignee to prevent duplicate alerts)
        if assigned_to_users is not None:
            for user in assigned_to_users:
                if assignee and user.id != assignee.id:
                    notify_user(user, f"New task assigned: {task.title}")

        return task

    @staticmethod
    @transaction.atomic
    def update_task(*, task, updated_by, **fields):
        old_value = (
            f"{task.title} | {task.status} | "
            f"{task.priority} | "
            f"{task.assignee_id} | "
            f"{task.due_date}"
        )

        # Pop assigned_to from fields to avoid setattr type crashes on the ManyToMany field relation
        assigned_to_users = fields.pop("assigned_to", None)

        for field, value in fields.items():
            setattr(task, field, value)
        task.full_clean()
        task.save()

        # Safe update for the ManyToMany field relation if provided (supports clearing fields)
        if assigned_to_users is not None:
            task.assigned_to.set(assigned_to_users)

        log_action(
            action="Task Updated",
            user=updated_by,
            target=task.title,
            old_value=old_value,
            new_value=(
                f"{task.title} | {task.status} | {task.priority} | "
                f"{task.assignee_id} | {task.due_date}"
            ),
        )

        # Primary assignee notification
        if task.assignee:
            notify_user(task.assignee, f"Task updated: {task.title}")

        # Notify multi-user co-assignees (safely avoiding duplication with primary assignee)
        for user in task.assigned_to.all():
            if not task.assignee or user.id != task.assignee_id:
                notify_user(user, f"Task updated: {task.title}")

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

        if status == "In Progress" and not task.start_date:
            task.start_date = timezone.localdate()

        if status == "Completed":
            task.completion_date = timezone.localdate()
        else:
            task.completion_date = None

        if remarks is not None:
            task.remarks = remarks

        task.full_clean()
        task.save()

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