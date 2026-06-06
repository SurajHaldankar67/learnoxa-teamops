from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from .models import Task, TaskCompletion
from .models import Task


BASE_INPUT_CLASS = "w-full border border-gray-300 rounded p-3 text-base min-h-11"


class TaskForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):

        self.current_user = kwargs.pop("current_user", None)

        super().__init__(*args, **kwargs)

        self.fields["assigned_to"].queryset = (
            User.objects.filter(is_active=True)
            .exclude(username__iexact="amit")
            .order_by("first_name", "username")
        )

        # Non-CEO users can only assign tasks to themselves
        if (
            self.current_user
            and self.current_user.username.lower() != "amit"
        ):
            self.fields["assigned_to"].queryset = User.objects.filter(
                id=self.current_user.id
            )

        self.fields["blocked_by"].queryset = (
            Task.objects.exclude(
                pk=self.instance.pk
            ).order_by("title")
        )

        blocked_field = self.fields.get("blocked_by")
        if blocked_field:
            blocked_field.required = False

        remarks_field = self.fields.get("remarks")
        if remarks_field:
            remarks_field.required = False

    class Meta:
        model = Task
        fields = [
            "title",
            "description",
            "team",
            "assigned_to",
            "due_date",
            "priority",
            "weight_percentage",
            "blocked_by",
            "remarks",
        ]

        widgets = {
            "title": forms.TextInput(
                attrs={"class": BASE_INPUT_CLASS}
            ),
            "description": forms.Textarea(
                attrs={
                    "class": BASE_INPUT_CLASS,
                    "rows": 4,
                }
            ),
            "team": forms.Select(
                attrs={"class": BASE_INPUT_CLASS}
            ),
            "assigned_to": forms.SelectMultiple(
                attrs={"class": BASE_INPUT_CLASS}
            ),
            "due_date": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": BASE_INPUT_CLASS,
                }
            ),
            "priority": forms.Select(
                attrs={"class": BASE_INPUT_CLASS}
            ),
            "weight_percentage": forms.NumberInput(
                attrs={
                    "min": 1,
                    "max": 100,
                    "class": BASE_INPUT_CLASS,
                }
            ),
            "blocked_by": forms.Select(
                attrs={"class": BASE_INPUT_CLASS}
            ),
            "remarks": forms.Textarea(
                attrs={
                    "class": BASE_INPUT_CLASS,
                    "rows": 3,
                }
            ),
        }

    def clean_blocked_by(self):

        blocked_by = self.cleaned_data.get("blocked_by")

        if not blocked_by or not self.instance.pk:
            return blocked_by

        current = blocked_by
        seen = set()

        while current:

            if current.pk == self.instance.pk:
                raise ValidationError(
                    "Dependency chain cannot contain a cycle."
                )

            if current.pk in seen:
                raise ValidationError(
                    "Dependency chain cannot contain a cycle."
                )

            seen.add(current.pk)

            current = current.blocked_by

        return blocked_by


class TaskCreateForm(TaskForm):

    class Meta(TaskForm.Meta):

        fields = [
            "task_type",
            "title",
            "description",
            "team",
            "assigned_to",
            "due_date",
            "priority",
            "weight_percentage",
            "blocked_by",
        ]


class TaskStatusUpdateForm(forms.ModelForm):

    class Meta:

        model = Task

        fields = [
            "status",
            "remarks",
        ]

        widgets = {
            "status": forms.Select(
                attrs={"class": BASE_INPUT_CLASS}
            ),
            "remarks": forms.Textarea(
                attrs={
                    "rows": 3,
                    "class": BASE_INPUT_CLASS,
                }
            ),
        }


class TaskFilterForm(forms.Form):

    status = forms.ChoiceField(
        required=False,
        choices=[("", "All Statuses")] + Task.STATUS_CHOICES,
        widget=forms.Select(
            attrs={"class": BASE_INPUT_CLASS}
        ),
    )

    priority = forms.ChoiceField(
        required=False,
        choices=[("", "All Priorities")] + Task.PRIORITY_CHOICES,
        widget=forms.Select(
            attrs={"class": BASE_INPUT_CLASS}
        ),
    )

    team = forms.ChoiceField(
        required=False,
        choices=[("", "All Teams")] + Task.TEAM_CHOICES,
        widget=forms.Select(
            attrs={"class": BASE_INPUT_CLASS}
        ),
    )

    assignee = forms.ModelChoiceField(
        required=False,
        queryset=User.objects.none(),
        empty_label="All Assignees",
        widget=forms.Select(
            attrs={"class": BASE_INPUT_CLASS}
        ),
    )

    overdue = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(
            attrs={"class": "h-5 w-5"}
        ),
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["assignee"].queryset = (
            User.objects.filter(
                multi_assigned_tasks__isnull=False
            )
            .distinct()
            .order_by(
                "first_name",
                "username",
            )
        )

# =====================================================================
# PHASE B: TASK COMPLETION MODEL FORM CONFIGURATION
# =====================================================================

class TaskCompletionForm(forms.ModelForm):
    """
    Maps time tracking properties directly into the UI layer with unified styles.
    """
    class Meta:
        model = TaskCompletion
        fields = [
            "start_time",
            "end_time",
            "completion_notes",
        ]
        widgets = {
            "start_time": forms.DateTimeInput(
                attrs={
                    "type": "datetime-local",
                    "class": "w-full border border-gray-300 rounded p-3 text-base min-h-11",
                }
            ),
            "end_time": forms.DateTimeInput(
                attrs={
                    "type": "datetime-local",
                    "class": "w-full border border-gray-300 rounded p-3 text-base min-h-11",
                }
            ),
            "completion_notes": forms.Textarea(
                attrs={
                    "class": "w-full border border-gray-300 rounded p-3 text-base min-h-11",
                    "rows": 4,
                    "placeholder": "Document operational parameters, execution challenges, or milestone confirmations...",
                }
            ),
        }