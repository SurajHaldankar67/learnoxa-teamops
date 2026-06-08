import re
from django.core.management.base import BaseCommand
from django.db.models import Q
from tasks.models import Task
from core.models import AuditLog, SimpleNotification
from tasks.utils import normalize_seed_title
from tasks.services import clear_dashboard_caches

class Command(BaseCommand):
    help = "Scan database and remove 'Seed' prefix from seeded task titles, notifications, and audit logs."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Perform a dry run without saving changes to the database.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        if dry_run:
            self.stdout.write(self.style.WARNING("--- DRY RUN MODE ---"))

        # Helper to normalize text in messages/audits
        def normalize_text(text):
            if not text:
                return text
            return re.sub(
                r"\bSeed\s+(CEO\s+Task\s+\d+|Self\s+Task\s+\w+\s+\d+)\b",
                lambda m: m.group(1),
                text,
                flags=re.IGNORECASE
            )

        # 1. Update Task Titles
        tasks = Task.objects.filter(title__startswith="Seed ")
        task_updates = []
        for task in tasks:
            new_title = normalize_seed_title(task.title)
            if new_title != task.title:
                task_updates.append((task, task.title, new_title))

        self.stdout.write(f"Tasks scanned: {Task.objects.count()}")
        self.stdout.write(f"Tasks to update: {len(task_updates)}")
        self.stdout.write("")

        for task, old_title, new_title in task_updates:
            self.stdout.write(f"{old_title}\n→ {new_title}\n")
            if not dry_run:
                task.title = new_title
                task.save(update_fields=["title"])

        # 2. Update SimpleNotifications
        notifications = SimpleNotification.objects.filter(message__icontains="Seed ")
        notification_updates = []
        for notif in notifications:
            new_message = normalize_text(notif.message)
            if new_message != notif.message:
                notification_updates.append((notif, notif.message, new_message))

        self.stdout.write(f"Notifications scanned: {SimpleNotification.objects.count()}")
        self.stdout.write(f"Notifications to update: {len(notification_updates)}")
        self.stdout.write("")

        for notif, old_msg, new_msg in notification_updates:
            self.stdout.write(f"Notification [{notif.id}]: {old_msg}\n→ {new_msg}\n")
            if not dry_run:
                notif.message = new_msg
                notif.save(update_fields=["message"])

        # 3. Update AuditLogs
        audit_logs = AuditLog.objects.filter(
            Q(target__icontains="Seed ") | Q(old_value__icontains="Seed ") | Q(new_value__icontains="Seed ")
        )
        audit_updates = []
        for audit in audit_logs:
            new_target = normalize_text(audit.target)
            new_old_val = normalize_text(audit.old_value)
            new_new_val = normalize_text(audit.new_value)
            if new_target != audit.target or new_old_val != audit.old_value or new_new_val != audit.new_value:
                audit_updates.append((audit, (audit.target, audit.old_value, audit.new_value), (new_target, new_old_val, new_new_val)))

        self.stdout.write(f"Audit logs scanned: {AuditLog.objects.count()}")
        self.stdout.write(f"Audit logs to update: {len(audit_updates)}")
        self.stdout.write("")

        for audit, old_vals, new_vals in audit_updates:
            self.stdout.write(f"AuditLog [{audit.id}]:")
            if old_vals[0] != new_vals[0]:
                self.stdout.write(f"  Target: {old_vals[0]} → {new_vals[0]}")
            if old_vals[1] != new_vals[1]:
                self.stdout.write(f"  Old Value: {old_vals[1]} → {new_vals[1]}")
            if old_vals[2] != new_vals[2]:
                self.stdout.write(f"  New Value: {old_vals[2]} → {new_vals[2]}")
            self.stdout.write("")

            if not dry_run:
                audit.target = new_vals[0]
                audit.old_value = new_vals[1]
                audit.new_value = new_vals[2]
                audit.save(update_fields=["target", "old_value", "new_value"])

        if not dry_run:
            clear_dashboard_caches()
            self.stdout.write(self.style.SUCCESS("Database repair successfully completed."))
        else:
            self.stdout.write(self.style.WARNING("Dry run complete. No database changes were saved."))
