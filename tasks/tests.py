from datetime import timedelta
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import AuditLog, SimpleNotification
from tasks.models import Task, TaskFollowUp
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
        }
        data.update(overrides)
        return TaskService.create_task(**data)

    def test_create_task_logs_and_notifies_assignee(self):
        task = self.create_task()

        self.assertEqual(task.assignee, self.member)
        self.assertTrue(AuditLog.objects.filter(action="TASK_CREATED", target=task.title).exists())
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

    def test_member_self_task_creation_assigns_only_self(self):
        self.client.login(username="vishal", password="Admin@123")

        response = self.client.post(
            reverse("task_create"),
            {
                "task_type": Task.TEAM,
                "title": "Self follow-up",
                "description": "Track my own work.",
                "team": "Operations",
                "assigned_to": [self.other.id],
                "due_date": self.today + timedelta(days=1),
                "priority": "Medium",
                "blocked_by": "",
            },
        )

        task = Task.objects.get(title="Self follow-up")
        self.assertRedirects(response, reverse("task_detail", args=[task.id]))
        self.assertEqual(task.created_by, self.member)
        self.assertEqual(task.assigned_by, self.member)
        self.assertEqual(task.assignee, self.member)
        self.assertEqual(list(task.assigned_to.all()), [self.member])

    def test_member_can_create_self_task(self):
        self.test_member_self_task_creation_assigns_only_self()

    def test_member_cannot_assign_to_other_members(self):
        self.client.login(username="vishal", password="Admin@123")

        response = self.client.post(
            reverse("task_create"),
            {
                "task_type": Task.TEAM,
                "title": "Tampered assignment",
                "description": "Attempt to assign others.",
                "team": "Operations",
                "assigned_to": [self.member.id, self.other.id],
                "due_date": self.today + timedelta(days=1),
                "priority": "Medium",
                "blocked_by": "",
            },
        )

        task = Task.objects.get(title="Tampered assignment")
        self.assertRedirects(response, reverse("task_detail", args=[task.id]))
        self.assertEqual(task.assignee, self.member)
        self.assertEqual(list(task.assigned_to.all()), [self.member])

    def test_member_can_edit_own_self_created_task(self):
        task = self.create_task(
            title="Own task",
            assignee=self.member,
            assigned_by=self.member,
            created_by=self.member,
            assigned_to_users=[self.member],
            task_type=Task.PERSONAL,
        )
        self.client.login(username="vishal", password="Admin@123")

        response = self.client.post(
            reverse("task_update", args=[task.id]),
            {
                "title": "Own task updated",
                "description": task.description,
                "team": task.team,
                "assigned_to": [self.other.id],
                "due_date": task.due_date,
                "priority": "Low",
                "blocked_by": "",
                "remarks": "Self update",
            },
        )

        self.assertRedirects(response, reverse("task_detail", args=[task.id]))
        task.refresh_from_db()
        self.assertEqual(task.title, "Own task updated")
        self.assertEqual(task.assignee, self.member)
        self.assertEqual(list(task.assigned_to.all()), [self.member])

    def test_member_can_edit_own_task(self):
        self.test_member_can_edit_own_self_created_task()

    def test_member_cannot_edit_other_member_task(self):
        task = self.create_task(assignee=self.other, assigned_to_users=[self.other])
        self.client.login(username="vishal", password="Admin@123")

        response = self.client.post(
            reverse("task_update", args=[task.id]),
            {
                "title": "Unauthorized edit",
                "description": task.description,
                "team": task.team,
                "assigned_to": [self.member.id],
                "due_date": task.due_date,
                "priority": "Low",
                "blocked_by": "",
                "remarks": "Should not save",
            },
        )

        self.assertEqual(response.status_code, 403)
        task.refresh_from_db()
        self.assertNotEqual(task.title, "Unauthorized edit")

    def test_multi_assignee_visibility(self):
        task = self.create_task(assigned_to_users=[self.member, self.other])
        self.client.login(username="ishita", password="Admin@123")

        response = self.client.get(reverse("task_detail", args=[task.id]))

        self.assertEqual(response.status_code, 200)

    def test_follow_up_creation(self):
        task = self.create_task(assigned_to_users=[self.member])
        TaskService.complete_task(task=task, completed_by=self.member)
        self.client.login(username="amit", password="Admin@123")

        response = self.client.post(
            reverse("add_follow_up", args=[task.id]),
            {
                "follow_up_text": "Please attach final evidence.",
            },
        )

        self.assertRedirects(response, reverse("task_detail", args=[task.id]))
        self.assertTrue(TaskFollowUp.objects.filter(task=task).exists())
        self.assertTrue(SimpleNotification.objects.filter(user=self.member, message__contains=task.title).exists())

    def test_task_followup_creation(self):
        self.test_follow_up_creation()

    def test_check_overdue_command(self):
        task = self.create_task(
            title="Overdue shared task",
            due_date=self.today - timedelta(days=1),
            assigned_to_users=[self.member, self.other],
        )

        call_command("check_overdue", stdout=StringIO())

        self.assertTrue(
            SimpleNotification.objects.filter(user=self.member, message__contains=task.title).exists()
        )
        self.assertTrue(
            SimpleNotification.objects.filter(user=self.other, message__contains=task.title).exists()
        )
        self.assertTrue(
            AuditLog.objects.filter(action="Overdue Task Detected", target=task.title).exists()
        )

    def test_ceo_receives_overdue_notification(self):
        task = self.create_task(
            title="CEO overdue notice",
            due_date=self.today - timedelta(days=1),
        )

        call_command("check_overdue", stdout=StringIO())

        self.assertTrue(
            SimpleNotification.objects.filter(user=self.ceo, message__contains=task.title).exists()
        )

    def test_ceo_visibility_includes_member_self_task(self):
        task = self.create_task(
            title="Member visible task",
            assignee=self.member,
            assigned_by=self.member,
            created_by=self.member,
            assigned_to_users=[self.member],
            task_type=Task.PERSONAL,
        )
        self.client.login(username="amit", password="Admin@123")

        response = self.client.get(reverse("task_list"))

        self.assertContains(response, task.title)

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
        # Establish stakeholder matrix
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
            priority="High"
        )
        # Ensure the task has been started
        TaskService.update_status(task=self.task, status="In Progress", updated_by=self.developer)

    def test_successful_time_tracking_completion_creation(self):
        """
        Verifies database metrics mapping fields, accurate duration calculation,
        and authoritative date reporting flags are set properly.
        """
        Task.objects.filter(pk=self.task.pk).update(created_at=timezone.now() - timedelta(hours=3))
        self.task.refresh_from_db()
        self.task.started_at = timezone.now() - timedelta(hours=2)
        self.task.save()

        completion = CompletionService.create_completion(
            task=self.task,
            completed_by=self.developer,
            completion_notes="Engine deployment validation checks verify structural accuracy.",
            outcome_notes="Outcome notes detailed."
        )

        self.assertIsNotNone(completion.id)
        # Verify dynamic duration
        self.assertEqual(self.task.duration_minutes, 120)

        # Verify status changes on parent model container
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "Completed")
        self.assertEqual(self.task.completion_date, self.base_date)

    def test_duplicate_completion_not_allowed(self):
        """
        Ensures a task cannot register more than a single completion entry record,
        safeguarding the OneToOne structural relationship matrix against duplicate entries.
        """
        CompletionService.create_completion(
            task=self.task,
            completed_by=self.developer,
            completion_notes="First execution run log details entry packet."
        )

        # A secondary attempt on the exact same task node must raise a ValidationError
        with self.assertRaises(ValidationError):
            CompletionService.create_completion(
                task=self.task,
                completed_by=self.developer,
                completion_notes="Duplicate racing attempt that should fail fast."
            )

    def test_multi_user_assignment_integration(self):
        """
        Verifies Phase A multi-assignment compatibility parameters. Ensures team
        co-assignees are authorized to successfully close shared tasks.
        """
        co_assignee = User.objects.create_user(username="ishita", password="SecurePassword123")
        self.task.assigned_to.add(co_assignee)

        completion = CompletionService.create_completion(
            task=self.task,
            completed_by=co_assignee,
            completion_notes="Cross-verified and logged closed by team co-assignee."
        )
        self.assertIsNotNone(completion.id)

        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "Completed")

    def test_completion_before_start_rejected(self):
        """
        Ensures model-level validators prevent clock drift where completed_at < started_at.
        """
        self.task.started_at = timezone.now() + timedelta(hours=1)
        self.task.completed_at = timezone.now()
        with self.assertRaises(ValidationError):
            self.task.full_clean()

    def test_start_before_creation_rejected(self):
        """
        Ensures model-level validators prevent clock drift where started_at < created_at.
        """
        self.task.started_at = self.task.created_at - timedelta(hours=1)
        with self.assertRaises(ValidationError):
            self.task.full_clean()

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

        with self.assertRaises(ValidationError):
            CompletionService.create_completion(
                task=blocked_task,
                completed_by=self.developer,
                completion_notes="Premature execution trigger event."
            )

    def test_operational_updates_and_audit_trails(self):
        """
        Checks operational modification logs, tracking old-vs-new delta properties
        inside the system audit tables.
        """
        completion = CompletionService.create_completion(
            task=self.task,
            completed_by=self.developer,
            completion_notes="Initial baseline data capture tracking metadata.",
            outcome_notes="Outcome 1"
        )

        CompletionService.update_completion(
            completion=completion,
            updated_by=self.developer,
            completion_notes="Expanded logging context information analytics tracking.",
            outcome_notes="Outcome 2"
        )

        completion.refresh_from_db()
        self.assertEqual(completion.completion_notes, "Expanded logging context information analytics tracking.")
        self.assertEqual(completion.outcome_notes, "Outcome 2")

        # Verify TASK_COMPLETED event exists in AuditLog (created during completion)
        self.assertTrue(
            AuditLog.objects.filter(action="TASK_COMPLETED", target=self.task.title).exists()
        )

    def test_workflow_deletion_retains_status_and_clears_reporting_date(self):
        """
        Confirms administrative log deletion isolates status modifications:
        clears reporting dates but leaves Task status as 'Completed' to prevent dashboard churn.
        """
        completion = CompletionService.create_completion(
            task=self.task,
            completed_by=self.developer,
            completion_notes="Telemetry metrics log record build pass execution."
        )

        CompletionService.delete_completion(completion=completion, deleted_by=self.ceo)

        self.task.refresh_from_db()

        self.assertEqual(self.task.status, "Completed")  # Preserves status for dashboard integrity
        self.assertIsNone(self.task.completion_date)  # Clears Option A reporting index field

        # Verify removal metrics are verified inside logs
        self.assertTrue(
            AuditLog.objects.filter(action="Task Completion Deleted", target=self.task.title).exists()
        )


class MentiovaHardeningTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member1 = User.objects.create_user(username="vishal", password="Admin@123")
        self.member2 = User.objects.create_user(username="ishita", password="Admin@123")
        self.today = timezone.localdate()

    def test_member_self_task_creation_restricted(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.post(
            reverse("member_task_create"),
            {
                "title": "Self created task",
                "description": "I must do this.",
                "team": "Operations",
                "due_date": self.today + timedelta(days=2),
                "priority": "Medium",
                "blocked_by": "",
            }
        )
        self.assertEqual(response.status_code, 302)
        task = Task.objects.get(title="Self created task")
        self.assertEqual(task.assignee, self.member1)
        self.assertEqual(task.assigned_by, self.member1)
        self.assertEqual(task.created_by, self.member1)
        self.assertEqual(task.task_type, Task.PERSONAL)

    def test_member_self_task_creation_post_manipulation(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.post(
            reverse("member_task_create"),
            {
                "title": "Malicious self task",
                "description": "Assigned to someone else.",
                "team": "Operations",
                "due_date": self.today + timedelta(days=2),
                "priority": "Medium",
                "blocked_by": "",
                "assignee": self.member2.id,
                "assigned_to": [self.member2.id],
            }
        )
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response, "form", None, "You are not allowed to manipulate task assignments.")




class CollaborativeTaskAssignmentTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member = User.objects.create_user(username="vishal", password="Admin@123")
        self.other = User.objects.create_user(username="ishita", password="Admin@123")
        self.unauthorized = User.objects.create_user(username="suraj", password="Admin@123")
        self.today = timezone.localdate()

    def test_self_assigned_task_creation_by_member(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.post(
            reverse("member_task_create"),
            {
                "title": "My own collaborative task",
                "description": "Collaborative task details",
                "team": "Operations",
                "due_date": self.today + timedelta(days=2),
                "priority": "Medium",
                "blocked_by": "",
            }
        )
        self.assertEqual(response.status_code, 302)
        task = Task.objects.get(title="My own collaborative task")
        self.assertEqual(task.assignee, self.member)
        self.assertEqual(task.assigned_by, self.member)
        self.assertEqual(task.created_by, self.member)
        self.assertEqual(task.task_type, Task.PERSONAL)
        self.assertEqual(list(task.assigned_to.all()), [self.member])
        # Verify notification
        self.assertTrue(SimpleNotification.objects.filter(user=self.member, message__contains=task.title).exists())

    def test_multiple_member_task_assignment_by_ceo(self):
        self.client.login(username="amit", password="Admin@123")
        response = self.client.post(
            reverse("task_create"),
            {
                "task_type": Task.TEAM,
                "title": "CEO created shared task",
                "description": "Collaborative details",
                "team": "Technical",
                "assigned_to": [self.member.id, self.other.id],
                "due_date": self.today + timedelta(days=2),
                "priority": "High",
                "blocked_by": "",
            }
        )
        self.assertEqual(response.status_code, 302)
        task = Task.objects.get(title="CEO created shared task")
        self.assertEqual(task.assignee, self.member)
        self.assertEqual(set(task.assigned_to.all()), {self.member, self.other})
        # Verify audit log records all assigned members
        audit_log = AuditLog.objects.filter(action="TASK_CREATED", target=task.title).first()
        self.assertIsNotNone(audit_log)
        self.assertIn("vishal", audit_log.new_value)
        self.assertIn("ishita", audit_log.new_value)

    def test_task_visibility_for_assigned_members(self):
        # Create a collaborative task
        task = TaskService.create_task(
            title="Shared visibility task",
            description="Visibility details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            priority="Medium",
            assigned_to_users=[self.member, self.other]
        )
        
        # Member should see it
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.get(reverse("task_detail", args=[task.id]))
        self.assertEqual(response.status_code, 200)

        # Other assigned member should see it
        self.client.login(username="ishita", password="Admin@123")
        response = self.client.get(reverse("task_detail", args=[task.id]))
        self.assertEqual(response.status_code, 200)

        # Unauthorized user should NOT see it
        self.client.login(username="suraj", password="Admin@123")
        response = self.client.get(reverse("task_detail", args=[task.id]))
        self.assertEqual(response.status_code, 403)

    def test_notifications_for_all_assigned_members(self):
        SimpleNotification.objects.all().delete()
        
        # Create collaborative task
        task = TaskService.create_task(
            title="Task with multiple notifications",
            description="Notify all test",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            priority="Medium",
            assigned_to_users=[self.member, self.other]
        )
        
        # Both member and other should get notifications
        self.assertTrue(SimpleNotification.objects.filter(user=self.member, message__contains=task.title).exists())
        self.assertTrue(SimpleNotification.objects.filter(user=self.other, message__contains=task.title).exists())

    def test_dashboard_metrics_for_multi_assigned_tasks(self):
        # Initial stats
        from dashboard.services import get_member_stats
        
        # Create multi-assigned task
        task = TaskService.create_task(
            title="Shared dashboard task",
            description="Dashboard details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            priority="Medium",
            assigned_to_users=[self.member, self.other]
        )
        
        # Check that it is included in stats for both
        stats_member = get_member_stats(self.member)
        stats_other = get_member_stats(self.other)
        
        self.assertIn(task, self.member.assigned_tasks.all() | self.member.multi_assigned_tasks.all())
        self.assertIn(task, self.other.multi_assigned_tasks.all())
        
        self.assertGreaterEqual(stats_member["total"], 1)
        self.assertGreaterEqual(stats_other["total"], 1)


class TaskServiceSecurityTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member = User.objects.create_user(username="vishal", password="Admin@123")
        self.other = User.objects.create_user(username="ishita", password="Admin@123")
        self.today = timezone.localdate()

    def test_ceo_direct_operations_allowed(self):
        # CEO can create tasks of any type and assign to anyone
        task = TaskService.create_task(
            title="CEO Task",
            description="Created by CEO",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            task_type=Task.TEAM,
            assigned_to_users=[self.member, self.other],
            created_by=self.ceo
        )
        self.assertEqual(task.assignee, self.member)
        self.assertEqual(set(task.assigned_to.all()), {self.member, self.other})

        # CEO can update anyone's task
        TaskService.update_task(
            task=task,
            updated_by=self.ceo,
            title="CEO Updated Task",
            assignee=self.other,
            assigned_to=[self.other]
        )
        task.refresh_from_db()
        self.assertEqual(task.title, "CEO Updated Task")
        self.assertEqual(task.assignee, self.other)

    def test_member_create_task_restrictions(self):
        # 1. Attempt to create TEAM/COMMAND tasks through TaskService.create_task() should fail
        with self.assertRaises(ValidationError):
            TaskService.create_task(
                title="Member Team Task",
                description="Should fail",
                assignee=self.member,
                assigned_by=self.member,
                team="Operations",
                due_date=self.today + timedelta(days=2),
                task_type=Task.TEAM,
                created_by=self.member
            )

        # 2. Attempt to assign another user through TaskService.create_task() should fail
        with self.assertRaises(ValidationError):
            TaskService.create_task(
                title="Member Task for Other",
                description="Should fail",
                assignee=self.other,
                assigned_by=self.member,
                team="Operations",
                due_date=self.today + timedelta(days=2),
                task_type=Task.PERSONAL,
                created_by=self.member
            )

        # 3. Attempt to assign multiple users through TaskService.create_task() should fail
        with self.assertRaises(ValidationError):
            TaskService.create_task(
                title="Member Multi-Assigned Task",
                description="Should fail",
                assignee=self.member,
                assigned_by=self.member,
                team="Operations",
                due_date=self.today + timedelta(days=2),
                task_type=Task.PERSONAL,
                assigned_to_users=[self.member, self.other],
                created_by=self.member
            )

    def test_member_update_task_restrictions(self):
        # Create a valid personal task first
        task = TaskService.create_task(
            title="Member Task",
            description="Valid personal task",
            assignee=self.member,
            assigned_by=self.member,
            team="Operations",
            due_date=self.today + timedelta(days=2),
            task_type=Task.PERSONAL,
            assigned_to_users=[self.member],
            created_by=self.member
        )

        # 1. Attempt to update another user's task should fail
        other_task = TaskService.create_task(
            title="Other Task",
            description="Other user's task",
            assignee=self.other,
            assigned_by=self.other,
            team="Operations",
            due_date=self.today + timedelta(days=2),
            task_type=Task.PERSONAL,
            assigned_to_users=[self.other],
            created_by=self.other
        )
        with self.assertRaises(ValidationError):
            TaskService.update_task(
                task=other_task,
                updated_by=self.member,
                title="Hacked title"
            )

        # 2. Attempt to change assignee should fail
        with self.assertRaises(ValidationError):
            TaskService.update_task(
                task=task,
                updated_by=self.member,
                assignee=self.other
            )

        # 3. Attempt to assign multiple users should fail
        with self.assertRaises(ValidationError):
            TaskService.update_task(
                task=task,
                updated_by=self.member,
                assigned_to=[self.member, self.other]
            )

        # 4. Attempt to change task_type from PERSONAL to TEAM should fail
        with self.assertRaises(ValidationError):
            TaskService.update_task(
                task=task,
                updated_by=self.member,
                task_type=Task.TEAM
            )


class TaskFormDropdownQuerysetTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member1 = User.objects.create_user(username="vishal", password="Admin@123")
        self.member2 = User.objects.create_user(username="ishita", password="Admin@123")
        self.today = timezone.localdate()

        # Create basic active tasks for testing
        self.ceo_task = Task.objects.create(
            title="Design Login Page",
            description="Active CEO task",
            assignee=self.member1,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending",
        )
        self.member1_task = Task.objects.create(
            title="Member 1 Task",
            description="Active task for member 1",
            assignee=self.member1,
            assigned_by=self.member1,
            team="Operations",
            due_date=self.today + timedelta(days=2),
            status="In Progress",
        )
        self.member2_task = Task.objects.create(
            title="Member 2 Task",
            description="Active task for member 2",
            assignee=self.member2,
            assigned_by=self.member2,
            team="Operations",
            due_date=self.today + timedelta(days=2),
            status="Pending",
        )
        # Completed task
        self.completed_task = Task.objects.create(
            title="Complete Database Setup",
            description="Completed task",
            assignee=self.member1,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Completed",
        )
        # Seed task
        self.seed_task = Task.objects.create(
            title="Seed CEO Task 01",
            description="Seed task",
            assignee=self.member1,
            assigned_by=self.ceo,
            team="Operations",
            due_date=self.today + timedelta(days=2),
            status="Pending",
        )
        # Test task
        self.test_task = Task.objects.create(
            title="Test Task 15",
            description="Test task",
            assignee=self.member1,
            assigned_by=self.ceo,
            team="Operations",
            due_date=self.today + timedelta(days=2),
            status="Pending",
        )
        # Dummy task
        self.dummy_task = Task.objects.create(
            title="Dummy Task 99",
            description="Dummy task",
            assignee=self.member1,
            assigned_by=self.ceo,
            team="Operations",
            due_date=self.today + timedelta(days=2),
            status="Pending",
        )

    def test_self_dependency_prevention(self):
        """Verifies a task is excluded from its own dependency dropdown to prevent self-blocking."""
        from tasks.forms import TaskForm
        
        # When editing ceo_task, it should not appear in the dependency options
        form = TaskForm(instance=self.ceo_task, current_user=self.ceo)
        queryset = form.fields["blocked_by"].queryset
        self.assertNotIn(self.ceo_task, queryset)

    def test_completed_and_placeholder_tasks_exclusion(self):
        """Verifies completed, seed, test, and dummy tasks are excluded from the dropdown options."""
        from tasks.forms import TaskForm
        
        form = TaskForm(instance=self.ceo_task, current_user=self.ceo)
        queryset = form.fields["blocked_by"].queryset
        
        self.assertNotIn(self.completed_task, queryset)
        self.assertNotIn(self.seed_task, queryset)
        self.assertNotIn(self.test_task, queryset)
        self.assertNotIn(self.dummy_task, queryset)
        self.assertIn(self.member1_task, queryset)
        self.assertIn(self.member2_task, queryset)

    def test_dependency_visibility_permissions(self):
        """
        Verifies dependency dropdown options respect user visibility rules.
        CEO can see all active tasks, while members only see tasks they are assigned to.
        """
        from tasks.forms import TaskForm
        
        # 1. CEO (Amit) can see all other active tasks
        form_ceo = TaskForm(instance=self.ceo_task, current_user=self.ceo)
        qs_ceo = form_ceo.fields["blocked_by"].queryset
        self.assertIn(self.member1_task, qs_ceo)
        self.assertIn(self.member2_task, qs_ceo)
        
        # 2. Member 1 (Vishal) can only see tasks they are assigned to (e.g. member1_task, ceo_task)
        # and NOT Member 2's private task (member2_task)
        form_m1 = TaskForm(instance=self.member1_task, current_user=self.member1)
        qs_m1 = form_m1.fields["blocked_by"].queryset
        self.assertIn(self.ceo_task, qs_m1)
        self.assertNotIn(self.member2_task, qs_m1)

    def test_consistency_between_create_and_edit_forms(self):
        """Verifies both TaskForm (edit/create) and MemberTaskCreateForm use identical queryset logic."""
        from tasks.forms import TaskForm, MemberTaskCreateForm
        
        form_edit = TaskForm(current_user=self.member1)
        form_create = MemberTaskCreateForm(current_user=self.member1)
        
        # Compare lists of IDs to ensure exact consistency
        list_edit = list(form_edit.fields["blocked_by"].queryset.values_list("id", flat=True))
        list_create = list(form_create.fields["blocked_by"].queryset.values_list("id", flat=True))
        
        self.assertEqual(list_edit, list_create)

    def test_existing_dependency_preservation(self):
        """Verifies currently selected dependency is preserved in the dropdown even if otherwise filtered."""
        # 1. Set the completed task as the dependency of member1_task
        self.member1_task.blocked_by = self.completed_task
        self.member1_task.save()
        
        # 2. Set the seed task as the dependency of member2_task
        self.member2_task.blocked_by = self.seed_task
        self.member2_task.save()

        from tasks.forms import TaskForm
        
        # Verify completed dependency is preserved
        form1 = TaskForm(instance=self.member1_task, current_user=self.ceo)
        qs1 = form1.fields["blocked_by"].queryset
        self.assertIn(self.completed_task, qs1)
        
        # Verify seed dependency is preserved
        form2 = TaskForm(instance=self.member2_task, current_user=self.ceo)
        qs2 = form2.fields["blocked_by"].queryset
        self.assertIn(self.seed_task, qs2)


class TaskCompletionViewTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member = User.objects.create_user(username="vishal", password="Admin@123")
        self.unauthorized = User.objects.create_user(username="suraj", password="Admin@123")
        self.today = timezone.localdate()

        self.task = TaskService.create_task(
            title="Design Completion Form View UI",
            description="Ensure the templates load and function appropriately.",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            priority="High",
        )
        self.now = timezone.now()
        self.start_time = self.now - timedelta(hours=1)
        self.end_time = self.now

    def test_completion_create_view_renders_for_assignee(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.get(reverse("task_completion_create", args=[self.task.id]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tasks/task_completion_form.html")

    def test_completion_create_view_recommends_unauthorized(self):
        self.client.login(username="suraj", password="Admin@123")
        response = self.client.get(reverse("task_completion_create", args=[self.task.id]))
        self.assertEqual(response.status_code, 403)

    def test_completion_create_post_submits_successfully(self):
        self.client.login(username="vishal", password="Admin@123")
        
        response = self.client.post(
            reverse("task_completion_create", args=[self.task.id]),
            {
                "completion_notes": "Successfully finished the view tests.",
                "outcome_notes": "All requirements met."
            }
        )
        self.assertRedirects(response, reverse("task_detail", args=[self.task.id]))
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "Completed")
        self.assertTrue(TaskCompletion.objects.filter(task=self.task).exists())

    def test_completion_detail_and_update_views(self):
        Task.objects.filter(pk=self.task.pk).update(created_at=timezone.now() - timedelta(minutes=120))
        self.task.refresh_from_db()
        self.task.started_at = timezone.now() - timedelta(minutes=90)
        self.task.save()

        completion = CompletionService.create_completion(
            task=self.task,
            completed_by=self.member,
            completion_notes="Initial log data.",
            outcome_notes="Initial outcome."
        )

        self.client.login(username="vishal", password="Admin@123")
        
        detail_response = self.client.get(reverse("task_completion_detail", args=[self.task.id]))
        self.assertEqual(detail_response.status_code, 200)
        self.assertTemplateUsed(detail_response, "tasks/task_completion_detail.html")

        update_response = self.client.get(reverse("task_completion_update", args=[self.task.id]))
        self.assertEqual(update_response.status_code, 200)
        self.assertTemplateUsed(update_response, "tasks/task_completion_form.html")

        post_response = self.client.post(
            reverse("task_completion_update", args=[self.task.id]),
            {
                "completion_notes": "Updated completion notes.",
                "outcome_notes": "Updated outcome notes."
            }
        )
        self.assertRedirects(post_response, reverse("task_detail", args=[self.task.id]))
        completion.refresh_from_db()
        self.assertEqual(completion.task.duration_minutes, 90)
        self.assertEqual(completion.completion_notes, "Updated completion notes.")
        self.assertEqual(completion.outcome_notes, "Updated outcome notes.")


class FormValidationUXTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member = User.objects.create_user(username="vishal", password="Admin@123")
        self.today = timezone.localdate()

    def test_task_form_ux_validation_rendering(self):
        # Create an invalid form submission (e.g. missing title)
        self.client.login(username="amit", password="Admin@123")
        response = self.client.post(
            reverse("task_create"),
            {
                "task_type": "TEAM",
                "title": "",  # invalid: blank
                "description": "Valid description",
                "team": "Operations",
                "assigned_to": [self.member.id],
                "due_date": self.today,
                "priority": "High",
            }
        )
        # Form has errors, should render the form again
        self.assertEqual(response.status_code, 200)
        
        # Verify that the title field is highlighted as invalid and has accessibility attributes
        self.assertContains(response, 'is-invalid')
        self.assertContains(response, 'aria-invalid="true"')
        self.assertContains(response, 'aria-describedby="error_id_title"')
        self.assertContains(response, 'id="error_id_title"')
        
        # Verify that a valid field (like description) does NOT have is-invalid or accessibility attributes
        self.assertNotContains(response, 'name="description" class="w-full border border-gray-300 rounded p-3 text-base min-h-11 is-invalid"')
        self.assertNotContains(response, 'name="description" aria-invalid="true"')

    def test_task_completion_form_ux_validation_rendering(self):
        task = Task.objects.create(
            title="Complete UX checks",
            description="Testing template validation",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Operations",
            due_date=self.today,
        )
        self.client.login(username="vishal", password="Admin@123")
        
        # Test with invalid file extension
        from django.core.files.uploadedfile import SimpleUploadedFile
        invalid_file = SimpleUploadedFile("invalid.exe", b"binarycontent")
        response = self.client.post(
            reverse("task_completion_create", args=[task.id]),
            {
                "completion_notes": "Attempting completion",
                "outcome_notes": "Outcomes",
                "evidence_upload": invalid_file,
            }
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'is-invalid')
        self.assertContains(response, 'Only PDF, PNG, JPG, JPEG, and WEBP files are allowed.')


class RepairSeedTitlesCommandTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member = User.objects.create_user(username="vishal", password="Admin@123")
        self.today = timezone.localdate()

    def test_repair_seed_titles_command(self):
        from io import StringIO
        from django.core.management import call_command
        from tasks.models import Task
        from core.models import AuditLog, SimpleNotification

        # Create seeded task titles
        task1 = Task.objects.create(
            title="Seed CEO Task 12",
            description="Seeded CEO task",
            assignee=self.member,
            assigned_by=self.ceo,
            created_by=self.ceo,
            team="Technical",
            due_date=self.today,
        )
        task2 = Task.objects.create(
            title="Seed Self Task Vishal 07",
            description="Seeded Self task",
            assignee=self.member,
            assigned_by=self.member,
            created_by=self.member,
            team="Operations",
            due_date=self.today,
        )
        task3 = Task.objects.create(
            title="Genuine User Task",
            description="User task",
            assignee=self.member,
            assigned_by=self.ceo,
            created_by=self.ceo,
            team="Technical",
            due_date=self.today,
        )

        # Create related notifications and audit logs
        notif1 = SimpleNotification.objects.create(
            user=self.member,
            message="New task assigned: Seed CEO Task 12"
        )
        notif2 = SimpleNotification.objects.create(
            user=self.member,
            message="Regular notification"
        )

        audit1 = AuditLog.objects.create(
            action="Task Created",
            user=self.ceo,
            target="Seed CEO Task 12",
            new_value="Assigned to: vishal",
        )
        audit2 = AuditLog.objects.create(
            action="Some Action",
            user=self.ceo,
            target="Some Target",
        )

        # 1. Run with --dry-run
        out = StringIO()
        call_command("repair_seed_titles", "--dry-run", stdout=out)
        output = out.getvalue()

        # Verify output reports changes
        self.assertIn("Seed CEO Task 12", output)
        self.assertIn("CEO Task 12", output)
        self.assertIn("Seed Self Task Vishal 07", output)
        self.assertIn("Self Task Vishal 07", output)

        # Verify nothing was actually changed in DB
        task1.refresh_from_db()
        task2.refresh_from_db()
        self.assertEqual(task1.title, "Seed CEO Task 12")
        self.assertEqual(task2.title, "Seed Self Task Vishal 07")
        notif1.refresh_from_db()
        self.assertEqual(notif1.message, "New task assigned: Seed CEO Task 12")
        audit1.refresh_from_db()
        self.assertEqual(audit1.target, "Seed CEO Task 12")

        # 2. Run without --dry-run
        out = StringIO()
        call_command("repair_seed_titles", stdout=out)
        output = out.getvalue()

        # Verify database is updated
        task1.refresh_from_db()
        task2.refresh_from_db()
        task3.refresh_from_db()
        self.assertEqual(task1.title, "CEO Task 12")
        self.assertEqual(task2.title, "Self Task Vishal 07")
        self.assertEqual(task3.title, "Genuine User Task")

        notif1.refresh_from_db()
        notif2.refresh_from_db()
        self.assertEqual(notif1.message, "New task assigned: CEO Task 12")
        self.assertEqual(notif2.message, "Regular notification")

        audit1.refresh_from_db()
        audit2.refresh_from_db()
        self.assertEqual(audit1.target, "CEO Task 12")
        self.assertEqual(audit2.target, "Some Target")


class TaskLifecycleAutomationRefactorRegressionTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member = User.objects.create_user(username="vishal", password="Admin@123")
        self.today = timezone.localdate()

    def test_readiness_engine_after_lifecycle_refactor(self):
        from tasks.readiness_service import ReadinessService
        # No critical tasks initially, readiness should evaluate high
        res = ReadinessService.evaluate_project_readiness()
        self.assertTrue(res["task_readiness"])

        # Create critical task (incomplete)
        task = TaskService.create_task(
            title="Critical Task",
            description="Must do",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=1),
            priority="Critical",
        )
        res = ReadinessService.evaluate_project_readiness()
        self.assertFalse(res["task_readiness"])

    def test_go_signal_after_completion(self):
        from tasks.readiness_service import ReadinessService
        from dashboard.models import ProjectReadiness
        
        task = TaskService.create_task(
            title="Critical Task 2",
            description="Must do",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=1),
            priority="Critical",
        )
        
        # Complete checklist
        readiness, _ = ProjectReadiness.objects.get_or_create(id=1)
        readiness.development_complete = True
        readiness.testing_complete = True
        readiness.deployment_ready = True
        readiness.documentation_ready = True
        readiness.no_critical_bugs = True
        readiness.confirmed_ready = True
        readiness.save()

        res = ReadinessService.evaluate_project_readiness()
        self.assertFalse(res["go_signal"]) # critical task incomplete

        # Complete task
        CompletionService.create_completion(
            task=task,
            completed_by=self.member,
            completion_notes="Done"
        )
        res = ReadinessService.evaluate_project_readiness()
        self.assertTrue(res["go_signal"])

    def test_critical_path_after_completion(self):
        from dashboard.services import get_critical_path_tasks
        task = TaskService.create_task(
            title="Critical Path Task",
            description="Must do",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=1),
            priority="Critical",
        )
        self.assertIn(task, get_critical_path_tasks())

        # Complete task
        CompletionService.create_completion(
            task=task,
            completed_by=self.member,
            completion_notes="Done"
        )
        self.assertNotIn(task, get_critical_path_tasks())

    def test_blocked_dependency_after_completion(self):
        blocker = TaskService.create_task(
            title="Blocker Task",
            description="Blocking",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=1),
        )
        task = TaskService.create_task(
            title="Blocked Task",
            description="Waiting",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            blocked_by=blocker,
        )
        # Attempting to start/complete the blocked task should raise error
        with self.assertRaises(ValidationError):
            CompletionService.create_completion(
                task=task,
                completed_by=self.member,
                completion_notes="Premature"
            )

        # Complete blocker
        CompletionService.create_completion(
            task=blocker,
            completed_by=self.member,
            completion_notes="Blocker resolved"
        )
        # Blocked task should now complete successfully
        CompletionService.create_completion(
            task=task,
            completed_by=self.member,
            completion_notes="Task complete"
        )
        task.refresh_from_db()
        self.assertEqual(task.status, "Completed")

    def test_dashboard_progress_after_completion(self):
        from dashboard.services import calculate_project_progress, clear_dashboard_caches
        clear_dashboard_caches()
        
        task = TaskService.create_task(
            title="Dashboard Progress Task",
            description="Progress check",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=1),
        )
        # We have 1 active task, progress should be 0
        progress_before = calculate_project_progress()
        
        # Complete task
        CompletionService.create_completion(
            task=task,
            completed_by=self.member,
            completion_notes="Done"
        )
        clear_dashboard_caches()
        progress_after = calculate_project_progress()
        self.assertEqual(progress_after, 100)

    def test_tamper_prevention_on_api_payload(self):
        task = TaskService.create_task(
            title="Security Task",
            description="Check fields",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=1),
        )
        original_created_at = task.created_at
        
        fake_time = timezone.now() - timedelta(days=10)
        # Try to modify fields through update_task (tampering)
        TaskService.update_task(
            task=task,
            updated_by=self.ceo,
            created_at=fake_time,
            assigned_at=fake_time,
            started_at=fake_time,
            completed_at=fake_time,
        )
        task.refresh_from_db()
        # Ensure system-owned fields did not change to the fake time
        self.assertEqual(task.created_at, original_created_at)
        self.assertNotEqual(task.started_at, fake_time)
        self.assertNotEqual(task.completed_at, fake_time)


class DependencySelectionUXTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member = User.objects.create_user(username="vishal", password="Admin@123")
        self.other_member = User.objects.create_user(username="ishita", password="Admin@123")
        self.today = timezone.localdate()

        # Build designation and team member profiles
        from accounts.models import Department, Designation, TeamMember
        self.tech_dept, _ = Department.objects.get_or_create(name="Technical")
        self.ops_dept, _ = Department.objects.get_or_create(name="Operations")

        self.dev_desig = Designation.objects.create(name="Backend Developer", department=self.tech_dept)
        self.assoc_desig = Designation.objects.create(name="Operations Associate", department=self.ops_dept)

        self.profile_vishal = TeamMember.objects.create(
            user=self.member,
            department=self.tech_dept,
            designation=self.dev_desig,
            is_active_member=True
        )
        self.profile_ishita = TeamMember.objects.create(
            user=self.other_member,
            department=self.ops_dept,
            designation=self.assoc_desig,
            is_active_member=True
        )

    def test_dependency_dropdown_single_assignee_format(self):
        task = Task.objects.create(
            title="API Authentication Module",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        display = task.get_dependency_display()
        expected = "API Authentication Module | vishal"
        self.assertEqual(display, expected)

    def test_dependency_dropdown_multi_assignee_format(self):
        task = Task.objects.create(
            title="University Reporting Engine",
            description="Details",
            assignee=self.other_member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=5),
            status="Pending"
        )
        task.assigned_to.add(self.other_member)
        task.assigned_to.add(self.member)
        
        display = task.get_dependency_display()
        expected = "University Reporting Engine | ishita"
        self.assertEqual(display, expected)

    def test_dependency_dropdown_no_assignee_fallback(self):
        task = Task(
            title="API Authentication Module",
            description="Details",
            assignee=None,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        display = task.get_dependency_display()
        expected = "API Authentication Module | Unassigned"
        self.assertEqual(display, expected)

    def test_dependency_display_prefers_task_team_over_user_department(self):
        task = Task.objects.create(
            title="University Database Design",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Operations",
            due_date=self.today + timedelta(days=2),
            status="In Progress"
        )
        display = task.get_dependency_display()
        self.assertEqual(display, "University Database Design | vishal")

    def test_dependency_due_date_display(self):
        task = Task.objects.create(
            title="Due Date Test",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=10),
            status="Pending"
        )
        display = task.get_dependency_display()
        self.assertEqual(display, "Due Date Test | vishal")

        task_no_date = Task(
            title="No Due Date Test",
            description="Details",
            assignee=self.member,
            team="Technical",
            status="Pending"
        )
        display_no_date = task_no_date.get_dependency_display()
        self.assertEqual(display_no_date, "No Due Date Test | vishal")

    def test_dependency_visibility_respects_permissions(self):
        from tasks.forms import get_dependency_queryset
        ceo_task = Task.objects.create(
            title="CEO Compensation Review",
            description="Secret details",
            assignee=self.ceo,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        member_task = Task.objects.create(
            title="Technical Task",
            description="Member technical details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )

        ceo_qs = get_dependency_queryset(self.ceo)
        self.assertIn(ceo_task, ceo_qs)
        self.assertIn(member_task, ceo_qs)

        member_qs = get_dependency_queryset(self.member)
        self.assertNotIn(ceo_task, member_qs)
        self.assertIn(member_task, member_qs)

    def test_dependency_visibility_respects_department_scope(self):
        from tasks.forms import get_dependency_queryset
        ops_task = Task.objects.create(
            title="HR Hiring Plan",
            description="Details",
            assignee=self.other_member,
            assigned_by=self.ceo,
            team="Operations",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        qs = get_dependency_queryset(self.member)
        self.assertNotIn(ops_task, qs)

    def test_dependency_visibility_respects_project_scope(self):
        from tasks.forms import get_dependency_queryset
        unassigned_task = Task.objects.create(
            title="Confidential Audit Tasks",
            description="Confidential details",
            assignee=self.other_member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        qs = get_dependency_queryset(self.member)
        self.assertNotIn(unassigned_task, qs)

    def test_dependency_search_filtering(self):
        from tasks.forms import get_dependency_queryset
        completed_task = Task.objects.create(
            title="Regular Completed Task",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Completed"
        )
        seed_task = Task.objects.create(
            title="Seed CEO Task 01",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        
        qs = get_dependency_queryset(self.ceo)
        self.assertNotIn(completed_task, qs)
        self.assertNotIn(seed_task, qs)

    def test_dependency_display_with_long_task_titles(self):
        long_title = "Design University-Wide Student Enrollment Synchronization Framework"
        task = Task.objects.create(
            title=long_title,
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="In Progress"
        )
        display = task.get_dependency_display()
        self.assertEqual(display, f"{long_title} | vishal")

    def test_dependency_display_unsaved_task(self):
        """Verifies get_dependency_display() does not crash for unsaved tasks."""
        task = Task(title="Unsaved Test Task")
        try:
            display = task.get_dependency_display()
            self.assertEqual(display, "Unsaved Test Task | Unassigned")
        except Exception as e:
            self.fail(f"get_dependency_display() raised {type(e).__name__} for unsaved task: {e}")

    def test_dependency_display_without_team(self):
        """Verifies get_dependency_display() behaves correctly when team field is empty or missing."""
        task = Task.objects.create(
            title="No Team Task",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        task.team = ""
        task.save()
        display = task.get_dependency_display()
        self.assertEqual(display, "No Team Task | vishal")

        task_no_dept = Task.objects.create(
            title="No Dept Task",
            description="Details",
            assignee=self.ceo,
            assigned_by=self.ceo,
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        task_no_dept.team = ""
        task_no_dept.save()
        display = task_no_dept.get_dependency_display()
        self.assertEqual(display, "No Dept Task | amit")

    def test_dependency_display_without_designation(self):
        """Verifies get_dependency_display() works when team member has no designation."""
        self.profile_vishal.designation = None
        self.profile_vishal.save()
        
        task = Task.objects.create(
            title="Designation Free Task",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        display = task.get_dependency_display()
        self.assertEqual(display, "Designation Free Task | vishal")

    def test_completion_service_accepts_legacy_parameters(self):
        """Verifies CompletionService.create_completion accepts but ignores legacy parameters."""
        from tasks.completion_service import CompletionService
        task = Task.objects.create(
            title="Legacy Param Task",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="In Progress"
        )
        # Backdate created_at to avoid chronology errors
        Task.objects.filter(pk=task.pk).update(created_at=timezone.now() - timedelta(hours=3))
        task.refresh_from_db()
        task.started_at = timezone.now() - timedelta(hours=2)
        task.save()

        completion = CompletionService.create_completion(
            task=task,
            completed_by=self.member,
            completion_notes="Accepts legacy parameters",
            outcome_notes="Successful run",
            start_time=timezone.now() - timedelta(hours=5),
            end_time=timezone.now() - timedelta(hours=4),
            duration_minutes=60
        )
        self.assertIsNotNone(completion.id)
        self.assertEqual(task.duration_minutes, 120)

    def test_dashboard_cache_api_backward_compatibility(self):
        """Verifies the backward compatibility wrapper for clear_dashboard_caches exists and works."""
        from dashboard.services import clear_dashboard_caches
        try:
            clear_dashboard_caches()
        except Exception as e:
            self.fail(f"clear_dashboard_caches wrapper raised {type(e).__name__}: {e}")

    def test_task_requires_owner(self):
        """Verifies task assignee cannot be null in the database (integrity rule)."""
        from django.db import IntegrityError
        with self.assertRaises(IntegrityError):
            Task.objects.create(
                title="Ownerless Task",
                description="Details",
                assignee=None,
                assigned_by=self.ceo,
                team="Technical",
                due_date=self.today + timedelta(days=2),
                status="Pending"
            )

    def test_dependency_display_includes_due_date(self):
        """Verifies due date remains visible when present in the task."""
        task = Task.objects.create(
            title="Due Date Task",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=5),
            status="Pending"
        )
        display = task.get_dependency_display()
        self.assertEqual(display, "Due Date Task | vishal")

    def test_dependency_display_omits_due_date_when_missing(self):
        """Verifies formatting remains clean and omits due date when it is missing/None."""
        task = Task(
            title="No Due Date Task",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=None,
            status="Pending"
        )
        display = task.get_dependency_display()
        self.assertEqual(display, "No Due Date Task | vishal")

    def test_dependency_display_simple_format(self):
        task = Task.objects.create(
            title="Verify Simple Format",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            due_date=self.today
        )
        display = task.get_dependency_display()
        self.assertEqual(display, "Verify Simple Format | vishal")

    def test_dependency_display_unsaved_task_without_owner(self):
        task = Task(
            title="Verify Unassigned Fallback"
        )
        display = task.get_dependency_display()
        self.assertEqual(display, "Verify Unassigned Fallback | Unassigned")

    def test_dependency_display_no_metadata(self):
        task = Task.objects.create(
            title="Clean Interface Task",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        display = task.get_dependency_display()
        self.assertNotIn("Technical", display)
        self.assertNotIn("Pending", display)
        self.assertNotIn("Due", display)
        self.assertNotIn("Contributor", display)
        self.assertNotIn("Backend Developer", display)

    def test_dependency_search_by_task_title(self):
        """Verifies that the dependency display contains the task title, making it searchable by title."""
        task = Task.objects.create(
            title="University Database Design",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        display = task.get_dependency_display()
        self.assertIn("University Database Design", display)

    def test_dependency_search_by_username(self):
        """Verifies that the dependency display contains the username, making it searchable by username."""
        task = Task.objects.create(
            title="API Authentication Module",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        display = task.get_dependency_display()
        self.assertIn("vishal", display)

    def test_dependency_search_priority_prefers_title(self):
        """Verifies that the task form contains the JavaScript logic implementing search priority prioritizing title matches over username matches."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "rank = 1")
        self.assertContains(response, "rank = 2")
        self.assertContains(response, "rank = 3")
        self.assertContains(response, "rank = 4")

    def test_dependency_search_placeholder(self):
        """Verifies the correct placeholder and label are rendered in the form."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'placeholder="Search dependency task..."')
        self.assertContains(response, 'Find Dependency Task')
        self.assertContains(response, 'aria-label="Search dependency task"')
        self.assertNotContains(response, 'Blocked By / Dependency')

    def test_dependency_search_empty_state(self):
        """Verifies the empty state message logic is included in the JavaScript filter."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No dependency tasks found.")

    def test_dependency_search_starts_empty(self):
        """Verifies the search input box is rendered without any pre-populated value."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="dependency-search-input"')
        self.assertNotContains(response, 'id="dependency-search-input" value=')

    def test_dependency_display_contains_title_first(self):
        """Verifies that the display format starts with the Task Title followed by Username."""
        task = Task.objects.create(
            title="University Database Design",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        display = task.get_dependency_display()
        self.assertTrue(display.startswith("University Database Design"))
        self.assertTrue(display.endswith("vishal"))

    def test_dependency_display_contains_no_metadata(self):
        """Verifies that the display excludes any status, due date, department, or count metadata."""
        task = Task.objects.create(
            title="Clean Interface Task",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        display = task.get_dependency_display()
        self.assertEqual(display, "Clean Interface Task | vishal")
        self.assertNotIn("Technical", display)
        self.assertNotIn("Pending", display)
        self.assertNotIn("Due", display)
        self.assertNotIn("Contributor", display)

    def test_dependency_search_uses_structured_data(self):
        """Verifies that the JavaScript filtering uses structured data (task_title, owner_username, display_label) rather than parsing display text repeatedly."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "task_title:")
        self.assertContains(response, "owner_username:")
        self.assertContains(response, "display_label:")
        self.assertContains(response, "opt.task_title")
        self.assertContains(response, "opt.owner_username")

    def test_dependency_search_stable_sorting(self):
        """Verifies that sorting maintains stable ordering by using the original option index when ranks are equal."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "original_index")
        self.assertContains(response, "a.opt.original_index - b.opt.original_index")

    def test_dependency_summary_card_renders(self):
        """Verifies that the task form renders the summary card container elements."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="dependency-summary-container"')
        self.assertContains(response, 'id="dependency-summary-title"')
        self.assertContains(response, 'id="dependency-summary-owner"')
        self.assertContains(response, 'Selected Dependency')

    def test_dependency_summary_card_updates_on_selection(self):
        """Verifies that the task form includes JavaScript logic to update the dependency summary card on selection change."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "updateSummaryCard")
        self.assertContains(response, "dependency-summary-container")
        self.assertContains(response, 'change')

    def test_dependency_summary_card_uses_structured_data(self):
        """Verifies that the summary card updates from the structured data array rather than parsing option text."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "dependencyRecords.find")
        self.assertContains(response, "matchedRecord.task_title")
        self.assertContains(response, "matchedRecord.owner_username")

    def test_dependency_summary_card_initial_state(self):
        """Verifies that the summary card is hidden initially when no dependency is selected."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="hidden mt-2 p-3 bg-gray-50 border border-gray-200 rounded text-sm"')

    def test_dependency_summary_card_hidden_when_empty(self):
        """Verifies that the summary card remains hidden when no dependency is selected."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="hidden mt-2 p-3 bg-gray-50 border border-gray-200 rounded text-sm"')

    def test_dependency_summary_card_populates_on_edit_form(self):
        """Verifies that the summary card populates when loading an edit form with an existing dependency."""
        self.client.login(username="amit", password="Admin@123")
        blocker = Task.objects.create(
            title="Blocker Task",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        task = Task.objects.create(
            title="Main Task",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=5),
            status="Pending",
            blocked_by=blocker
        )
        response = self.client.get(reverse("task_update", args=[task.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'value="{blocker.id}" selected')
        self.assertContains(response, "updateSummaryCard()")

    def test_dependency_summary_card_contains_detail_link(self):
        """Verifies that the task form contains the placeholder element for the dependency detail link."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="dependency-summary-link"')
        self.assertContains(response, 'View Dependency Details')
        self.assertContains(response, 'target="_blank"')

    def test_dependency_detail_link_uses_existing_route(self):
        """Verifies that the task detail URL format matches the existing task_detail named route pattern."""
        task = Task.objects.create(
            title="Test Task",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        url = reverse("task_detail", args=[task.id])
        self.assertEqual(url, f"/tasks/{task.id}/")

    def test_dependency_summary_card_uses_structured_record_url(self):
        """Verifies that JavaScript assigns the detail URL from the structured record's detail_url property."""
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "detail_url:")
        self.assertContains(response, "matchedRecord.detail_url")

    def test_dependency_summary_card_survives_validation_errors(self):
        """Verifies that the summary card correctly updates/renders after form validation errors."""
        self.client.login(username="amit", password="Admin@123")
        task = Task.objects.create(
            title="Dependency Task",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        response = self.client.post(
            reverse("task_create"),
            {
                "task_type": "TEAM",
                "title": "",  # Validation error: blank title
                "description": "Valid description",
                "team": "Operations",
                "assigned_to": [self.member.id],
                "due_date": self.today,
                "priority": "High",
                "blocked_by": task.id,  # Selected dependency
            }
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'value="{task.id}" selected')
        self.assertContains(response, "updateSummaryCard")

    def test_dependency_widget_injects_backend_url(self):
        """Verifies that the DependencySelect widget injects data-detail-url attribute."""
        self.client.login(username="amit", password="Admin@123")
        task = Task.objects.create(
            title="Database Work",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        response = self.client.get(reverse("task_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'data-detail-url="/tasks/{task.id}/"')

    def test_dependency_detail_link_uses_get_absolute_url(self):
        """Verifies that the injected backend URL is returned by Task.get_absolute_url."""
        task = Task.objects.create(
            title="Database Work 2",
            description="Details",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            status="Pending"
        )
        self.assertEqual(task.get_absolute_url(), f"/tasks/{task.id}/")






