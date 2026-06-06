from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import AuditLog, SimpleNotification
from core.services import notify_user


class NotificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="vishal",
            password="Admin@123",
        )

    def test_notification_creation_and_read_status(self):
        notification = notify_user(self.user, "Task assigned.")

        self.assertFalse(notification.is_read)
        self.assertEqual(SimpleNotification.objects.filter(user=self.user).count(), 1)

    def test_user_can_mark_notification_read(self):
        notification = notify_user(self.user, "Task completed.")
        self.client.login(username="vishal", password="Admin@123")

        response = self.client.post(
            reverse("notification_mark_read", args=[notification.id])
        )

        self.assertRedirects(response, reverse("notification_list"))
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)
        self.assertTrue(AuditLog.objects.filter(action="Notification Read").exists())

    def test_user_can_mark_all_notifications_read(self):
        notify_user(self.user, "Task blocked.")
        notify_user(self.user, "Readiness revoked.")
        self.client.login(username="vishal", password="Admin@123")

        response = self.client.post(reverse("notification_mark_all_read"))

        self.assertRedirects(response, reverse("notification_list"))
        self.assertEqual(
            SimpleNotification.objects.filter(user=self.user, is_read=False).count(),
            0,
        )
