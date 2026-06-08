import re
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone
from tasks.models import Task
from tasks.services import clear_dashboard_caches

class Command(BaseCommand):
    help = "Identify and repair incorrectly seeded due dates for active CEO tasks."

    def handle(self, *args, **options):
        today = timezone.localdate()
        tasks = Task.objects.filter(Q(title__startswith="Seed CEO Task ") | Q(title__startswith="CEO Task "))
        
        inspected = 0
        repaired = 0
        unchanged = 0
        
        for task in tasks:
            inspected += 1
            match = re.match(r"^(?:Seed\s+)?CEO Task (\d+)$", task.title)
            if not match:
                unchanged += 1
                continue
                
            index = int(match.group(1))
            
            if 1 <= index <= 15:
                # Legit overdue task (positions 80 to 94)
                correct_due = today - timedelta(days=index)
            else:
                # Future active task (positions 95 to 159)
                correct_due = today + timedelta(days=(index - 15) * 2)
                
            if task.due_date != correct_due:
                old_due = task.due_date
                task.due_date = correct_due
                task.save(update_fields=["due_date"])
                repaired += 1
                self.stdout.write(f"Repaired '{task.title}': {old_due} -> {correct_due}")
            else:
                unchanged += 1
                
        clear_dashboard_caches()
        self.stdout.write(self.style.SUCCESS(
            f"Audit complete. Tasks inspected: {inspected}, Tasks repaired: {repaired}, Tasks unchanged: {unchanged}"
        ))
