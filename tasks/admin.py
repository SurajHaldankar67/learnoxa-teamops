from django.contrib import admin

from .models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "assignee",
        "status",
        "priority",
        "due_date",
        "blocked_by"
    )

    list_filter = (
        "status",
        "priority",
        "team"
    )

    search_fields = (
        "title",
        "description"
    )
