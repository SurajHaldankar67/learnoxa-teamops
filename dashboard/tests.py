from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import AuditLog, SimpleNotification
from dashboard.models import StandupEntry
from dashboard.services import check_go_status, get_or_create_readiness
from tasks.models import Task


class DashboardReadinessTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member = User.objects.create_user(username="vishal", password="Admin@123")
        self.today = timezone.localdate()

    def create_task(self, status="Completed", priority="High", blocked_by=None):
        return Task.objects.create(
            title=f"Task {Task.objects.count()}",
            description="MVP task",
            assignee=self.member,
            assigned_by=self.ceo,
            team="Operations",
            due_date=self.today + timedelta(days=1),
            status=status,
            priority=priority,
            weight_percentage=10,
            blocked_by=blocked_by,
        )

    def complete_checklist(self):
        readiness = get_or_create_readiness()
        readiness.development_complete = True
        readiness.testing_complete = True
        readiness.deployment_ready = True
        readiness.documentation_ready = True
        readiness.no_critical_bugs = True
        readiness.save()
        return readiness

    def test_go_no_go_requires_all_conditions_and_ceo_confirmation(self):
        self.create_task(status="Completed", priority="Critical")
        readiness = self.complete_checklist()

        status = check_go_status()
        self.assertFalse(status["is_go"])
        self.assertFalse(status["ceo_confirmed"])

        readiness.confirm(self.ceo)
        status = check_go_status()
        self.assertTrue(status["is_go"])

    def test_pending_task_keeps_no_go(self):
        self.create_task(status="Pending", priority="Critical")
        readiness = self.complete_checklist()
        readiness.confirm(self.ceo)

        status = check_go_status()
        self.assertFalse(status["is_go"])
        self.assertFalse(status["all_tasks_completed"])
        self.assertFalse(status["no_critical_pending"])

    def test_unresolved_dependency_keeps_no_go(self):
        blocker = self.create_task(status="Pending")
        self.create_task(status="Completed", blocked_by=blocker)
        readiness = self.complete_checklist()
        readiness.confirm(self.ceo)

        status = check_go_status()
        self.assertFalse(status["is_go"])
        self.assertFalse(status["dependencies_resolved"])

    def test_ceo_can_confirm_and_revoke_readiness_with_notifications(self):
        readiness = self.complete_checklist()
        self.client.login(username="amit", password="Admin@123")

        response = self.client.post(reverse("confirm_readiness"))
        self.assertRedirects(response, reverse("ceo_dashboard"))
        readiness.refresh_from_db()
        self.assertTrue(readiness.confirmed_ready)
        self.assertTrue(SimpleNotification.objects.filter(message__contains="confirmed").exists())

        response = self.client.post(reverse("revoke_readiness"))
        self.assertRedirects(response, reverse("ceo_dashboard"))
        readiness.refresh_from_db()
        self.assertFalse(readiness.confirmed_ready)
        self.assertTrue(AuditLog.objects.filter(action="Project Readiness Revoked").exists())

    def test_member_dashboard_saves_one_standup_per_day(self):
        self.client.login(username="vishal", password="Admin@123")

        payload = {
            "yesterday_text": "Completed checklist review.",
            "today_text": "Work on testing.",
            "blockers_text": "None.",
        }
        response = self.client.post(reverse("member_dashboard"), payload)
        self.assertRedirects(response, reverse("member_dashboard"))

        response = self.client.post(
            reverse("member_dashboard"),
            {
                "yesterday_text": "Updated text.",
                "today_text": "Continue testing.",
                "blockers_text": "No blockers.",
            },
        )
        self.assertRedirects(response, reverse("member_dashboard"))
        self.assertEqual(
            StandupEntry.objects.filter(user=self.member, date=self.today).count(),
            1,
        )
        self.assertEqual(
            StandupEntry.objects.get(user=self.member, date=self.today).yesterday_text,
            "Updated text.",
        )

    def test_member_blocked_from_standups_review(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.get(reverse("standups"))
        self.assertRedirects(response, reverse("member_dashboard"))
