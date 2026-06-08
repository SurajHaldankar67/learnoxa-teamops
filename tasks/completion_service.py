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
        from accounts.utils import is_ceo
        if is_ceo(user):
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
    def create_completion(
        *,
        task,
        completed_by,
        completion_notes="",
        outcome_notes="",
        evidence_upload=None,
        start_time=None,
        end_time=None,
        duration_minutes=None,
    ):
        """
        Creates a TaskCompletion record for a task.
        Ensures a completion record doesn't already exist, verifies upstream blockers,
        syncs Task attributes via TaskService, and records an audit log entry.
        """
        # Step 2 Requirement: Authorization must be checked BEFORE any other logic
        if not CompletionService.user_can_complete_task(task, completed_by):
            raise ValidationError("You are not authorized to complete this task.")

        # 1. Defensively prevent duplicate completions
        if TaskCompletion.objects.filter(task=task).exists():
            raise ValidationError("A completion record already exists for this task.")

        # 3. Verify task dependency constraints are fully satisfied
        if task.blocked_by and task.blocked_by.status != "Completed":
            raise ValidationError(
                f"Cannot complete task. It is blocked by an uncompleted task: '{task.blocked_by.title}'"
            )

        # 7. Update status via central TaskService (handles timestamps and notifications)
        TaskService.update_status(
            task=task,
            status="Completed",
            updated_by=completed_by,
            remarks=completion_notes[:255] if completion_notes else "Task marked completed.",
        )

        task.refresh_from_db()

        # 5. Build, clean, and commit the TaskCompletion instance
        completion = TaskCompletion(
            task=task,
            completed_by=completed_by,
            start_time=task.started_at,
            end_time=task.completed_at,
            duration_minutes=task.duration_minutes,
            completion_notes=completion_notes,
            outcome_notes=outcome_notes,
            evidence_upload=evidence_upload,
        )
        completion.full_clean()
        completion.save()

        # 8. Record system-wide audit telemetry track entry
        log_action(
            action="Task Completion Logged",
            user=completed_by,
            target=task.title,
            new_value=f"Duration: {task.duration_minutes} mins | Date: {task.completion_date}",
        )
        return completion

    @staticmethod
    @transaction.atomic
    def update_completion(*, completion, updated_by, completion_notes="", outcome_notes="", evidence_upload=None):
        """
        Modifies timeline metrics and metadata on an active completion record.
        """
        task = completion.task
        old_value = (
            f"Notes: {completion.completion_notes} | Outcome: {completion.outcome_notes}"
        )

        completion.completion_notes = completion_notes
        completion.outcome_notes = outcome_notes
        if evidence_upload is not None:
            completion.evidence_upload = evidence_upload
            
        completion.full_clean()
        completion.save()

        log_action(
            action="Task Completion Updated",
            user=updated_by,
            target=task.title,
            old_value=old_value,
            new_value=f"Notes: {completion_notes} | Outcome: {outcome_notes}",
        )
        from tasks.services import clear_dashboard_caches
        clear_dashboard_caches()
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
        from tasks.services import clear_dashboard_caches
        clear_dashboard_caches()

    @staticmethod
    def get_completion_report(task_id):
        """
        Fetches an active completion record payload matching the designated lookup ID.
        """
        try:
            return TaskCompletion.objects.select_related("task", "completed_by").get(task_id=task_id)
        except TaskCompletion.DoesNotExist:
            return None