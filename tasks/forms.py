from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from .models import Task, TaskCompletion, TaskFollowUp
from .models import Task


from django.forms.boundfield import BoundField

BASE_INPUT_CLASS = "w-full border border-gray-300 rounded p-3 text-base min-h-11"


class DependencySelect(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        if value:
            try:
                task_id = int(getattr(value, "value", value))
                from tasks.models import Task
                task = Task.objects.filter(pk=task_id).first()
                if task:
                    option["attrs"]["data-detail-url"] = task.get_absolute_url()
            except Exception:
                pass
        return option


class CustomBoundField(BoundField):
    def build_widget_attrs(self, attrs, widget=None):
        attrs = super().build_widget_attrs(attrs, widget)
        if self.form.is_bound and self.errors:
            attrs["aria-invalid"] = "true"
            attrs["aria-describedby"] = f"error_{self.id_for_label}"
        return attrs

    def as_widget(self, widget=None, attrs=None, only_initial=False):
        attrs = attrs or {}
        if self.form.is_bound and self.name in self.form.errors:
            widget_class = self.field.widget.attrs.get("class", "")
            extra_class = attrs.get("class", "")
            combined_class = f"{widget_class} {extra_class}".strip()
            
            class_list = combined_class.split()
            if "is-invalid" not in class_list:
                class_list.append("is-invalid")
            
            # Clean up duplicate classes
            seen = set()
            clean_class_list = []
            for cls in class_list:
                if cls not in seen:
                    seen.add(cls)
                    clean_class_list.append(cls)
            
            attrs["class"] = " ".join(clean_class_list)
            attrs["aria-invalid"] = "true"
            attrs["aria-describedby"] = f"error_{self.id_for_label}"

        return super().as_widget(widget=widget, attrs=attrs, only_initial=only_initial)


class ErrorClassMixin:
    bound_field_class = CustomBoundField

    def get_bound_field(self, field, field_name):
        return CustomBoundField(self, field, field_name)


def get_dependency_queryset(user, current_instance=None):
    from django.db.models import Q
    from .models import Task
    
    # 1. Exclude completed tasks and dummy/test/seed tasks
    base_qs = Task.objects.exclude(
        status="Completed"
    ).exclude(
        title__istartswith="Seed "
    ).exclude(
        title__istartswith="Test "
    ).exclude(
        title__istartswith="Dummy "
    )
    
    # 2. Restrict to visible tasks for non-CEO users
    from accounts.utils import is_ceo
    if user and user.is_authenticated and not is_ceo(user):
        base_qs = base_qs.filter(
            Q(assignee=user) | Q(assigned_to=user)
        )
        
    # 3. Exclude self-dependency and preserve existing dependency relation
    if current_instance:
        if current_instance.pk:
            base_qs = base_qs.exclude(pk=current_instance.pk)
        if current_instance.blocked_by_id:
            queryset = base_qs | Task.objects.filter(pk=current_instance.blocked_by_id)
        else:
            queryset = base_qs
    else:
        queryset = base_qs
        
    return queryset.distinct().order_by("title")


class TaskForm(ErrorClassMixin, forms.ModelForm):

    def __init__(self, *args, **kwargs):

        self.current_user = kwargs.pop("current_user", None)
        from accounts.utils import is_ceo
        if self.current_user and not is_ceo(self.current_user):
            # Sanitize data to prevent non-CEO users from assigning to others
            if args and hasattr(args[0], "copy"):
                data = args[0].copy()
                data.setlist("assigned_to", [str(self.current_user.id)])
                args = (data, *args[1:])
            elif "data" in kwargs and hasattr(kwargs["data"], "copy"):
                data = kwargs["data"].copy()
                if hasattr(data, "setlist"):
                    data.setlist("assigned_to", [str(self.current_user.id)])
                else:
                    data["assigned_to"] = [self.current_user.id]
                kwargs["data"] = data

        super().__init__(*args, **kwargs)

        from accounts.utils import get_ceo_user, is_ceo
        ceo = get_ceo_user()
        assigned_to_qs = User.objects.filter(is_active=True)
        if ceo:
            assigned_to_qs = assigned_to_qs.exclude(id=ceo.id)
        else:
            assigned_to_qs = assigned_to_qs.exclude(username__iexact="amit")

        self.fields["assigned_to"].queryset = (
            assigned_to_qs.order_by("first_name", "username")
        )

        # Non-CEO users can only assign tasks to themselves
        if (
            self.current_user
            and not is_ceo(self.current_user)
        ):
            self.fields["assigned_to"].queryset = User.objects.filter(
                id=self.current_user.id
            )
            self.fields["assigned_to"].widget = forms.MultipleHiddenInput()
            self.fields["assigned_to"].required = False

        self.fields["blocked_by"].queryset = get_dependency_queryset(
            self.current_user,
            self.instance
        )
        self.fields["blocked_by"].label_from_instance = lambda obj: obj.get_dependency_display()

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
            "blocked_by": DependencySelect(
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

    def clean_assigned_to(self):
        assigned_to = self.cleaned_data.get("assigned_to")
        from accounts.utils import is_ceo
        if (
            self.current_user
            and not is_ceo(self.current_user)
        ):
            return User.objects.filter(id=self.current_user.id)

        has_assignee = False
        if assigned_to and assigned_to.exists():
            has_assignee = True
        elif self.instance and self.instance.assignee_id:
            has_assignee = True
        elif self.current_user:
            has_assignee = True

        if not has_assignee:
            raise ValidationError("At least one assignee must be selected.")

        if assigned_to:
            return assigned_to.distinct()
        return assigned_to


class TaskCreateForm(TaskForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["task_type"].initial = Task.TEAM
        from accounts.utils import is_ceo
        if (
            self.current_user
            and not is_ceo(self.current_user)
        ):
            self.fields["task_type"].initial = Task.PERSONAL
            self.fields["task_type"].required = False
            self.fields["task_type"].widget = forms.HiddenInput()

    class Meta(TaskForm.Meta):

        fields = [
            "task_type",
            "title",
            "description",
            "team",
            "assigned_to",
            "due_date",
            "priority",
            "blocked_by",
        ]

    def clean(self):
        cleaned_data = super().clean()

        from accounts.utils import is_ceo
        if (
            self.current_user
            and not is_ceo(self.current_user)
        ):
            cleaned_data["task_type"] = Task.PERSONAL
            cleaned_data["assigned_to"] = User.objects.filter(id=self.current_user.id)

        return cleaned_data


class TaskStatusUpdateForm(ErrorClassMixin, forms.ModelForm):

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

class TaskCompletionForm(ErrorClassMixin, forms.ModelForm):
    """
    Maps completion details, outcome notes, and evidence upload properties directly into the UI layer.
    """
    class Meta:
        model = TaskCompletion
        fields = [
            "completion_notes",
            "outcome_notes",
            "evidence_upload",
        ]
        widgets = {
            "completion_notes": forms.Textarea(
                attrs={
                    "class": "w-full border border-gray-300 rounded p-3 text-base min-h-11",
                    "rows": 4,
                    "placeholder": "Document operational parameters, execution challenges, or milestone confirmations...",
                }
            ),
            "outcome_notes": forms.Textarea(
                attrs={
                    "class": "w-full border border-gray-300 rounded p-3 text-base min-h-11",
                    "rows": 4,
                    "placeholder": "Document the final outcome, results, or deliverables...",
                }
            ),
            "evidence_upload": forms.ClearableFileInput(
                attrs={
                    "class": "w-full border border-gray-300 rounded p-3 text-base min-h-11",
                }
            ),
        }

    def clean_evidence_upload(self):
        evidence = self.cleaned_data.get("evidence_upload")
        if evidence:
            # Enforce 10 MB limit
            if evidence.size > 10 * 1024 * 1024:
                raise ValidationError("File size cannot exceed 10 MB.")
            # Enforce allowed extensions
            import os
            ext = os.path.splitext(evidence.name)[1].lower()
            allowed_extensions = ['.pdf', '.png', '.jpg', '.jpeg', '.webp']
            if ext not in allowed_extensions:
                raise ValidationError("Only PDF, PNG, JPG, JPEG, and WEBP files are allowed.")
        return evidence


class TaskFollowUpForm(ErrorClassMixin, forms.ModelForm):
    class Meta:
        model = TaskFollowUp
        fields = ["follow_up_text"]
        widgets = {
            "follow_up_text": forms.Textarea(
                attrs={
                    "class": BASE_INPUT_CLASS,
                    "rows": 4,
                    "placeholder": "Add a concise follow-up note for assigned members.",
                }
            )
        }


class MemberTaskCreateForm(ErrorClassMixin, forms.ModelForm):
    def __init__(self, *args, **kwargs):
        self.current_user = kwargs.pop("current_user", None)
        super().__init__(*args, **kwargs)
        self.fields["blocked_by"].queryset = get_dependency_queryset(
            self.current_user,
            self.instance
        )
        self.fields["blocked_by"].label_from_instance = lambda obj: obj.get_dependency_display()
        self.fields["blocked_by"].required = False

    class Meta:
        model = Task
        fields = [
            "title",
            "description",
            "team",
            "due_date",
            "priority",
            "blocked_by",
        ]
        widgets = {
            "title": forms.TextInput(attrs={"class": BASE_INPUT_CLASS}),
            "description": forms.Textarea(attrs={"class": BASE_INPUT_CLASS, "rows": 4}),
            "team": forms.Select(attrs={"class": BASE_INPUT_CLASS}),
            "due_date": forms.DateInput(attrs={"type": "date", "class": BASE_INPUT_CLASS}),
            "priority": forms.Select(attrs={"class": BASE_INPUT_CLASS}),
            "blocked_by": DependencySelect(attrs={"class": BASE_INPUT_CLASS}),
        }

    def clean(self):
        cleaned_data = super().clean()
        if self.data and ("assignee" in self.data or "assigned_to" in self.data):
            raise ValidationError("You are not allowed to manipulate task assignments.")
        return cleaned_data
