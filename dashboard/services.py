from datetime import timedelta

from django.contrib.auth.models import User
from django.db.models import Sum
from django.utils import timezone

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

    totals = Task.objects.aggregate(
        total_weight=Sum("weight_percentage")
    )

    completed = Task.objects.filter(
        status="Completed"
    ).aggregate(
        completed_weight=Sum("weight_percentage")
    )

    total_weight = totals["total_weight"] or 0
    completed_weight = completed["completed_weight"] or 0

    if total_weight == 0:
        return 0

    return round(
        (
            completed_weight
            / total_weight
        )
        * 100
    )


def calculate_team_progress(
    team_name
):

    totals = Task.objects.filter(
        team=team_name
    ).aggregate(
        total_weight=Sum("weight_percentage")
    )

    completed = Task.objects.filter(
        team=team_name,
        status="Completed"
    ).aggregate(
        completed_weight=Sum("weight_percentage")
    )

    total_weight = totals["total_weight"] or 0
    completed_weight = completed["completed_weight"] or 0

    if total_weight == 0:
        return 0

    return round(
        (
            completed_weight
            / total_weight
        )
        * 100
    )


def calculate_member_progress(
    user
):

    totals = Task.objects.filter(
        assignee=user
    ).aggregate(
        total_weight=Sum("weight_percentage")
    )

    completed = Task.objects.filter(
        assignee=user,
        status="Completed"
    ).aggregate(
        completed_weight=Sum("weight_percentage")
    )

    total_weight = totals["total_weight"] or 0
    completed_weight = completed["completed_weight"] or 0

    if total_weight == 0:
        return 0

    return round(
        (
            completed_weight
            / total_weight
        )
        * 100
    )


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

    today = timezone.localdate()

    blocked_tasks = Task.objects.filter(
        status="Blocked"
    )

    tasks_blocking_others = Task.objects.filter(
        blocking_tasks__status__in=[
            "Pending",
            "In Progress",
            "Blocked",
        ]
    )

    critical_pending = Task.objects.filter(
        priority="Critical"
    ).exclude(
        status="Completed"
    )

    overdue = Task.objects.filter(
        due_date__lt=today
    ).exclude(
        status="Completed"
    )

    return (
        blocked_tasks
        | tasks_blocking_others
        | critical_pending
        | overdue
    ).distinct().select_related(
        "assignee",
        "assigned_by",
        "blocked_by"
    )


def check_go_status():

    readiness = get_or_create_readiness()

    has_tasks = Task.objects.exists()

    all_tasks_completed = (
        has_tasks
        and not Task.objects.exclude(
            status="Completed"
        ).exists()
    )

    dependencies_resolved = (
        get_unresolved_dependency_count()
        == 0
    )

    no_critical_pending = not Task.objects.filter(
        priority="Critical"
    ).exclude(
        status="Completed"
    ).exists()

    checklist_done = readiness.all_checklist_items_done

    ceo_confirmed = readiness.confirmed_ready

    is_go = all(
        [
            all_tasks_completed,
            dependencies_resolved,
            no_critical_pending,
            checklist_done,
            ceo_confirmed,
        ]
    )

    return {
        "is_go": is_go,
        "label": "GO" if is_go else "NO-GO",
        "all_tasks_completed": all_tasks_completed,
        "dependencies_resolved": dependencies_resolved,
        "no_critical_pending": no_critical_pending,
        "checklist_done": checklist_done,
        "ceo_confirmed": ceo_confirmed,
    }


def get_action_center_counts():

    today = timezone.localdate()
    tomorrow = today + timedelta(
        days=1
    )

    overdue_count = Task.objects.filter(
        due_date__lt=today
    ).exclude(
        status="Completed"
    ).count()

    blocked_count = Task.objects.filter(
        status="Blocked"
    ).count()

    due_tomorrow_count = Task.objects.filter(
        due_date=tomorrow
    ).exclude(
        status="Completed"
    ).count()

    critical_path_count = get_critical_path_tasks().count()

    return {
        "overdue_count": overdue_count,
        "blocked_count": blocked_count,
        "due_tomorrow_count": due_tomorrow_count,
        "critical_path_count": critical_path_count,
    }


def get_team_progress_cards():

    users = User.objects.filter(
        is_active=True
    ).exclude(
        username__iexact="amit"
    ).select_related(
        "team_member"
    )

    cards = []

    for user in users:

        cards.append(
            {
                "user": user,
                "progress": calculate_member_progress(
                    user
                ),
                "assigned": Task.objects.filter(
                    assignee=user
                ).count(),
                "completed": Task.objects.filter(
                    assignee=user,
                    status="Completed"
                ).count(),
                "blocked": Task.objects.filter(
                    assignee=user,
                    status="Blocked"
                ).count(),
            }
        )

    return cards


def get_member_stats(
    user
):

    user_tasks = Task.objects.filter(
        assignee=user
    )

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