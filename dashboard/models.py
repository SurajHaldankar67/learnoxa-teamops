from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class ProjectReadiness(models.Model):

    development_complete = models.BooleanField(
        default=False
    )

    testing_complete = models.BooleanField(
        default=False
    )

    deployment_ready = models.BooleanField(
        default=False
    )

    documentation_ready = models.BooleanField(
        default=False
    )

    no_critical_bugs = models.BooleanField(
        default=False
    )

    confirmed_ready = models.BooleanField(
        default=False
    )

    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    verified_at = models.DateTimeField(
        null=True,
        blank=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        verbose_name_plural = "Project readiness"

    def __str__(self):
        return "Project Readiness Checklist"

    @property
    def checklist_items(self):

        return [
            self.development_complete,
            self.testing_complete,
            self.deployment_ready,
            self.documentation_ready,
            self.no_critical_bugs,
        ]

    @property
    def checklist_completed_count(self):

        return sum(
            1
            for item in self.checklist_items
            if item
        )

    @property
    def checklist_total_count(self):

        return len(
            self.checklist_items
        )

    @property
    def checklist_percentage(self):

        if self.checklist_total_count == 0:
            return 0

        return round(
            (
                self.checklist_completed_count
                / self.checklist_total_count
            )
            * 100
        )

    @property
    def all_checklist_items_done(self):

        return all(
            self.checklist_items
        )

    def confirm(
        self,
        user
    ):

        self.confirmed_ready = True
        self.verified_by = user
        self.verified_at = timezone.now()
        self.save(
            update_fields=[
                "confirmed_ready",
                "verified_by",
                "verified_at",
                "updated_at",
            ]
        )

    def revoke_confirmation(self):

        self.confirmed_ready = False
        self.verified_by = None
        self.verified_at = None
        self.save(
            update_fields=[
                "confirmed_ready",
                "verified_by",
                "verified_at",
                "updated_at",
            ]
        )


class StandupEntry(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="standup_entries"
    )

    yesterday_text = models.TextField()

    today_text = models.TextField()

    blockers_text = models.TextField(
        blank=True
    )

    date = models.DateField(
        default=timezone.localdate
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = [
            "-date",
            "user__username",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "user",
                    "date",
                ],
                name="unique_standup_per_user_per_day"
            )
        ]

    def __str__(self):

        return f"{self.user.username} - {self.date}"