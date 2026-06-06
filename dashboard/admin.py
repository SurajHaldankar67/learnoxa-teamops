from django.contrib import admin

from dashboard.models import ProjectReadiness
from dashboard.models import StandupEntry


@admin.register(ProjectReadiness)
class ProjectReadinessAdmin(admin.ModelAdmin):

    list_display = [
        "id",
        "development_complete",
        "testing_complete",
        "deployment_ready",
        "documentation_ready",
        "no_critical_bugs",
        "confirmed_ready",
        "verified_by",
        "verified_at",
    ]


@admin.register(StandupEntry)
class StandupEntryAdmin(admin.ModelAdmin):

    list_display = [
        "user",
        "date",
        "created_at",
        "updated_at",
    ]

    list_filter = [
        "date",
        "user",
    ]

    search_fields = [
        "user__username",
        "yesterday_text",
        "today_text",
        "blockers_text",
    ]