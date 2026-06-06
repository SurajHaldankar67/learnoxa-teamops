from tasks.models import Task


class DependencyService:
    @staticmethod
    def unresolved_dependency(task):
        if task.blocked_by and task.blocked_by.status != "Completed":
            return task.blocked_by
        return None

    @classmethod
    def can_start(cls, task):
        return cls.unresolved_dependency(task) is None

    @classmethod
    def can_complete(cls, task):
        return cls.unresolved_dependency(task) is None

    @staticmethod
    def get_blocked_tasks():
        return Task.objects.filter(blocked_by__isnull=False).select_related(
            "assignee", "blocked_by"
        )

    @staticmethod
    def get_launch_blockers():
        return (
            Task.objects.filter(blocked_by__isnull=False)
            .exclude(blocked_by__status="Completed")
            .select_related("assignee", "blocked_by")
        )

    @staticmethod
    def get_critical_tasks():
        return Task.objects.filter(priority="Critical").select_related("assignee")

    @staticmethod
    def get_critical_blockers():
        return (
            Task.objects.filter(priority="Critical", blocked_by__isnull=False)
            .exclude(blocked_by__status="Completed")
            .select_related("assignee", "blocked_by")
        )

    @staticmethod
    def dependency_chain(task):
        chain = []
        current = task
        seen = set()
        while current.blocked_by and current.blocked_by_id not in seen:
            chain.append(current.blocked_by)
            seen.add(current.blocked_by_id)
            current = current.blocked_by
        return chain
