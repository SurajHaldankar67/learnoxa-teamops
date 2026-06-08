from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone



class TaskQuerySet(models.QuerySet):
    def active(self):
        return self.exclude(status="Completed")

    def team_tasks(self):
        return self.filter(task_type="TEAM")

    def completed(self):
        return self.filter(status="Completed")

    def overdue(self):
        return self.active().filter(due_date__lt=timezone.localdate())

    def critical_path(self):
        from django.db.models import Case, When, Value, IntegerField
        
        blocked_tasks = self.filter(status="Blocked")
        
        tasks_blocking_others = self.filter(
            blocking_tasks__status__in=[
                "Pending",
                "In Progress",
                "Blocked",
            ]
        )
        
        critical_pending = self.active().filter(priority="Critical")
        
        overdue = self.overdue()
        
        priority_order = Case(
            When(priority="Critical", then=Value(1)),
            When(priority="High", then=Value(2)),
            When(priority="Medium", then=Value(3)),
            When(priority="Low", then=Value(4)),
            default=Value(5),
            output_field=IntegerField(),
        )
        
        return (
            blocked_tasks.exclude(status="Completed")
            | tasks_blocking_others.exclude(status="Completed")
            | critical_pending
            | overdue
        ).distinct().annotate(
            priority_val=priority_order
        ).order_by("priority_val", "due_date")

    def followup_required(self):
        return self.completed().filter(follow_ups__isnull=True)



class Task(models.Model):

    objects = TaskQuerySet.as_manager()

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

    assigned_at = models.DateTimeField(
        null=True,
        blank=True
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True
    )

    completed_at = models.DateTimeField(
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
        if self.blocked_by == self:
            raise ValidationError({
                "blocked_by": "Task cannot block itself."
            })

        # Enforce model-level member self-assignment check
        from accounts.utils import is_ceo
        if self.created_by and not is_ceo(self.created_by):
            if self.assignee != self.created_by:
                raise ValidationError({
                    "assignee": "Members can only assign tasks to themselves."
                })
        if self.assigned_by and not is_ceo(self.assigned_by):
            if self.assignee != self.assigned_by:
                raise ValidationError({
                    "assignee": "Members can only assign tasks to themselves."
                })

        if self.completed_at and self.started_at and self.completed_at < self.started_at:
            raise ValidationError({
                "completed_at": "completed_at cannot be earlier than started_at."
            })
        if self.started_at and self.created_at and self.started_at < self.created_at:
            raise ValidationError({
                "started_at": "started_at cannot be earlier than created_at."
            })

    @property
    def duration_minutes(self):
        if self.completed_at and self.started_at:
            return int((self.completed_at - self.started_at).total_seconds() // 60)
        return None

    def get_dependency_display(self):
        title = self.title or "Untitled Task"

        owner = "Unassigned"

        try:
            if self.assignee_id:
                owner = self.assignee.username
        except Exception:
            pass

        return f"{title} | {owner}"

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse("task_detail", args=[self.pk])

    @property
    def is_overdue(self):

        if self.status == "Completed":
            return False

        return self.due_date < timezone.localdate()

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

    start_time = models.DateTimeField(
        null=True,
        blank=True
    )

    end_time = models.DateTimeField(
        null=True,
        blank=True
    )

    duration_minutes = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    completion_notes = models.TextField(
        blank=True
    )

    outcome_notes = models.TextField(
        blank=True,
        null=True
    )

    evidence_upload = models.FileField(
        upload_to="completions/evidence/",
        blank=True,
        null=True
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
        if self.start_time and self.end_time:
            if self.end_time <= self.start_time:
                raise ValidationError({
                    "end_time": "End time must be greater than start time."
                })


class TaskFollowUp(models.Model):
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="follow_ups",
    )
    follow_up_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="task_follow_ups",
    )
    follow_up_text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.task.title} follow-up"
