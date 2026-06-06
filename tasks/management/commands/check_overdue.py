from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.services import log_action, notify_user
from tasks.models import Task


class Command(BaseCommand):
    help = "Notify assignees and CEO about overdue incomplete tasks."

    def handle(self, *args, **options):
        today = timezone.localdate()
        overdue_tasks = Task.objects.filter(
            due_date__lt=today,
            status__in=["Pending", "In Progress", "Blocked"]
        ).prefetch_related("assigned_to").select_related("assignee")

        count = 0
        for task in overdue_tasks:
            # Consolidate primary assignee and multi-assigned team members cleanly
            recipients = set()
            if task.assignee:
                recipients.add(task.assignee)
            for user in task.assigned_to.all():
                recipients.add(user)

            # Broadcast system alert signals across all target stakeholder channels
            for user in recipients:
                notify_user(
                    user=user,
                    message=f"CRITICAL OVERDUE ALERT: Task '{task.title}' was due on {task.due_date}."
                )
            count += 1

        self.stdout.write(self.style.SUCCESS(f"Successfully processed {count} overdue task alert cycles."))
