from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.utils import is_ceo
from attendance.forms import AttendanceForm
from attendance.forms import LateArrivalRequestForm
from attendance.forms import LeaveRequestForm
from attendance.models import Attendance
from attendance.models import LateArrivalRequest
from attendance.models import LeaveRequest
from core.services import log_action
from core.services import notify_user


@login_required
def attendance_home(request):
    today = timezone.localdate()
    record = Attendance.objects.filter(user=request.user, date=today).first()
    form = AttendanceForm()

    if request.method == "POST":
        if record:
            messages.error(request, "Attendance already marked for today.")
            return redirect("attendance_home")

        form = AttendanceForm(request.POST)
        if form.is_valid():
            record = form.save(commit=False)
            record.user = request.user
            record.date = today
            record.save()
            log_action(
                action="Attendance Marked",
                user=request.user,
                target=str(today),
                new_value=record.status,
            )
            messages.success(request, "Attendance marked.")
            return redirect("attendance_home")

    context = {
        "attendance_today": record,
        "attendance_form": form,
        "my_leave_requests": LeaveRequest.objects.filter(user=request.user)[:10],
        "my_late_requests": LateArrivalRequest.objects.filter(user=request.user)[:10],
        "all_leave_requests": LeaveRequest.objects.select_related("user", "approved_by")[:100]
        if is_ceo(request.user)
        else None,
        "all_late_requests": LateArrivalRequest.objects.select_related("user", "approved_by")[:100]
        if is_ceo(request.user)
        else None,
    }
    return render(request, "attendance/attendance_home.html", context)


@login_required
def leave_create(request):
    if request.method == "POST":
        form = LeaveRequestForm(request.POST)
        if form.is_valid():
            leave = form.save(commit=False)
            leave.user = request.user
            leave.save()
            log_action(
                action="Leave Request Created",
                user=request.user,
                target=f"{leave.from_date} to {leave.to_date}",
                new_value=leave.leave_type,
            )
            messages.success(request, "Leave request submitted.")
            return redirect("attendance_home")
    else:
        form = LeaveRequestForm()

    return render(
        request,
        "attendance/request_form.html",
        {
            "form": form,
            "form_title": "Apply Leave",
            "submit_label": "Submit Leave Request",
        },
    )


@login_required
def late_create(request):
    if request.method == "POST":
        form = LateArrivalRequestForm(request.POST)
        if form.is_valid():
            late_request = form.save(commit=False)
            late_request.user = request.user
            late_request.save()
            log_action(
                action="Late Arrival Request Created",
                user=request.user,
                target=str(late_request.date),
                new_value=str(late_request.expected_time),
            )
            messages.success(request, "Late arrival request submitted.")
            return redirect("attendance_home")
    else:
        form = LateArrivalRequestForm()

    return render(
        request,
        "attendance/request_form.html",
        {
            "form": form,
            "form_title": "Late Arrival Request",
            "submit_label": "Submit Late Request",
        },
    )


@login_required
@require_POST
def leave_decision(request, request_id, decision):
    if not is_ceo(request.user):
        return HttpResponseForbidden("Only the CEO can manage leave requests.")

    leave = get_object_or_404(LeaveRequest, id=request_id)
    if decision not in [LeaveRequest.APPROVED, LeaveRequest.REJECTED]:
        return HttpResponseForbidden("Invalid leave decision.")

    old_status = leave.status
    leave.status = decision
    leave.approved_by = request.user
    leave.save(update_fields=["status", "approved_by"])
    log_action(
        action="Leave Request Updated",
        user=request.user,
        target=leave.user.username,
        old_value=old_status,
        new_value=decision,
    )
    notify_user(leave.user, f"Leave request {decision.lower()}.")
    messages.success(request, f"Leave request {decision.lower()}.")
    return redirect("attendance_home")


@login_required
@require_POST
def late_decision(request, request_id, decision):
    if not is_ceo(request.user):
        return HttpResponseForbidden("Only the CEO can manage late requests.")

    late_request = get_object_or_404(LateArrivalRequest, id=request_id)
    if decision not in [LateArrivalRequest.APPROVED, LateArrivalRequest.REJECTED]:
        return HttpResponseForbidden("Invalid late request decision.")

    old_status = late_request.status
    late_request.status = decision
    late_request.approved_by = request.user
    late_request.save(update_fields=["status", "approved_by"])
    log_action(
        action="Late Arrival Request Updated",
        user=request.user,
        target=late_request.user.username,
        old_value=old_status,
        new_value=decision,
    )
    notify_user(late_request.user, f"Late arrival request {decision.lower()}.")
    messages.success(request, f"Late arrival request {decision.lower()}.")
    return redirect("attendance_home")
