from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import User, Role
from .validators import validate_contact_no


class StyledFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs["class"] = css


class LoginForm(StyledFormMixin, AuthenticationForm):
    pass


class RegisterForm(StyledFormMixin, UserCreationForm):
    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=True)
    email = forms.EmailField(required=True)
    contact_no = forms.CharField(
        max_length=20,
        required=True,
        label="Contact number",
        validators=[validate_contact_no],
    )
    # Only Caretaker and Tenant can self-register. A tampered POST with the Landlord
    # role id fails validation because it is not in this queryset.
    role = forms.ModelChoiceField(
        queryset=Role.objects.filter(role_name__in=["Caretaker", "Tenant"]),
        empty_label=None,
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name", "username", "email",
                  "contact_no", "role", "password1", "password2"]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email


class ProfileForm(StyledFormMixin, forms.ModelForm):
    # Only these fields can be changed. Role, username and permissions are not editable here,
    # so a tampered POST cannot escalate privileges.
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "contact_no", "profile_photo"]
        labels = {"contact_no": "Contact number", "profile_photo": "Profile photo"}
        help_texts = {"profile_photo": "JPG, PNG, WEBP or GIF, up to 2 MB."}

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This email is already in use.")
        return email
