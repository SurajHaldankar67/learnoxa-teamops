import random
from datetime import datetime
from datetime import time
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from attendance.models import Attendance
from attendance.models import LateArrivalRequest
from attendance.models import LeaveRequest
from core.models import AuditLog
from core.models import SimpleNotification
from core.services import log_action
from core.services import notify_user
from dashboard.models import StandupEntry
from tasks.models import Task
from tasks.models import TaskCompletion
from tasks.models import TaskFollowUp


class Command(BaseCommand):
    help = "Seed six months of realistic dashboard data for the Mentiova team."

    USERNAMES = ["amit", "ishita", "vishal", "surajh", "ritik"]
    MEMBER_USERNAMES = ["vishal", "surajh", "ritik", "ishita"]

    YESTERDAY_TEXTS = [
        "Completed dashboard review.",
        "Closed client follow-up tasks.",
        "Reviewed QA checklist.",
        "Updated launch readiness notes.",
        "Verified pending action items.",
        "Checked task progress with stakeholders.",
    ]
    TODAY_TEXTS = [
        "Continue testing.",
        "Prepare launch documentation.",
        "Review assigned tasks.",
        "Coordinate pending approvals.",
        "Validate workflow changes.",
        "Close high priority items.",
    ]
    BLOCKER_TEXTS = [
        "No blockers.",
        "Waiting for approval.",
        "Dependency not completed.",
        "Need client confirmation.",
    ]

    LEAVE_TYPES = [
        "Sick Leave",
        "Casual Leave",
        "Personal Leave",
        "Family Emergency",
    ]
    LEAVE_REASONS = [
        "Seasonal illness and recovery.",
        "Personal appointment scheduled in advance.",
        "Family responsibility requiring time away.",
        "Urgent home matter requiring attention.",
        "Short planned break after delivery milestone.",
    ]
    LATE_REASONS = [
        "Traffic",
        "Heavy Rain",
        "Medical Appointment",
        "Family Issue",
        "Public Transport Delay",
    ]
    FOLLOW_UP_TEXTS = [
        "Please verify screenshots.",
        "Need client confirmation.",
        "Review deployment checklist.",
        "Validate documentation.",
        "Confirm final acceptance notes.",
        "Check owner comments before closure.",
    ]
    TASK_NOUNS = [
        "dashboard metrics",
        "client escalation",
        "QA checklist",
        "deployment notes",
        "operations handoff",
        "bug triage",
        "release tracker",
        "documentation pack",
        "access review",
        "status report",
        "automation script",
        "readiness review",
    ]
    TASK_ACTIONS = [
        "Review",
        "Prepare",
        "Validate",
        "Update",
        "Coordinate",
        "Audit",
        "Finalize",
        "Test",
        "Document",
        "Analyze",
    ]

    def handle(self, *args, **kwargs):
        self.random = random.Random(18062026)
        self.today = timezone.localdate()
        self.start_date = self.today - timedelta(days=179)
        self.users = self.ensure_users()
        self.members = [self.users[username] for username in self.MEMBER_USERNAMES]
        self.amit = self.users["amit"]

        with transaction.atomic():
            self.seed_attendance()
            self.seed_leave_requests()
            self.seed_late_requests()
            self.seed_standups()
            self.seed_tasks()
            self.seed_follow_ups()

        counts = self.seed_counts()
        self.stdout.write(self.style.SUCCESS("Seeded six months of dashboard data."))
        self.stdout.write(f"Attendance count: {counts['attendance']}")
        self.stdout.write(f"Task count: {counts['tasks']}")
        self.stdout.write(f"Standup count: {counts['standups']}")
        self.stdout.write(f"Leave count: {counts['leaves']}")
        self.stdout.write(f"Late count: {counts['lates']}")
        self.stdout.write(f"Follow-up count: {counts['follow_ups']}")
        self.stdout.write(f"Notification count: {counts['notifications']}")
        self.stdout.write(f"Audit count: {counts['audits']}")

    def ensure_users(self):
        names = {
            "amit": ("Amit", "CEO"),
            "ishita": ("Ishita", "CEO Level"),
            "vishal": ("Vishal", "Member"),
            "surajh": ("Surajh", "Member"),
            "ritik": ("Ritik", "Member"),
        }
        users = {}
        for username in self.USERNAMES:
            first_name, last_name = names[username]
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": f"{username}@mentiova.local",
                },
            )
            if created:
                user.set_unusable_password()
                user.save(update_fields=["password"])
            users[username] = user
        return users

    def seed_attendance(self):
        statuses = ["Present"] * 135 + ["Late"] * 18 + ["Leave"] * 18 + ["Absent"] * 9
        for user in self.members:
            user_statuses = statuses[:]
            self.random.shuffle(user_statuses)
            for offset, requested_status in enumerate(user_statuses):
                date = self.start_date + timedelta(days=offset)
                if requested_status == "Present":
                    check_in = self.random_time(9, 0, 9, 30)
                    status = Attendance.PRESENT
                elif requested_status == "Late":
                    check_in = self.random_time(10, 0, 12, 0)
                    status = Attendance.LATE
                else:
                    check_in = time(0, 0)
                    status = Attendance.ABSENT

                Attendance.objects.update_or_create(
                    user=user,
                    date=date,
                    defaults={
                        "check_in_time": check_in,
                        "status": status,
                    },
                )
                self.ensure_audit(
                    action="Attendance Marked",
                    user=user,
                    target=f"{user.username}:{date}",
                    new_value=f"{requested_status} at {check_in.strftime('%H:%M')}",
                )

    def seed_leave_requests(self):
        statuses = ["Approved", "Rejected", "Pending"]
        for user in self.members:
            for index in range(8):
                from_date = self.start_date + timedelta(days=10 + index * 19 + self.MEMBER_USERNAMES.index(user.username))
                to_date = from_date + timedelta(days=self.random.choice([0, 0, 1, 2]))
                status = statuses[index % len(statuses)]
                leave = self.LEAVE_TYPES[index % len(self.LEAVE_TYPES)]
                reason = self.LEAVE_REASONS[index % len(self.LEAVE_REASONS)]
                obj, _ = LeaveRequest.objects.update_or_create(
                    user=user,
                    leave_type=leave,
                    from_date=from_date,
                    to_date=to_date,
                    defaults={
                        "reason": reason,
                        "status": status,
                        "approved_by": self.amit if status != "Pending" else None,
                    },
                )
                if status == "Approved":
                    self.ensure_notification(user, f"Leave approved: {obj.leave_type} ({obj.from_date})")
                    self.ensure_audit(
                        action="Leave Approved",
                        user=self.amit,
                        target=f"{user.username}:{obj.from_date}:{obj.leave_type}",
                        new_value=status,
                    )

    def seed_late_requests(self):
        statuses = ["Approved", "Rejected", "Pending"]
        for user in self.members:
            for index in range(12):
                date = self.start_date + timedelta(days=5 + index * 13 + self.MEMBER_USERNAMES.index(user.username))
                status = statuses[index % len(statuses)]
                reason = self.LATE_REASONS[index % len(self.LATE_REASONS)]
                obj, _ = LateArrivalRequest.objects.update_or_create(
                    user=user,
                    date=date,
                    defaults={
                        "reason": reason,
                        "expected_time": self.random_time(10, 0, 11, 45),
                        "status": status,
                        "approved_by": self.amit if status != "Pending" else None,
                    },
                )
                if status == "Approved":
                    self.ensure_notification(user, f"Late request approved: {obj.date}")
                    self.ensure_audit(
                        action="Late Approved",
                        user=self.amit,
                        target=f"{user.username}:{obj.date}",
                        new_value=status,
                    )

    def seed_standups(self):
        current = self.start_date
        while current <= self.today:
            if current.weekday() < 5:
                for user in self.members:
                    day_index = (current - self.start_date).days + self.MEMBER_USERNAMES.index(user.username)
                    StandupEntry.objects.update_or_create(
                        user=user,
                        date=current,
                        defaults={
                            "yesterday_text": self.YESTERDAY_TEXTS[day_index % len(self.YESTERDAY_TEXTS)],
                            "today_text": self.TODAY_TEXTS[day_index % len(self.TODAY_TEXTS)],
                            "blockers_text": self.BLOCKER_TEXTS[day_index % len(self.BLOCKER_TEXTS)],
                        },
                    )
            current += timedelta(days=1)

    def seed_tasks(self):
        status_plan = (
            ["Completed"] * 80
            + ["In Progress"] * 40
            + ["Pending"] * 24
            + ["Blocked"] * 16
        )
        overdue_indexes = set(range(80, 95))
        task_specs = []

        for user in self.members:
            for index in range(20):
                task_specs.append(
                    {
                        "kind": "self",
                        "title": f"Self Task {user.username.title()} {index + 1:02d}",
                        "assignee": user,
                        "assigned_by": user,
                        "created_by": user,
                        "assigned_to": [],
                    }
                )

        multi_groups = [
            ["vishal", "ishita"],
            ["surajh", "ritik"],
            ["vishal", "ishita", "surajh", "ritik"],
        ]
        for index in range(80):
            group = [self.users[name] for name in multi_groups[index % len(multi_groups)]] if index < 40 else []
            assignee = group[0] if group else self.members[index % len(self.members)]
            task_specs.append(
                {
                    "kind": "ceo",
                    "title": f"CEO Task {index + 1:02d}",
                    "assignee": assignee,
                    "assigned_by": self.amit,
                    "created_by": self.amit,
                    "assigned_to": group,
                }
            )

        for position, spec in enumerate(task_specs):
            status = status_plan[position]
            due_date = self.task_due_date(position, overdue_indexes)
            start_date = due_date - timedelta(days=self.random.randint(2, 14))
            title = spec["title"]
            description = self.task_description(position, spec["kind"])
            completed = status == "Completed"
            remarks = self.completion_notes(position) if completed else self.incomplete_remarks(status)

            task, created = Task.objects.update_or_create(
                title=title,
                defaults={
                    "task_type": Task.PERSONAL if spec["kind"] == "self" else Task.TEAM,
                    "description": description,
                    "assignee": spec["assignee"],
                    "assigned_by": spec["assigned_by"],
                    "created_by": spec["created_by"],
                    "team": "Operations" if position % 2 == 0 else "Technical",
                    "start_date": start_date,
                    "due_date": due_date,
                    "completion_date": due_date if completed else None,
                    "status": status,
                    "priority": ["Low", "Medium", "High", "Critical"][position % 4],
                    "remarks": remarks,
                    "blocked_by": None,
                },
            )
            task.assigned_to.set(spec["assigned_to"])

            assigned_names = ", ".join(user.username for user in spec["assigned_to"]) or spec["assignee"].username
            self.ensure_audit(
                action="Task Created",
                user=spec["assigned_by"],
                target=title,
                new_value=f"Assigned to: {assigned_names}",
            )
            self.ensure_audit(
                action="Task Updated",
                user=spec["assigned_by"],
                target=title,
                new_value=f"{status} | {task.priority} | {task.due_date}",
            )
            if created:
                for user in self.task_recipients(task):
                    self.ensure_notification(user, f"New task assigned: {task.title}")

            if completed:
                self.ensure_completion(task, spec["assignee"], due_date, remarks)

    def seed_follow_ups(self):
        completed_tasks = list(Task.objects.filter(Q(title__startswith="Self Task ") | Q(title__startswith="CEO Task "), status="Completed").order_by("title")[:40])
        for index, task in enumerate(completed_tasks):
            text = self.FOLLOW_UP_TEXTS[index % len(self.FOLLOW_UP_TEXTS)]
            follow_up, created = TaskFollowUp.objects.get_or_create(
                task=task,
                follow_up_by=self.amit,
                follow_up_text=text,
            )
            if created:
                self.ensure_audit(
                    action="Follow Up Added",
                    user=self.amit,
                    target=task.title,
                    new_value=follow_up.follow_up_text,
                )
                for user in self.task_recipients(task):
                    self.ensure_notification(user, f"Follow up added: {task.title}")

    def ensure_completion(self, task, completed_by, completion_date, notes):
        start_dt = timezone.make_aware(datetime.combine(completion_date, time(10, 0)))
        end_dt = start_dt + timedelta(minutes=60 + (task.id % 240))
        completion, created = TaskCompletion.objects.update_or_create(
            task=task,
            defaults={
                "completed_by": completed_by,
                "start_time": start_dt,
                "end_time": end_dt,
                "duration_minutes": int((end_dt - start_dt).total_seconds() // 60),
                "completion_notes": notes,
            },
        )
        TaskCompletion.objects.filter(pk=completion.pk).update(completion_date=completion_date)
        self.ensure_audit(
            action="Task Completed",
            user=completed_by,
            target=task.title,
            new_value=notes,
        )
        self.ensure_audit(
            action="Task Completion Logged",
            user=completed_by,
            target=task.title,
            new_value=f"Duration: {completion.duration_minutes} mins | Date: {completion_date}",
        )
        for user in self.task_recipients(task):
            self.ensure_notification(user, f"Task completed: {task.title}")

    def ensure_notification(self, user, message):
        if not SimpleNotification.objects.filter(user=user, message=message).exists():
            notify_user(user, message)

    def ensure_audit(self, action, user=None, target=None, old_value=None, new_value=None):
        filters = {
            "action": action,
            "user": user,
            "target": target,
            "old_value": old_value,
            "new_value": new_value,
        }
        if not AuditLog.objects.filter(**filters).exists():
            log_action(
                action=action,
                user=user,
                target=target,
                old_value=old_value,
                new_value=new_value,
            )

    def task_recipients(self, task):
        recipients = set(task.assigned_to.all())
        recipients.add(task.assignee)
        return recipients

    def random_time(self, start_hour, start_minute, end_hour, end_minute):
        start = start_hour * 60 + start_minute
        end = end_hour * 60 + end_minute
        minute = self.random.randint(start, end)
        return time(minute // 60, minute % 60)

    def task_due_date(self, position, overdue_indexes):
        if position < 80:
            return self.start_date + timedelta(days=(position * 7) % 180)
        elif position in overdue_indexes:
            return self.today - timedelta(days=position - 79)
        else:
            return self.today + timedelta(days=(position - 94) * 2)


    def task_description(self, position, kind):
        action = self.TASK_ACTIONS[position % len(self.TASK_ACTIONS)]
        noun = self.TASK_NOUNS[position % len(self.TASK_NOUNS)]
        owner_type = "self-owned" if kind == "self" else "CEO-assigned"
        return f"{action} {noun} as part of the six-month {owner_type} execution cycle."

    def completion_notes(self, position):
        notes = [
            "Completed and verified with screenshots.",
            "Closed after checklist validation.",
            "Finished with stakeholder confirmation.",
            "Completed and documented for review.",
        ]
        return notes[position % len(notes)]

    def incomplete_remarks(self, status):
        remarks = {
            "Pending": "Queued for owner review.",
            "In Progress": "Work is underway with expected progress this week.",
            "Blocked": "Blocked pending dependency or approval.",
        }
        return remarks[status]

    def seed_counts(self):
        return {
            "attendance": Attendance.objects.filter(
                user__username__in=self.MEMBER_USERNAMES,
                date__gte=self.start_date,
                date__lte=self.today,
            ).count(),
            "tasks": Task.objects.filter(Q(title__startswith="Self Task ") | Q(title__startswith="CEO Task ")).count(),
            "standups": StandupEntry.objects.filter(
                user__username__in=self.MEMBER_USERNAMES,
                date__gte=self.start_date,
                date__lte=self.today,
            ).exclude(date__week_day__in=[1, 7]).count(),
            "leaves": LeaveRequest.objects.filter(
                user__username__in=self.MEMBER_USERNAMES,
                from_date__gte=self.start_date,
                from_date__lte=self.today,
            ).count(),
            "lates": LateArrivalRequest.objects.filter(
                user__username__in=self.MEMBER_USERNAMES,
                date__gte=self.start_date,
                date__lte=self.today,
            ).count(),
            "follow_ups": TaskFollowUp.objects.filter(Q(task__title__startswith="Self Task ") | Q(task__title__startswith="CEO Task ")).count(),
            "notifications": SimpleNotification.objects.filter(
                Q(message__startswith="New task assigned: Self Task ")
                | Q(message__startswith="New task assigned: CEO Task ")
                | Q(message__startswith="Task completed: Self Task ")
                | Q(message__startswith="Task completed: CEO Task ")
                | Q(message__startswith="Follow up added: Self Task ")
                | Q(message__startswith="Follow up added: CEO Task ")
                | Q(message__startswith="Leave approved: ")
                | Q(message__startswith="Late request approved: ")
            ).count(),
            "audits": AuditLog.objects.filter(
                action__in=[
                    "Task Created",
                    "Task Updated",
                    "Task Completed",
                    "Task Completion Logged",
                    "Attendance Marked",
                    "Leave Approved",
                    "Late Approved",
                    "Follow Up Added",
                ]
            ).count(),
        }
