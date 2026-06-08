from django.core.exceptions import ValidationError
from django.db import transaction

from core.services import log_action
from core.services import notify_user
from tasks.models import TaskFollowUp


class FollowUpService:
    @staticmethod
    @transaction.atomic
    def create_follow_up(*, task, follow_up_by, follow_up_text):
        from accounts.utils import is_ceo
        if not is_ceo(follow_up_by):
            raise ValidationError("Only the CEO can add follow-up notes.")

        if task.status != "Completed":
            raise ValidationError("Follow-up notes can only be added after task completion.")

        follow_up = TaskFollowUp.objects.create(
            task=task,
            follow_up_by=follow_up_by,
            follow_up_text=follow_up_text,
        )

        log_action(
            action="Task Follow-Up Added",
            user=follow_up_by,
            target=task.title,
            new_value=follow_up_text[:255],
        )

        assignees = set(task.assigned_to.all())
        if task.assignee:
            assignees.add(task.assignee)

        for user in assignees:
            notify_user(user, f"CEO added a follow-up note on: {task.title}")

        return follow_up
