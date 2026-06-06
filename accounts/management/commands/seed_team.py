from django.core.management.base import BaseCommand
from django.contrib.auth.models import User

from accounts.models import Department
from accounts.models import Designation
from accounts.models import TeamMember


class Command(BaseCommand):

    help = "Create initial Mentiova team"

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
            }
        )

        ops_designation, _ = Designation.objects.get_or_create(
            name="Operations Executive",
            department=operations,
            defaults={
                "level": 5,
                "can_create_tasks": False,
                "can_assign_tasks": False,
            }
        )

        lead_designation, _ = Designation.objects.get_or_create(
            name="Technical Lead",
            department=technical,
            defaults={
                "level": 8,
                "can_create_tasks": True,
                "can_assign_tasks": True,
            }
        )

        dev_designation, _ = Designation.objects.get_or_create(
            name="Developer",
            department=technical,
            defaults={
                "level": 4,
                "can_create_tasks": False,
                "can_assign_tasks": False,
            }
        )

        users = [

            ("amit", "Amit", ceo_designation, operations),

            ("vishal", "Vishal", ops_designation, operations),

            ("ishita", "Ishita", ops_designation, operations),

            ("suraj", "Suraj", lead_designation, technical),

            ("ritik", "Ritik", dev_designation, technical),

        ]

        for username, fullname, designation, department in users:

            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": fullname,
                    "email": f"{username}@mentiova.local",
                }
            )

            if created:
                user.set_password("Admin@123")
                user.save()

            TeamMember.objects.get_or_create(
                user=user,
                defaults={
                    "department": department,
                    "designation": designation,
                    "mobile": "",
                    "is_active_member": True,
                }
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Mentiova team seeded successfully."
            )
        )
