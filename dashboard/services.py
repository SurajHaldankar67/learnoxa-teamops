from datetime import timedelta

from django.contrib.auth.models import User
from django.db import models
from django.db.models import Sum
from django.utils import timezone
from django.core.cache import cache

from dashboard.models import ProjectReadiness
from tasks.models import Task


PROJECT_TASK_WEIGHT = 70
READINESS_CHECKLIST_WEIGHT = 30


def get_or_create_readiness():

    readiness, _created = ProjectReadiness.objects.get_or_create(
        id=1
    )

    return readiness


def calculate_project_progress():
    val = cache.get("project_progress")
    if val is not None:
        return val

    total = Task.objects.team_tasks().count()
    if total == 0:
        result = 0
    else:
        completed = Task.objects.team_tasks().completed().count()
        result = round((completed / total) * 100)
    cache.set("project_progress", result, 300)
    return result


def calculate_team_progress(
    team_name
):
    cache_key = f"team_progress_{team_name}"
    val = cache.get(cache_key)
    if val is not None:
        return val

    total = Task.objects.team_tasks().filter(team=team_name).count()
    if total == 0:
        result = 0
    else:
        completed = Task.objects.team_tasks().completed().filter(team=team_name).count()
        result = round((completed / total) * 100)
    cache.set(cache_key, result, 300)
    return result


def calculate_member_progress(
    user
):
    cache_key = f"member_progress_{user.id}"
    val = cache.get(cache_key)
    if val is not None:
        return val

    user_tasks = Task.objects.filter(
        models.Q(assignee=user) | models.Q(assigned_to=user)
    ).distinct()
    total = user_tasks.count()
    if total == 0:
        result = 0
    else:
        completed = user_tasks.filter(status="Completed").count()
        result = round((completed / total) * 100)
    cache.set(cache_key, result, 300)
    return result


def get_member_task_queryset(user):

    return Task.objects.filter(
        models.Q(assignee=user) | models.Q(assigned_to=user)
    ).distinct()


def calculate_primary_member_progress(
    user
):
    user_tasks = Task.objects.filter(assignee=user)
    total = user_tasks.count()
    if total == 0:
        return 0

    completed = user_tasks.filter(status="Completed").count()
    return round((completed / total) * 100)


def calculate_readiness_score():

    readiness = get_or_create_readiness()

    project_progress = calculate_project_progress()

    checklist_progress = readiness.checklist_percentage

    return round(
        (
            project_progress
            * PROJECT_TASK_WEIGHT
            +
            checklist_progress
            * READINESS_CHECKLIST_WEIGHT
        )
        / 100
    )


def get_unresolved_dependency_count():

    return Task.objects.filter(
        blocked_by__isnull=False
    ).exclude(
        blocked_by__status="Completed"
    ).count()


def get_critical_path_tasks():
    return Task.objects.team_tasks().critical_path().select_related(
        "assignee",
        "assigned_by",
        "blocked_by"
    )


def check_go_status():
    from tasks.readiness_service import ReadinessService
    res = ReadinessService.evaluate_project_readiness()
    is_go = res["go_signal"]

    return {
        "is_go": is_go,
        "label": "GO" if is_go else "NO GO",
        "task_readiness": res["task_readiness"],
        "checklist_done": res["checklist_complete"],
        "ceo_confirmed": res["ceo_confirmation"],
        "critical_completion": res["critical_completion"],
        "high_completion": res["high_completion"],
        "medium_completion": res["medium_completion"],
        "low_completion": res["low_completion"],
        "reasons": res["reasons"],
    }


def get_action_center_counts():

    today = timezone.localdate()
    tomorrow = today + timedelta(
        days=1
    )

    overdue_count = Task.objects.team_tasks().overdue().count()

    blocked_count = Task.objects.team_tasks().filter(
        status="Blocked"
    ).count()

    due_tomorrow_count = Task.objects.team_tasks().active().filter(
        due_date=tomorrow
    ).count()

    critical_path_count = get_critical_path_tasks().count()

    return {
        "overdue_count": overdue_count,
        "blocked_count": blocked_count,
        "due_tomorrow_count": due_tomorrow_count,
        "critical_path_count": critical_path_count,
    }


def get_team_progress_cards():

    from accounts.utils import get_ceo_user
    ceo = get_ceo_user()
    users_qs = User.objects.filter(is_active=True)
    if ceo:
        users_qs = users_qs.exclude(id=ceo.id)
    else:
        users_qs = users_qs.exclude(username__iexact="amit")
    users = users_qs.select_related("team_member")

    cards = []
    # Optimize to fetch all tasks once to prevent N+1 query loop
    # Exclude PERSONAL tasks from CEO dashboard widget
    all_tasks = list(Task.objects.team_tasks().prefetch_related("assigned_to"))

    for user in users:
        assigned = 0
        completed = 0
        blocked = 0
        for task in all_tasks:
            is_involved = (task.assignee_id == user.id) or any(co.id == user.id for co in task.assigned_to.all())
            if is_involved:
                assigned += 1
                if task.status == "Completed":
                    completed += 1
                elif task.status == "Blocked":
                    blocked += 1

        # Avoid N+1 query loop by calculating progress locally
        progress = round((completed / assigned) * 100) if assigned > 0 else 0

        cards.append(
            {
                "user": user,
                "progress": progress,
                "assigned": assigned,
                "completed": completed,
                "blocked": blocked,
            }
        )

    return cards


def get_member_stats(
    user
):

    user_tasks = get_member_task_queryset(user)

    total = user_tasks.count()

    completed = user_tasks.filter(
        status="Completed"
    ).count()

    pending = user_tasks.filter(
        status="Pending"
    ).count()

    in_progress = user_tasks.filter(
        status="In Progress"
    ).count()

    blocked = user_tasks.filter(
        status="Blocked"
    ).count()

    return {
        "total": total,
        "completed": completed,
        "pending": pending,
        "in_progress": in_progress,
        "blocked": blocked,
        "progress": calculate_member_progress(
            user
        ),
    }


def clear_dashboard_caches():
    """
    Circular-import-safe wrapper for clearing dashboard caches.
    Dynamically imports and delegates to the implementation in tasks.services.
    """
    from tasks.services import clear_dashboard_caches as _impl
    return _impl()
