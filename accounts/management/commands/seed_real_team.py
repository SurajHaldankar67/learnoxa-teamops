from django.core.management.base import BaseCommand
from django.contrib.auth.models import User

from accounts.models import (
    Department,
    Designation,
    TeamMember,
)


class Command(BaseCommand):
    help = "Create real Mentiova team users"

    def handle(self, *args, **kwargs):

        operations, _ = Department.objects.get_or_create(
            name="Operations"
        )

        technical, _ = Department.objects.get_or_create(
            name="Technical"
        )

        ceo_designation, _ = Designation.objects.get_or_create(
            name="CEO",
            department=operations,
            defaults={
                "level": 10,
                "can_create_tasks": True,
                "can_assign_tasks": True,
            },
        )

        operations_designation, _ = Designation.objects.get_or_create(
            name="Operations Executive",
            department=operations,
            defaults={
                "level": 5,
                "can_create_tasks": True,
                "can_assign_tasks": False,
            },
        )

        technical_lead_designation, _ = Designation.objects.get_or_create(
            name="Technical Lead",
            department=technical,
            defaults={
                "level": 8,
                "can_create_tasks": True,
                "can_assign_tasks": True,
            },
        )

        developer_designation, _ = Designation.objects.get_or_create(
            name="Developer",
            department=technical,
            defaults={
                "level": 4,
                "can_create_tasks": True,
                "can_assign_tasks": False,
            },
        )

        users = [
            {
                "username": "amit",
                "first_name": "Amit",
                "email": "amit@mentiova.local",
                "department": operations,
                "designation": ceo_designation,
                "is_staff": True,
                "is_superuser": True,
            },
            {
                "username": "ishita",
                "first_name": "Ishita",
                "email": "ishita@mentiova.local",
                "department": operations,
                "designation": operations_designation,
                "is_staff": False,
                "is_superuser": False,
            },
            {
                "username": "vishal",
                "first_name": "Vishal",
                "email": "vishal@mentiova.local",
                "department": operations,
                "designation": operations_designation,
                "is_staff": False,
                "is_superuser": False,
            },
            {
                "username": "surajh",
                "first_name": "Suraj",
                "email": "surajh@mentiova.local",
                "department": technical,
                "designation": technical_lead_designation,
                "is_staff": False,
                "is_superuser": False,
            },
            {
                "username": "ritik",
                "first_name": "Ritik",
                "email": "ritik@mentiova.local",
                "department": technical,
                "designation": developer_designation,
                "is_staff": False,
                "is_superuser": False,
            },
        ]

        created_count = 0

        for item in users:

            user, created = User.objects.get_or_create(
                username=item["username"],
                defaults={
                    "first_name": item["first_name"],
                    "email": item["email"],
                    "is_staff": item["is_staff"],
                    "is_superuser": item["is_superuser"],
                },
            )

            if created:
                user.set_password("Admin@123")
                user.save()
                created_count += 1

            TeamMember.objects.get_or_create(
                user=user,
                defaults={
                    "department": item["department"],
                    "designation": item["designation"],
                    "mobile": "",
                    "is_active_member": True,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully created/verified {len(users)} users."
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                "Login Password For All Users: Admin@123"
            )
        )