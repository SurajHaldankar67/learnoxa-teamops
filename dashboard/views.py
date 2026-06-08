from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import models
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.http import HttpResponseForbidden

from accounts.utils import is_ceo
from attendance.forms import AttendanceForm
from attendance.models import Attendance
from attendance.models import LateArrivalRequest
from attendance.models import LeaveRequest
from core.models import AuditLog
from core.services import log_action
from core.services import notify_user
from dashboard.forms import ProjectReadinessForm
from dashboard.forms import StandupEntryForm
from dashboard.models import StandupEntry
from dashboard.services import calculate_project_progress
from dashboard.services import calculate_readiness_score
from dashboard.services import calculate_team_progress
from dashboard.services import check_go_status
from dashboard.services import get_action_center_counts
from dashboard.services import get_critical_path_tasks
from dashboard.services import get_member_stats
from dashboard.services import get_or_create_readiness
from dashboard.services import get_team_progress_cards
from tasks.models import Task
from tasks.models import TaskFollowUp




@login_required
def dashboard_home(request):

    if is_ceo(
        request.user
    ):
        return redirect(
            "ceo_dashboard"
        )

    return redirect(
        "member_dashboard"
    )


@login_required
def ceo_dashboard(request):

    if not is_ceo(
        request.user
    ):
        return redirect("member_dashboard")

    readiness = get_or_create_readiness()

    if request.method == "POST":

        form = ProjectReadinessForm(
            request.POST,
            instance=readiness
        )

        if form.is_valid():

            was_confirmed = readiness.confirmed_ready
            readiness = form.save(
                commit=False
            )

            if not readiness.all_checklist_items_done:
                readiness.confirmed_ready = False
                readiness.verified_by = None
                readiness.verified_at = None

            readiness.save()

            log_action(
                action="Readiness Checklist Updated",
                user=request.user,
                target="Project Readiness",
                new_value=f"{readiness.checklist_percentage}% complete"
            )

            if was_confirmed and not readiness.confirmed_ready:
                log_action(
                    action="Project Readiness Revoked",
                    user=request.user,
                    target="GO / NO-GO",
                    new_value="Checklist changed after CEO confirmation",
                )
                for user in User.objects.filter(is_active=True):
                    notify_user(
                        user,
                        "Project readiness confirmation revoked after checklist update.",
                    )

            messages.success(
                request,
                "Readiness checklist updated."
            )

            return redirect(
                "ceo_dashboard"
            )

    else:

        form = ProjectReadinessForm(
            instance=readiness
        )

    today = timezone.localdate()

    context = {
        "go_status": check_go_status(),
        "action_center": get_action_center_counts(),
        "project_progress": calculate_project_progress(),
        "readiness_score": calculate_readiness_score(),
        "readiness": readiness,
        "readiness_form": form,
        "operations_progress": calculate_team_progress(
            "Operations"
        ),
        "technical_progress": calculate_team_progress(
            "Technical"
        ),
        "team_cards": get_team_progress_cards(),
        "total_tasks": Task.objects.team_tasks().count(),
        "completed_tasks": Task.objects.team_tasks().completed().count(),
        "pending_tasks": Task.objects.team_tasks().filter(
            status="Pending"
        ).count(),
        "blocked_tasks": Task.objects.team_tasks().filter(
            status="Blocked"
        ).select_related(
            "assignee",
            "blocked_by"
        ).prefetch_related(
            "assigned_to"
        )[:10],
        "overdue_tasks": Task.objects.team_tasks().overdue().select_related(
            "assignee"
        ).prefetch_related(
            "assigned_to"
        )[:10],
        "critical_path_tasks": get_critical_path_tasks()[:10],
        "recent_activity": AuditLog.objects.select_related(
            "user"
        )[:20],
        "attendance_today": Attendance.objects.filter(
            date=today
        ).select_related("user")[:20],
        "pending_leave_requests": LeaveRequest.objects.filter(
            status=LeaveRequest.PENDING
        ).select_related("user")[:10],
        "pending_late_requests": LateArrivalRequest.objects.filter(
            status=LateArrivalRequest.PENDING
        ).select_related("user")[:10],
        "recently_completed_tasks": Task.objects.team_tasks().completed().select_related(
            "assignee"
        ).prefetch_related(
            "assigned_to"
        ).order_by("-completion_date", "-updated_at")[:10],
        "follow_up_required_tasks": Task.objects.team_tasks().followup_required().select_related(
            "assignee"
        ).prefetch_related(
            "assigned_to"
        )[:10],
    }

    return render(
        request,
        "dashboard/ceo_dashboard.html",
        context
    )


@login_required
def member_dashboard(request):

    today = timezone.localdate()

    standup, _created = StandupEntry.objects.get_or_create(
        user=request.user,
        date=today,
        defaults={
            "yesterday_text": "",
            "today_text": "",
            "blockers_text": "",
        }
    )

    if request.method == "POST":

        form = StandupEntryForm(
            request.POST,
            instance=standup
        )

        if form.is_valid():

            standup = form.save(
                commit=False
            )
            standup.user = request.user
            standup.date = today
            standup.save()

            log_action(
                action="Daily Standup Submitted",
                user=request.user,
                target=str(today)
            )

            messages.success(
                request,
                "Daily standup saved."
            )

            return redirect(
                "member_dashboard"
            )

    else:

        form = StandupEntryForm(
            instance=standup
        )

    my_tasks = Task.objects.filter(
        models.Q(assignee=request.user) | models.Q(assigned_to=request.user)
    ).select_related(
        "assigned_by",
        "blocked_by"
    ).distinct()

    context = {
        "standup_form": form,
        "standup": standup,
        "stats": get_member_stats(
            request.user
        ),
        "my_tasks": my_tasks,
        "today": today,
        "attendance_today": Attendance.objects.filter(
            user=request.user,
            date=today,
        ).first(),
        "attendance_form": AttendanceForm(),
        "my_leave_requests": LeaveRequest.objects.filter(user=request.user)[:5],
        "my_late_requests": LateArrivalRequest.objects.filter(user=request.user)[:5],
        "follow_up_notes": TaskFollowUp.objects.filter(
            models.Q(task__assignee=request.user) | models.Q(task__assigned_to=request.user)
        ).select_related("task", "follow_up_by").distinct()[:5],
    }

    return render(
        request,
        "dashboard/member_dashboard.html",
        context
    )


@login_required
def standups(request):

    if not is_ceo(
        request.user
    ):
        return redirect("member_dashboard")

    entries = StandupEntry.objects.select_related(
        "user"
    ).all()[:100]

    return render(
        request,
        "dashboard/standups.html",
        {
            "entries": entries
        }
    )


@login_required
@require_POST
def confirm_readiness(request):

    if not is_ceo(
        request.user
    ):
        return HttpResponseForbidden("Access Denied. Only the CEO can confirm project readiness.")

    readiness = get_or_create_readiness()

    if not readiness.all_checklist_items_done:

        messages.error(
            request,
            "All checklist items must be completed before confirming readiness."
        )

        return redirect(
            "ceo_dashboard"
        )

    readiness.confirm(
        request.user
    )

    log_action(
        action="Project Readiness Confirmed",
        user=request.user,
        target="GO / NO-GO",
        new_value="CEO confirmed project readiness"
    )

    for user in User.objects.filter(is_active=True):
        notify_user(user, "Project readiness confirmed by CEO.")

    messages.success(
        request,
        "Project readiness confirmed."
    )

    return redirect(
        "ceo_dashboard"
    )


@login_required
@require_POST
def revoke_readiness(request):

    if not is_ceo(
        request.user
    ):
        return HttpResponseForbidden("Access Denied. Only the CEO can revoke project readiness.")

    readiness = get_or_create_readiness()
    readiness.revoke_confirmation()

    log_action(
        action="Project Readiness Revoked",
        user=request.user,
        target="GO / NO-GO",
        new_value="CEO revoked project readiness"
    )

    for user in User.objects.filter(is_active=True):
        notify_user(user, "Project readiness confirmation revoked by CEO.")

    messages.warning(
        request,
        "Project readiness confirmation revoked."
    )

    return redirect(
        "ceo_dashboard"
    )


