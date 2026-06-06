from django.db import transaction
from django.contrib.auth.models import User
from core.services import log_action
from core.services import notify_user
from .models import TaskComment


class CommentService:
    @staticmethod
    @transaction.atomic
    def add_comment(*, task, author, text):
        """
        Creates a contextual comment on a task and broadcasts notifications
        to all unique stakeholders involved, utilizing ID evaluation to
        ensure strict stability across concurrent database transactions.
        """
        if not text or not text.strip():
            raise ValueError("Comment text cannot be empty.")

        # Instantiate and save the comment
        comment = TaskComment(
            task=task,
            author=author,
            text=text.strip()
        )
        comment.full_clean()
        comment.save()

        # Log system action
        log_action(
            action="Comment Added",
            user=author,
            target=task.title,
            new_value=f"Comment ID {comment.id} added by {author.username}"
        )

        # Collect unique user IDs defensively to avoid ORM hash variations
        stakeholder_ids = set()

        if task.assigned_by_id:
            stakeholder_ids.add(task.assigned_by_id)

        if task.assignee_id:
            stakeholder_ids.add(task.assignee_id)

        for user in task.assigned_to.all():
            stakeholder_ids.add(user.id)

        # Exclude the author from receiving a notification about their own comment
        stakeholder_ids.discard(author.id)

        # Evaluate and broadcast notifications
        if stakeholder_ids:
            stakeholders = User.objects.filter(id__in=stakeholder_ids)
            for user in stakeholders:
                notify_user(
                    user,
                    f"New comment on '{task.title}' by {author.username}: {comment.text[:30]}..."
                )

        return comment

    @staticmethod
    @transaction.atomic
    def delete_comment(*, comment, deleted_by):
        """
        Deletes a specific comment instance and tracks it via the central audit log.
        """
        task = comment.task
        comment_id = comment.id
        author_username = comment.author.username

        comment.delete()

        log_action(
            action="Comment Deleted",
            user=deleted_by,
            target=task.title,
            old_value=f"Comment ID {comment_id} by {author_username}"
        )