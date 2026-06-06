from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import TeamMember


class AccountsTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(
            username="amit",
            password="Admin@123",
            first_name="Amit",
        )
        self.member = User.objects.create_user(
            username="vishal",
            password="Admin@123",
            first_name="Vishal",
        )

    def test_login_and_logout(self):
        response = self.client.post(
            reverse("login"),
            {"username": "amit", "password": "Admin@123"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/dashboard/")

        response = self.client.post(reverse("logout"))
        self.assertEqual(response.status_code, 302)

    def test_role_access_routes_member_blocked_from_ceo_dashboard(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.get(reverse("ceo_dashboard"))
        self.assertRedirects(response, reverse("member_dashboard"))

    def test_role_access_routes_ceo_allowed(self):
        self.client.login(username="amit", password="Admin@123")
        response = self.client.get(reverse("ceo_dashboard"))
        self.assertEqual(response.status_code, 200)

    def test_seed_team_creates_expected_users_and_profiles(self):
        User.objects.all().delete()
        call_command("seed_team")

        self.assertEqual(User.objects.count(), 5)
        self.assertTrue(User.objects.filter(username="amit").exists())
        self.assertEqual(TeamMember.objects.count(), 5)
