from django.contrib import admin

from .models import Task
from .models import TaskFollowUp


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


@admin.register(TaskFollowUp)
class TaskFollowUpAdmin(admin.ModelAdmin):
    list_display = ["task", "follow_up_by", "created_at"]
    search_fields = ["task__title", "follow_up_text"]
