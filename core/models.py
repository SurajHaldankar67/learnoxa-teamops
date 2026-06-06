from django.db import models
from django.contrib.auth.models import User


class AuditLog(models.Model):

    action = models.CharField(
        max_length=255
    )

    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    target = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    old_value = models.TextField(
        blank=True,
        null=True
    )

    new_value = models.TextField(
        blank=True,
        null=True
    )

    timestamp = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):

        return self.action


class SimpleNotification(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )

    message = models.CharField(
        max_length=500
    )

    is_read = models.BooleanField(
        default=False
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):

        return self.message
