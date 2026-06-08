from datetime import time

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from attendance.models import Attendance
from attendance.models import LateArrivalRequest
from attendance.models import LeaveRequest


class AttendanceWorkflowTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_user(username="amit", password="Admin@123")
        self.member = User.objects.create_user(username="vishal", password="Admin@123")
        self.today = timezone.localdate()

    def test_attendance_marking(self):
        self.client.login(username="vishal", password="Admin@123")

        response = self.client.post(
            reverse("attendance_home"),
            {
                "check_in_time": "09:30",
                "status": Attendance.PRESENT,
            },
        )

        self.assertRedirects(response, reverse("attendance_home"))
        self.assertTrue(
            Attendance.objects.filter(
                user=self.member,
                date=self.today,
                status=Attendance.PRESENT,
            ).exists()
        )

    def test_leave_request_creation(self):
        self.client.login(username="vishal", password="Admin@123")

        response = self.client.post(
            reverse("leave_create"),
            {
                "leave_type": "Sick Leave",
                "reason": "Fever",
                "from_date": self.today,
                "to_date": self.today,
            },
        )

        self.assertRedirects(response, reverse("attendance_home"))
        self.assertTrue(
            LeaveRequest.objects.filter(
                user=self.member,
                status=LeaveRequest.PENDING,
            ).exists()
        )

    def test_leave_approval(self):
        leave = LeaveRequest.objects.create(
            user=self.member,
            leave_type="Casual",
            reason="Personal work",
            from_date=self.today,
            to_date=self.today,
        )
        self.client.login(username="amit", password="Admin@123")

        response = self.client.post(
            reverse("leave_decision", args=[leave.id, LeaveRequest.APPROVED])
        )

        self.assertRedirects(response, reverse("attendance_home"))
        leave.refresh_from_db()
        self.assertEqual(leave.status, LeaveRequest.APPROVED)
        self.assertEqual(leave.approved_by, self.ceo)

    def test_late_request_creation(self):
        self.client.login(username="vishal", password="Admin@123")

        response = self.client.post(
            reverse("late_create"),
            {
                "reason": "Traffic",
                "date": self.today,
                "expected_time": "11:00",
            },
        )

        self.assertRedirects(response, reverse("attendance_home"))
        self.assertTrue(
            LateArrivalRequest.objects.filter(
                user=self.member,
                status=LateArrivalRequest.PENDING,
                expected_time=time(11, 0),
            ).exists()
        )

    def test_late_request_approval(self):
        late_request = LateArrivalRequest.objects.create(
            user=self.member,
            reason="Traffic",
            date=self.today,
            expected_time=time(11, 0),
        )
        self.client.login(username="amit", password="Admin@123")

        response = self.client.post(
            reverse("late_decision", args=[late_request.id, LateArrivalRequest.APPROVED])
        )

        self.assertRedirects(response, reverse("attendance_home"))
        late_request.refresh_from_db()
        self.assertEqual(late_request.status, LateArrivalRequest.APPROVED)
        self.assertEqual(late_request.approved_by, self.ceo)
