from django.db import models
from tasks.models import Task
from dashboard.models import ProjectReadiness

class ReadinessService:
    @staticmethod
    def evaluate_project_readiness():
        # 1. Fetch CEO readiness checklist and confirmation
        readiness, _created = ProjectReadiness.objects.get_or_create(id=1)
        checklist_complete = readiness.all_checklist_items_done
        ceo_confirmation = readiness.confirmed_ready

        # 2. Evaluate tasks by priority
        all_tasks = Task.objects.team_tasks()
        
        # Priority completion metrics helper
        def get_completion_percentage(priority_name):
            tasks = all_tasks.filter(priority=priority_name)
            total = tasks.count()
            if total == 0:
                return 100
            completed = tasks.completed().count()
            return round((completed / total) * 100)

        critical_completion = get_completion_percentage("Critical")
        high_completion = get_completion_percentage("High")
        medium_completion = get_completion_percentage("Medium")
        low_completion = get_completion_percentage("Low")

        # Unfinished Critical tasks
        critical_tasks = all_tasks.filter(priority="Critical")
        unfinished_critical_tasks = critical_tasks.active()
        unfinished_critical_count = unfinished_critical_tasks.count()

        # Blocked Critical tasks
        blocked_critical_count = critical_tasks.filter(status="Blocked").count()

        # Critical dependencies check
        # Check if any Critical task has a dependency that is not completed
        unresolved_dependencies = critical_tasks.filter(
            blocked_by__isnull=False
        ).exclude(
            blocked_by__status="Completed"
        )
        critical_dependencies_unresolved = unresolved_dependencies.exists()
        unresolved_dependency_count = unresolved_dependencies.count()

        # Task readiness is met if no unfinished critical, no blocked critical, and all critical dependencies resolved
        task_readiness = (
            unfinished_critical_count == 0
            and blocked_critical_count == 0
            and not critical_dependencies_unresolved
        )

        # go_signal is true if task_readiness AND checklist_complete AND ceo_confirmation are all True
        go_signal = task_readiness and checklist_complete and ceo_confirmation

        # Compile detailed reasons for NO GO status
        reasons = []
        if not go_signal:
            if unfinished_critical_count > 0:
                reasons.append(f"{unfinished_critical_count} Critical Task{'s' if unfinished_critical_count > 1 else ''} Incomplete")
            if blocked_critical_count > 0:
                reasons.append(f"{blocked_critical_count} Critical Task{'s' if blocked_critical_count > 1 else ''} Blocked")
            if critical_dependencies_unresolved:
                reasons.append(f"{unresolved_dependency_count} Critical Dependency Task{'s' if unresolved_dependency_count > 1 else ''} Incomplete")
            if not checklist_complete:
                reasons.append("CEO Checklist Incomplete")
            if not ceo_confirmation:
                reasons.append("CEO Confirmation Missing")

        return {
            "task_readiness": task_readiness,
            "ceo_confirmation": ceo_confirmation,
            "checklist_complete": checklist_complete,
            "critical_completion": critical_completion,
            "high_completion": high_completion,
            "medium_completion": medium_completion,
            "low_completion": low_completion,
            "go_signal": go_signal,
            "reasons": reasons,
        }
