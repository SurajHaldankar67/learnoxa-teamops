from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
from core.services import log_action
from tasks.models import Task, TaskCompletion
from tasks.services import TaskService

class CompletionService:

    @staticmethod
    def user_can_complete_task(task, user):
        """
        Evaluates authorization boundaries for completing a specific task.
        Returns True if authorized, False otherwise. Does not raise exceptions.
        """
        if not user or not user.is_authenticated:
            return False

        # Rule 1 — CEO Oversight
        if user.username.lower() == "amit":
            return True

        # Rule 2 — Primary Assignee
        if task.assignee_id == user.id:
            return True

        # Rule 3 — Multi Assignee Support
        if task.assigned_to.filter(id=user.id).exists():
            return True

        # Rule 4 — Task Creator
        if task.created_by_id == user.id:
            return True

        # Rule 5 — Original Assigner
        if task.assigned_by_id == user.id:
            return True

        return False

    @staticmethod
    @transaction.atomic
    def create_completion(*, task, completed_by, start_time, end_time, completion_notes=""):
        """
        Creates a TaskCompletion record for a task.
        Ensures a completion record doesn't already exist, validates chronology,
        verifies upstream blockers, calculates duration, syncs Task attributes
        via TaskService, and records an audit log entry.
        """
        # Step 2 Requirement: Authorization must be checked BEFORE any other logic
        if not CompletionService.user_can_complete_task(task, completed_by):
            raise ValidationError("You are not authorized to complete this task.")

        # 1. Defensively prevent duplicate completions
        if TaskCompletion.objects.filter(task=task).exists():
            raise ValidationError("A completion record already exists for this task.")

        # 2. Enforce structural chronological boundary checks
        if end_time <= start_time:
            raise ValidationError("End time must be after start time.")

        # 3. Verify task dependency constraints are fully satisfied
        if task.blocked_by and task.blocked_by.status != "Completed":
            raise ValidationError(
                f"Cannot complete task. It is blocked by an uncompleted task: '{task.blocked_by.title}'"
            )

        # 4. Calculate exact duration fields safely
        delta = end_time - start_time
        duration_minutes = int(delta.total_seconds() // 60)

        # 5. Build, clean, and commit the TaskCompletion instance
        completion = TaskCompletion(
            task=task,
            completed_by=completed_by,
            start_time=start_time,
            end_time=end_time,
            duration_minutes=duration_minutes,
            completion_notes=completion_notes,
        )
        completion.full_clean()
        completion.save()

        # 6. Update reporting dates
        task.completion_date = timezone.localdate()
        task.save(update_fields=["completion_date"])

        # 7. Update status via central TaskService (handles notifications automatically)
        TaskService.update_status(
            task=task,
            status="Completed",
            updated_by=completed_by,
            remarks=completion_notes[:255] if completion_notes else "Task marked completed.",
        )

        # 8. Record system-wide audit telemetry track entry
        log_action(
            action="Task Completion Logged",
            user=completed_by,
            target=task.title,
            new_value=f"Duration: {duration_minutes} mins | Date: {task.completion_date}",
        )
        return completion

    @staticmethod
    @transaction.atomic
    def update_completion(*, completion, updated_by, start_time, end_time, completion_notes=""):
        """
        Modifies timeline metrics and metadata on an active completion record.
        """
        if end_time <= start_time:
            raise ValidationError("End time must be after start time.")

        task = completion.task
        old_value = (
            f"Duration: {completion.duration_minutes}m | Span: {completion.start_time} - {completion.end_time}"
        )

        delta = end_time - start_time
        duration_minutes = int(delta.total_seconds() // 60)

        completion.start_time = start_time
        completion.end_time = end_time
        completion.duration_minutes = duration_minutes
        completion.completion_notes = completion_notes
        completion.full_clean()
        completion.save()

        log_action(
            action="Task Completion Updated",
            user=updated_by,
            target=task.title,
            old_value=old_value,
            new_value=f"Duration: {duration_minutes}m | Span: {start_time} - {end_time}",
        )
        return completion

    @staticmethod
    @transaction.atomic
    def delete_completion(*, completion, deleted_by):
        """
        Safely removes a task completion entry tracking block.
        """
        task = completion.task
        historical_duration = completion.duration_minutes

        completion.delete()

        task.completion_date = None
        task.save(update_fields=["completion_date"])

        log_action(
            action="Task Completion Deleted",
            user=deleted_by,
            target=task.title,
            old_value=f"Removed tracking record that registered {historical_duration} operational minutes.",
        )

    @staticmethod
    def get_completion_report(task_id):
        """
        Fetches an active completion record payload matching the designated lookup ID.
        """
        try:
            return TaskCompletion.objects.select_related("task", "completed_by").get(task_id=task_id)
        except TaskCompletion.DoesNotExist:
            return None