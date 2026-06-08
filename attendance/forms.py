from django import forms

from attendance.models import Attendance
from attendance.models import LateArrivalRequest
from attendance.models import LeaveRequest


BASE_INPUT_CLASS = "w-full border border-gray-300 rounded p-3 text-base min-h-11"


class AttendanceForm(forms.ModelForm):
    class Meta:
        model = Attendance
        fields = ["check_in_time", "status"]
        widgets = {
            "check_in_time": forms.TimeInput(
                attrs={
                    "type": "time",
                    "class": BASE_INPUT_CLASS,
                }
            ),
            "status": forms.Select(attrs={"class": BASE_INPUT_CLASS}),
        }


class LeaveRequestForm(forms.ModelForm):
    class Meta:
        model = LeaveRequest
        fields = ["leave_type", "reason", "from_date", "to_date"]
        widgets = {
            "leave_type": forms.TextInput(attrs={"class": BASE_INPUT_CLASS}),
            "reason": forms.Textarea(
                attrs={
                    "class": BASE_INPUT_CLASS,
                    "rows": 4,
                }
            ),
            "from_date": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": BASE_INPUT_CLASS,
                }
            ),
            "to_date": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": BASE_INPUT_CLASS,
                }
            ),
        }


class LateArrivalRequestForm(forms.ModelForm):
    class Meta:
        model = LateArrivalRequest
        fields = ["reason", "date", "expected_time"]
        widgets = {
            "reason": forms.Textarea(
                attrs={
                    "class": BASE_INPUT_CLASS,
                    "rows": 4,
                }
            ),
            "date": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": BASE_INPUT_CLASS,
                }
            ),
            "expected_time": forms.TimeInput(
                attrs={
                    "type": "time",
                    "class": BASE_INPUT_CLASS,
                }
            ),
        }
