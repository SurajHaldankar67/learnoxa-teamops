from django import forms

from dashboard.models import ProjectReadiness
from dashboard.models import StandupEntry


BASE_INPUT_CLASS = (
    "w-full border border-gray-300 rounded p-3 "
    "text-base min-h-11"
)


class ProjectReadinessForm(forms.ModelForm):

    class Meta:

        model = ProjectReadiness

        fields = [
            "development_complete",
            "testing_complete",
            "deployment_ready",
            "documentation_ready",
            "no_critical_bugs",
        ]


class StandupEntryForm(forms.ModelForm):

    class Meta:

        model = StandupEntry

        fields = [
            "yesterday_text",
            "today_text",
            "blockers_text",
        ]

        widgets = {
            "yesterday_text": forms.Textarea(
                attrs={
                    "class": BASE_INPUT_CLASS,
                    "rows": 4,
                    "placeholder": "What did you complete yesterday?",
                }
            ),
            "today_text": forms.Textarea(
                attrs={
                    "class": BASE_INPUT_CLASS,
                    "rows": 4,
                    "placeholder": "What will you work on today?",
                }
            ),
            "blockers_text": forms.Textarea(
                attrs={
                    "class": BASE_INPUT_CLASS,
                    "rows": 4,
                    "placeholder": "Any blockers? Write none if there are no blockers.",
                }
            ),
        }