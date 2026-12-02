from django.contrib.auth.models import AbstractUser
from django.core.validators import FileExtensionValidator
from django.db import models

from .validators import validate_contact_no, validate_profile_photo_size


class Role(models.Model):
    role_name = models.CharField(max_length=30, unique=True)

    def __str__(self):
        return self.role_name


class User(AbstractUser):
    email = models.EmailField(unique=True)
    # PROTECT: a role that still has users cannot be deleted. Null is allowed for superusers.
    role = models.ForeignKey(Role, on_delete=models.PROTECT, null=True, blank=True)
    contact_no = models.CharField(
        max_length=20, blank=True, validators=[validate_contact_no]
    )
    profile_photo = models.ImageField(
        upload_to="profiles/",
        blank=True,
        null=True,
        validators=[
            FileExtensionValidator(["jpg", "jpeg", "png", "webp", "gif"]),
            validate_profile_photo_size,
        ],
    )
