from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import AuditLog, SimpleNotification
from tasks.models import Task
from tasks.services import TaskService


class TaskWorkflowTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member = User.objects.create_user(username="vishal", password="Admin@123")
        self.other = User.objects.create_user(username="ishita", password="Admin@123")
        self.today = timezone.localdate()

    def create_task(self, **overrides):
        data = {
            "title": "Prepare launch checklist",
            "description": "Create the launch checklist.",
            "assignee": self.member,
            "assigned_by": self.ceo,
            "team": "Operations",
            "due_date": self.today + timedelta(days=2),
            "priority": "High",
            "weight_percentage": 10,
        }
        data.update(overrides)
        return TaskService.create_task(**data)

    def test_create_task_logs_and_notifies_assignee(self):
        task = self.create_task()

        self.assertEqual(task.assignee, self.member)
        self.assertTrue(AuditLog.objects.filter(action="Task Created", target=task.title).exists())
        self.assertTrue(SimpleNotification.objects.filter(user=self.member, message__contains=task.title).exists())

    def test_update_task_view_changes_task(self):
        task = self.create_task()
        self.client.login(username="amit", password="Admin@123")

        response = self.client.post(
            reverse("task_update", args=[task.id]),
            {
                "title": "Updated checklist",
                "description": task.description,
                "team": task.team,
                "assignee": self.member.id,
                "due_date": task.due_date,
                "priority": "Medium",
                "weight_percentage": 12,
                "blocked_by": "",
                "remarks": "Updated scope.",
            },
        )

        self.assertRedirects(response, reverse("task_detail", args=[task.id]))
        task.refresh_from_db()
        self.assertEqual(task.title, "Updated checklist")
        self.assertEqual(task.priority, "Medium")

    def test_dependency_validation_blocks_start_and_completion(self):
        blocker = self.create_task(title="Approve requirements")
        task = self.create_task(
            title="Start dependent task",
            blocked_by=blocker,
            priority="Critical",
        )

        with self.assertRaisesMessage(ValueError, "Cannot start"):
            TaskService.update_status(task=task, status="In Progress", updated_by=self.member)

        with self.assertRaisesMessage(ValueError, "Cannot complete"):
            TaskService.complete_task(task=task, completed_by=self.member)

        TaskService.complete_task(task=blocker, completed_by=self.member)
        TaskService.update_status(task=task, status="In Progress", updated_by=self.member)
        task.refresh_from_db()
        self.assertEqual(task.status, "In Progress")

    def test_overdue_logic(self):
        task = self.create_task(due_date=self.today - timedelta(days=1))
        self.assertTrue(task.is_overdue)

        TaskService.complete_task(task=task, completed_by=self.member)
        task.refresh_from_db()
        self.assertFalse(task.is_overdue)

    def test_member_cannot_access_another_members_task(self):
        task = self.create_task(assignee=self.other)
        self.client.login(username="vishal", password="Admin@123")

        response = self.client.get(reverse("task_detail", args=[task.id]))
        self.assertEqual(response.status_code, 403)

    def test_member_blocked_from_ceo_task_edit_route(self):
        task = self.create_task()
        self.client.login(username="vishal", password="Admin@123")

        response = self.client.get(reverse("task_update", args=[task.id]))
        self.assertEqual(response.status_code, 403)

    def test_delete_task(self):
        task = self.create_task()
        self.client.login(username="amit", password="Admin@123")

        response = self.client.post(reverse("task_delete", args=[task.id]))
        self.assertRedirects(response, reverse("task_list"))
        self.assertFalse(Task.objects.filter(id=task.id).exists())


from datetime import timedelta
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

# Corrected Imports: AuditLog is managed within the core application domain
from core.models import AuditLog
from tasks.models import Task, TaskCompletion
from tasks.services import TaskService
from tasks.completion_service import CompletionService


class TaskCompletionTimeTrackingCoreTests(TestCase):
    def setUp(self):
        # Establish deterministic stakeholder matrix
        self.ceo = User.objects.create_user(username="amit", password="SecurePassword123")
        self.developer = User.objects.create_user(username="vishal", password="SecurePassword123")
        self.unauthorized_user = User.objects.create_user(username="suraj", password="SecurePassword123")
        self.base_date = timezone.localdate()

        # Build initial target workflow node
        self.task = TaskService.create_task(
            title="Integrate Phase B Architectural System",
            description="Process completion core domain engine tools mapping state rules.",
            assignee=self.developer,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.base_date + timedelta(days=3),
            priority="High",
            weight_percentage=15
        )

        # Set up precise mock execution timelines
        self.now = timezone.now()
        self.start_time = self.now - timedelta(hours=2)
        self.end_time = self.now

    def test_successful_time_tracking_completion_creation(self):
        """
        Verifies database metrics mapping fields, accurate duration calculation,
        and Option A date reporting flags are set properly.
        """
        completion = CompletionService.create_completion(
            task=self.task,
            completed_by=self.developer,
            start_time=self.start_time,
            end_time=self.end_time,
            completion_notes="Engine deployment validation checks verify structural accuracy."
        )

        # Verify instance and duration math correctness
        self.assertIsNotNone(completion.id)
        self.assertEqual(completion.duration_minutes, 120)

        # Verify Option A sync changes reflected on parent model container
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "Completed")
        self.assertEqual(self.task.completion_date, self.base_date)

    def test_duplicate_completion_not_allowed(self):
        """
        Ensures a task cannot register more than a single completion entry record,
        safeguarding the OneToOne structural relationship matrix against duplicate entries.
        """
        # Commit the original baseline completion log payload
        CompletionService.create_completion(
            task=self.task,
            completed_by=self.developer,
            start_time=self.start_time,
            end_time=self.end_time,
            completion_notes="First execution run log details entry packet."
        )

        # A secondary attempt on the exact same task node must raise a ValidationError
        with self.assertRaises(ValidationError):
            CompletionService.create_completion(
                task=self.task,
                completed_by=self.developer,
                start_time=self.start_time + timedelta(hours=1),
                end_time=self.end_time + timedelta(hours=2),
                completion_notes="Duplicate racing attempt that should fail fast."
            )

    def test_multi_user_assignment_integration(self):
        """
        Verifies Phase A multi-assignment compatibility parameters. Ensures team
        co-assignees are authorized to successfully close shared tasks.
        """
        co_assignee = User.objects.create_user(username="ishita", password="SecurePassword123")
        self.task.assigned_to.add(co_assignee)

        # Execute completion logging cycle using the secondary team member
        completion = CompletionService.create_completion(
            task=self.task,
            completed_by=co_assignee,
            start_time=self.start_time,
            end_time=self.end_time,
            completion_notes="Cross-verified and logged closed by team co-assignee."
        )
        self.assertIsNotNone(completion.id)

        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "Completed")

    def test_chronological_time_constraint_boundary(self):
        """
        Ensures system schema business rules fail fast and raise a ValidationError
        when end_time occurs before or at the same time as start_time.
        """
        with self.assertRaises(ValidationError):
            CompletionService.create_completion(
                task=self.task,
                completed_by=self.developer,
                start_time=self.end_time,
                end_time=self.start_time,
                completion_notes="Invalid backward chronological tracking sequence test."
            )

    def test_unresolved_dependencies_prevent_task_closure(self):
        """
        Asserts sequential milestone constraints reject premature task completion
        entries when blocked by an uncompleted dependency node.
        """
        blocked_task = TaskService.create_task(
            title="Downstream Optimization Pass Block Node",
            description="Dependent step run operations.",
            assignee=self.developer,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.base_date + timedelta(days=4),
            blocked_by=self.task
        )

        # Verify that attempting to close a blocked task fails validation
        with self.assertRaises(ValidationError):
            CompletionService.create_completion(
                task=blocked_task,
                completed_by=self.developer,
                start_time=self.start_time,
                end_time=self.end_time,
                completion_notes="Premature execution trigger event."
            )

    def test_operational_updates_and_audit_trails(self):
        """
        Checks operational modification logs, tracking duration re-calculations
        and old-vs-new delta properties inside the system audit tables.
        """
        completion = CompletionService.create_completion(
            task=self.task,
            completed_by=self.developer,
            start_time=self.start_time,
            end_time=self.end_time,
            completion_notes="Initial baseline data capture tracking metadata."
        )

        # Shift timeline backward an extra 30 minutes to expand duration
        adjusted_start = self.start_time - timedelta(minutes=30)

        CompletionService.update_completion(
            completion=completion,
            updated_by=self.developer,
            start_time=adjusted_start,
            end_time=self.end_time,
            completion_notes="Expanded logging context information analytics tracking."
        )

        completion.refresh_from_db()
        self.assertEqual(completion.duration_minutes, 150)

        # Verify systemic logging tracking entries match
        self.assertTrue(
            AuditLog.objects.filter(action="Task Completion Updated", target=self.task.title).exists()
        )

    def test_workflow_deletion_retains_status_and_clears_reporting_date(self):
        """
        Confirms administrative log deletion isolates status modifications:
        clears reporting dates but leaves Task status as 'Completed' to prevent dashboard churn.
        """
        completion = CompletionService.create_completion(
            task=self.task,
            completed_by=self.developer,
            start_time=self.start_time,
            end_time=self.end_time,
            completion_notes="Telemetry metrics log record build pass execution."
        )

        # Execute executive administrative log extraction removal run
        CompletionService.delete_completion(completion=completion, deleted_by=self.ceo)

        self.task.refresh_from_db()

        # Assert specific isolated state transitions are verified
        self.assertEqual(self.task.status, "Completed")  # Preserves status for dashboard integrity
        self.assertIsNone(self.task.completion_date)  # Clears Option A reporting index field

        # Verify removal metrics are verified inside logs
        self.assertTrue(
            AuditLog.objects.filter(action="Task Completion Deleted", target=self.task.title).exists()
        )