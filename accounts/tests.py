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

    def test_ceo_username_cannot_be_changed(self):
        self.client.login(username="amit", password="Admin@123")
        response = self.client.post(
            reverse("account_settings"),
            {
                "save_username": "",
                "username": "newceo",
            }
        )
        self.assertEqual(response.status_code, 200)
        self.ceo.refresh_from_db()
        self.assertEqual(self.ceo.username, "amit")
        self.assertContains(response, "CEO username is reserved and cannot be changed.")

    def test_member_username_change_succeeds(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.post(
            reverse("account_settings"),
            {
                "save_username": "",
                "username": "vishalnew",
            }
        )
        self.assertRedirects(response, reverse("account_settings"))
        self.member.refresh_from_db()
        self.assertEqual(self.member.username, "vishalnew")
        
        # Verify Audit Log
        from core.models import AuditLog
        self.assertTrue(
            AuditLog.objects.filter(
                action="User changed username: vishal -> vishalnew",
                user=self.member,
                target="vishalnew"
            ).exists()
        )

    def test_member_duplicate_username_fails(self):
        # We need a third user to attempt duplicate
        User.objects.create_user(username="ritik", password="Admin@123")
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.post(
            reverse("account_settings"),
            {
                "save_username": "",
                "username": "ritik",
            }
        )
        self.assertEqual(response.status_code, 200)
        self.member.refresh_from_db()
        self.assertEqual(self.member.username, "vishal")
        self.assertContains(response, "A user with that username already exists.")

    def test_member_empty_username_fails(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.post(
            reverse("account_settings"),
            {
                "save_username": "",
                "username": "",
            }
        )
        self.assertEqual(response.status_code, 200)
        self.member.refresh_from_db()
        self.assertEqual(self.member.username, "vishal")

    def test_password_change_succeeds(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.post(
            reverse("account_settings"),
            {
                "change_password": "",
                "old_password": "Admin@123",
                "new_password1": "NewPass@123",
                "new_password2": "NewPass@123",
            }
        )
        self.assertRedirects(response, reverse("account_settings"))
        self.member.refresh_from_db()
        self.assertTrue(self.member.check_password("NewPass@123"))
        
        # Verify Audit Log
        from core.models import AuditLog
        self.assertTrue(
            AuditLog.objects.filter(
                action="User changed password.",
                user=self.member,
                target="vishal"
            ).exists()
        )

    def test_password_change_fails_wrong_current(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.post(
            reverse("account_settings"),
            {
                "change_password": "",
                "old_password": "WrongPassword",
                "new_password1": "NewPass@123",
                "new_password2": "NewPass@123",
            }
        )
        self.assertEqual(response.status_code, 200)
        self.member.refresh_from_db()
        self.assertTrue(self.member.check_password("Admin@123"))
        self.assertContains(response, "Your old password was entered incorrectly.")

    def test_password_change_fails_mismatch(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.post(
            reverse("account_settings"),
            {
                "change_password": "",
                "old_password": "Admin@123",
                "new_password1": "NewPass@123",
                "new_password2": "DifferentNewPass",
            }
        )
        self.assertEqual(response.status_code, 200)
        self.member.refresh_from_db()
        self.assertTrue(self.member.check_password("Admin@123"))
        self.assertContains(response, "password fields")

    def test_password_change_enforces_validators(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.post(
            reverse("account_settings"),
            {
                "change_password": "",
                "old_password": "Admin@123",
                "new_password1": "short",
                "new_password2": "short",
            }
        )
        self.assertEqual(response.status_code, 200)
        self.member.refresh_from_db()
        self.assertTrue(self.member.check_password("Admin@123"))
        self.assertContains(response, "too short")

    def test_session_remains_authenticated(self):
        self.client.login(username="vishal", password="Admin@123")
        response = self.client.post(
            reverse("account_settings"),
            {
                "change_password": "",
                "old_password": "Admin@123",
                "new_password1": "NewPass@123",
                "new_password2": "NewPass@123",
            }
        )
        self.assertRedirects(response, reverse("account_settings"))
        
        # Verify we are still logged in by requesting a member page
        response = self.client.get(reverse("member_dashboard"))
        self.assertEqual(response.status_code, 200)
