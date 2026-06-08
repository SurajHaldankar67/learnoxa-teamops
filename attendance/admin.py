from django.contrib import admin

from attendance.models import Attendance
from attendance.models import LateArrivalRequest
from attendance.models import LeaveRequest


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ["user", "date", "check_in_time", "status"]
    list_filter = ["date", "status"]
    search_fields = ["user__username", "user__first_name", "user__last_name"]


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = ["user", "leave_type", "from_date", "to_date", "status", "approved_by"]
    list_filter = ["status", "leave_type"]
    search_fields = ["user__username", "reason"]


@admin.register(LateArrivalRequest)
class LateArrivalRequestAdmin(admin.ModelAdmin):
    list_display = ["user", "date", "expected_time", "status", "approved_by"]
    list_filter = ["status", "date"]
    search_fields = ["user__username", "reason"]
