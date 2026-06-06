from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from tasks.models import Task


class Command(BaseCommand):
    help = "Create realistic Mentiova MVP tasks with dependencies."

    def handle(self, *args, **kwargs):
        users = {user.username: user for user in User.objects.all()}
        required = {"amit", "vishal", "ishita", "suraj", "ritik"}
        missing = sorted(required - set(users))
        if missing:
            raise CommandError(
                "Missing users: "
                + ", ".join(missing)
                + ". Run python manage.py seed_team first."
            )

        today = timezone.localdate()
        specs = [
            {
                "key": "requirements",
                "title": "Finalize launch requirements",
                "description": "Confirm scope, acceptance criteria, and launch decision requirements.",
                "assignee": "vishal",
                "team": "Operations",
                "due": 1,
                "priority": "Critical",
                "weight": 8,
                "status": "Completed",
            },
            {
                "key": "accounts",
                "title": "Complete user access setup",
                "description": "Verify all team accounts, roles, and access restrictions.",
                "assignee": "suraj",
                "team": "Technical",
                "due": 2,
                "priority": "High",
                "weight": 8,
                "status": "Completed",
                "blocked_by": "requirements",
            },
            {
                "key": "task_workflow",
                "title": "Implement task workflow",
                "description": "Deliver task creation, assignment, dependency validation, and status updates.",
                "assignee": "ritik",
                "team": "Technical",
                "due": 4,
                "priority": "Critical",
                "weight": 12,
                "status": "In Progress",
                "blocked_by": "accounts",
            },
            {
                "key": "operations_plan",
                "title": "Prepare operations launch plan",
                "description": "Prepare owner list, launch checklist, and support coverage.",
                "assignee": "ishita",
                "team": "Operations",
                "due": 5,
                "priority": "High",
                "weight": 8,
                "status": "In Progress",
                "blocked_by": "requirements",
            },
            {
                "key": "dashboard",
                "title": "Build CEO readiness dashboard",
                "description": "Show GO/NO-GO status, action center, readiness score, blockers, and recent activity.",
                "assignee": "suraj",
                "team": "Technical",
                "due": 6,
                "priority": "Critical",
                "weight": 12,
                "status": "Pending",
                "blocked_by": "task_workflow",
            },
            {
                "key": "standups",
                "title": "Enable daily standups",
                "description": "Allow members to submit yesterday, today, and blockers once per day.",
                "assignee": "ritik",
                "team": "Technical",
                "due": 7,
                "priority": "Medium",
                "weight": 7,
                "status": "Pending",
                "blocked_by": "task_workflow",
            },
            {
                "key": "qa_plan",
                "title": "Write MVP QA checklist",
                "description": "Define manual checks for login, dashboards, tasks, dependencies, standups, and readiness.",
                "assignee": "vishal",
                "team": "Operations",
                "due": 8,
                "priority": "High",
                "weight": 7,
                "status": "Pending",
                "blocked_by": "operations_plan",
            },
            {
                "key": "testing",
                "title": "Run end-to-end MVP testing",
                "description": "Validate seeded project flow from login through final readiness confirmation.",
                "assignee": "ishita",
                "team": "Operations",
                "due": 10,
                "priority": "Critical",
                "weight": 10,
                "status": "Pending",
                "blocked_by": "qa_plan",
            },
            {
                "key": "bugfix",
                "title": "Fix launch blocking defects",
                "description": "Resolve any critical bugs found during MVP testing.",
                "assignee": "suraj",
                "team": "Technical",
                "due": 11,
                "priority": "Critical",
                "weight": 8,
                "status": "Blocked",
                "blocked_by": "testing",
            },
            {
                "key": "docs",
                "title": "Prepare internal usage guide",
                "description": "Document login credentials, role behavior, task updates, standups, and readiness workflow.",
                "assignee": "vishal",
                "team": "Operations",
                "due": 12,
                "priority": "Medium",
                "weight": 6,
                "status": "Pending",
                "blocked_by": "dashboard",
            },
            {
                "key": "handoff",
                "title": "Complete launch handoff",
                "description": "Review dashboard, open blockers, usage guide, and support ownership with Amit.",
                "assignee": "ishita",
                "team": "Operations",
                "due": 13,
                "priority": "High",
                "weight": 6,
                "status": "Pending",
                "blocked_by": "bugfix",
            },
            {
                "key": "final_review",
                "title": "CEO final readiness review",
                "description": "Amit reviews the checklist and confirms whether the project is ready to launch.",
                "assignee": "suraj",
                "team": "Technical",
                "due": 14,
                "priority": "Critical",
                "weight": 8,
                "status": "Pending",
                "blocked_by": "handoff",
            },
        ]

        created = {}
        for spec in specs:
            blocker = created.get(spec.get("blocked_by"))
            task, _created = Task.objects.update_or_create(
                title=spec["title"],
                defaults={
                    "description": spec["description"],
                    "assignee": users[spec["assignee"]],
                    "assigned_by": users["amit"],
                    "team": spec["team"],
                    "due_date": today + timedelta(days=spec["due"]),
                    "priority": spec["priority"],
                    "weight_percentage": spec["weight"],
                    "blocked_by": blocker,
                    "status": spec["status"],
                    "start_date": None,
                    "completion_date": None,
                },
            )
            if spec["status"] == "Completed":
                task.start_date = today - timedelta(days=2)
                task.completion_date = today
            elif spec["status"] == "In Progress":
                task.start_date = today
            task.full_clean()
            task.save()
            created[spec["key"]] = task

        self.stdout.write(self.style.SUCCESS(f"Seeded {len(created)} Mentiova tasks."))
