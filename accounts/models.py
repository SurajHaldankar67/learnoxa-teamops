from django.db import models
from django.contrib.auth.models import User


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Designation(models.Model):
    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name="designations"
    )

    name = models.CharField(max_length=100)

    level = models.PositiveIntegerField(default=1)

    can_create_tasks = models.BooleanField(default=False)

    can_assign_tasks = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class TeamMember(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="team_member"
    )

    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    designation = models.ForeignKey(
        Designation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    mobile = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    joining_date = models.DateField(
        auto_now_add=True
    )

    is_active_member = models.BooleanField(
        default=True
    )

    def __str__(self):
        return self.user.get_full_name() or self.user.username
