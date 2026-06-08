from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from accounts.utils import is_ceo


class UsernameChangeForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["username"]

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)
        self.fields["username"].required = True
        
        # Add tailwind styling classes
        self.fields["username"].widget.attrs.update({
            "class": "w-full border border-gray-300 rounded p-3 text-base min-h-11 focus:outline-none focus:ring-2 focus:ring-blue-500",
        })

    def clean_username(self):
        username = self.cleaned_data.get("username")
        if not username:
            raise ValidationError("Username cannot be empty.")

        # Backend lock: CEO username cannot be changed
        if self.user and is_ceo(self.user):
            if username != self.user.username:
                raise ValidationError("CEO username is reserved and cannot be changed.")

        # Case-insensitive uniqueness check against other users
        qs = User.objects.exclude(pk=self.user.pk) if self.user else User.objects.all()
        if qs.filter(username__iexact=username).exists():
            raise ValidationError("A user with that username already exists.")

        return username
