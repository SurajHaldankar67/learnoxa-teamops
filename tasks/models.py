from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone



class Task(models.Model):

    PERSONAL = "PERSONAL"
    TEAM = "TEAM"

    TASK_TYPE_CHOICES = [
        (PERSONAL, "Personal Task"),
        (TEAM, "Team Task"),
    ]

    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("In Progress", "In Progress"),
        ("Blocked", "Blocked"),
        ("Completed", "Completed"),
    ]

    PRIORITY_CHOICES = [
        ("Low", "Low"),
        ("Medium", "Medium"),
        ("High", "High"),
        ("Critical", "Critical"),
    ]

    TEAM_CHOICES = [
        ("Operations", "Operations"),
        ("Technical", "Technical"),
    ]

    task_type = models.CharField(
        max_length=20,
        choices=TASK_TYPE_CHOICES,
        default=TEAM,
        db_index=True,
    )

    title = models.CharField(
        max_length=255
    )

    description = models.TextField()

    assignee = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="assigned_tasks"
    )

    assigned_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_tasks"
    )

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks_created"
    )

    assigned_to = models.ManyToManyField(
        User,
        related_name="multi_assigned_tasks",
        blank=True,
    )

    team = models.CharField(
        max_length=50,
        choices=TEAM_CHOICES
    )

    start_date = models.DateField(
        null=True,
        blank=True
    )

    due_date = models.DateField()

    completion_date = models.DateField(
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="Pending"
    )

    priority = models.CharField(
        max_length=20,
        choices=PRIORITY_CHOICES,
        default="Medium"
    )

    weight_percentage = models.PositiveIntegerField(
        default=1
    )

    remarks = models.TextField(
        blank=True,
        null=True
    )

    blocked_by = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="blocking_tasks"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )





    class Meta:
        ordering = ["due_date"]

        indexes = [
            models.Index(fields=["assignee"]),
            models.Index(fields=["status"]),
            models.Index(fields=["priority"]),
            models.Index(fields=["due_date"]),
            models.Index(fields=["team"]),
            models.Index(fields=["task_type"]),
        ]

    def __str__(self):
        return self.title

    def clean(self):

        if self.weight_percentage <= 0:
            raise ValidationError(
                "Weight must be greater than zero."
            )

        if self.blocked_by == self:
            raise ValidationError(
                "Task cannot block itself."
            )

    @property
    def is_overdue(self):

        if self.status == "Completed":
            return False

        return self.due_date < timezone.now().date()

    @property
    def is_blocked_by_others(self):
        return self.blocked_by is not None

    @property
    def get_status_color(self):

        colors = {
            "Pending": "gray",
            "In Progress": "blue",
            "Blocked": "orange",
            "Completed": "green",
        }

        return colors.get(
            self.status,
            "gray"
        )

    def get_blocking_tasks(self):
        return self.blocking_tasks.all()


class TaskComment(models.Model):

    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="comments"
    )

    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="task_comments"
    )

    text = models.TextField()

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.author.username}: {self.text[:30]}"


class TaskCompletion(models.Model):
    task = models.OneToOneField(
        Task,
        on_delete=models.CASCADE,
        related_name="completion"
    )

    completed_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="completed_tasks"
    )

    start_time = models.DateTimeField()

    end_time = models.DateTimeField()

    duration_minutes = models.PositiveIntegerField()

    completion_notes = models.TextField(
        blank=True
    )

    completion_date = models.DateField(
        auto_now_add=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-completion_date"]

    def __str__(self):
        return f"{self.task.title} Completion"

    def clean(self):
        if self.end_time <= self.start_time:
            raise ValidationError(
                "End time must be greater than start time."
            )