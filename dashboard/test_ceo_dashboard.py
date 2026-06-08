from datetime import timedelta
from io import StringIO
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from tasks.models import Task
from tasks.services import TaskService
from tasks.completion_service import CompletionService
from dashboard.services import get_critical_path_tasks, calculate_project_progress, calculate_team_progress

class CEODashboardRegressionTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member = User.objects.create_user(username="vishal", password="Admin@123")
        self.today = timezone.localdate()

    def test_future_task_not_marked_overdue(self):
        """
        Task due in future must never appear in CEO overdue widget.
        """
        future_task = TaskService.create_task(
            title="Future Task",
            description="Due in future",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=5),
            task_type=Task.TEAM
        )
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("ceo_dashboard"))
        self.assertNotIn(future_task, response.context["overdue_tasks"])

    def test_completed_task_not_critical_path(self):
        """
        Completed task cannot be considered a launch blocker.
        """
        blocker = TaskService.create_task(
            title="Blocker Task",
            description="Blocks other task",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today - timedelta(days=2),
            task_type=Task.TEAM
        )
        blocked = TaskService.create_task(
            title="Blocked Task",
            description="Is blocked",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            blocked_by=blocker,
            task_type=Task.TEAM
        )
        
        # Complete the blocker task
        CompletionService.create_completion(
            task=blocker,
            completed_by=self.member,
            start_time=timezone.now() - timedelta(hours=1),
            end_time=timezone.now(),
            completion_notes="Done"
        )
        
        critical_tasks = get_critical_path_tasks()
        self.assertNotIn(blocker, critical_tasks)

    def test_personal_task_excluded_from_project_metrics(self):
        """
        Personal task should not affect project progress calculations.
        """
        personal_task = Task.objects.create(
            title="Personal Task",
            description="Private task",
            assignee=self.member,
            assigned_by=self.member,
            created_by=self.member,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            task_type=Task.PERSONAL
        )
        self.assertEqual(calculate_project_progress(), 0)
        self.assertEqual(calculate_team_progress("Technical"), 0)

        # Create a TEAM task and verify it is counted
        team_task = TaskService.create_task(
            title="Team Task",
            description="Project task",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today + timedelta(days=2),
            task_type=Task.TEAM
        )
        self.assertEqual(calculate_project_progress(), 0)
        
        # Complete it
        CompletionService.create_completion(
            task=team_task,
            completed_by=self.member,
            start_time=timezone.now() - timedelta(hours=1),
            end_time=timezone.now(),
            completion_notes="Done team task"
        )
        self.assertEqual(calculate_project_progress(), 100)
        self.assertEqual(calculate_team_progress("Technical"), 100)

    def test_overdue_timezone_boundary(self):
        """
        Verifies overdue boundary calculations shift correctly based on timezone.localdate().
        """
        task = TaskService.create_task(
            title="Boundary Task",
            description="Testing timezone boundary",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Technical",
            due_date=self.today,
            task_type=Task.TEAM
        )
        
        self.assertFalse(task.is_overdue)
        self.assertNotIn(task, Task.objects.overdue())

        task.due_date = self.today - timedelta(days=1)
        task.save()
        self.assertTrue(task.is_overdue)
        self.assertIn(task, Task.objects.overdue())

    def test_seed_repair_command(self):
        """
        Verifies that the repair_seed_dates command successfully corrects incorrect due dates.
        """
        task = Task.objects.create(
            title="CEO Task 24",
            description="Incorrectly seeded active task",
            assignee=self.member,
            assigned_by=self.ceo,
            created_by=self.ceo,
            team="Technical",
            due_date=self.today - timedelta(days=100),
            task_type=Task.TEAM
        )
        
        task_overdue = Task.objects.create(
            title="CEO Task 05",
            description="Correctly seeded overdue task",
            assignee=self.member,
            assigned_by=self.ceo,
            created_by=self.ceo,
            team="Technical",
            due_date=self.today - timedelta(days=100),
            task_type=Task.TEAM
        )

        out = StringIO()
        call_command("repair_seed_dates", stdout=out)
        
        task.refresh_from_db()
        task_overdue.refresh_from_db()
        
        self.assertEqual(task.due_date, self.today + timedelta(days=18))
        self.assertEqual(task_overdue.due_date, self.today - timedelta(days=5))
