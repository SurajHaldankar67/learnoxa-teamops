from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.services import log_action, notify_user
from tasks.models import Task


class Command(BaseCommand):
    help = "Notify assignees and CEO about overdue incomplete tasks."

    def handle(self, *args, **options):
        from accounts.utils import get_ceo_user
        ceo = get_ceo_user()
        overdue_tasks = Task.objects.overdue().prefetch_related("assigned_to").select_related("assignee")

        count = 0
        for task in overdue_tasks:
            recipients = set()
            if task.assignee:
                recipients.add(task.assignee)
            for user in task.assigned_to.all():
                recipients.add(user)
            if ceo:
                recipients.add(ceo)

            for user in recipients:
                notify_user(
                    user=user,
                    message=f"CRITICAL OVERDUE ALERT: Task '{task.title}' was due on {task.due_date}."
                )
            log_action(
                action="Overdue Task Detected",
                user=None,
                target=task.title,
                new_value=f"Due date: {task.due_date}",
            )
            count += 1

        self.stdout.write(self.style.SUCCESS(f"Successfully processed {count} overdue task alert cycles."))
