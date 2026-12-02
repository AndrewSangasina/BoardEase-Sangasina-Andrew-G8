import re

from django.core.exceptions import ValidationError

MAX_PROFILE_PHOTO_BYTES = 2 * 1024 * 1024  # 2 MB

_SEPARATORS = re.compile(r"[\s\-()]")
_PHONE = re.compile(r"\+?\d{7,15}")


def validate_contact_no(value):
    """Accept 7-15 digits with an optional leading +. Spaces, dashes and brackets are ignored."""
    cleaned = _SEPARATORS.sub("", value or "")
    if not _PHONE.fullmatch(cleaned):
        raise ValidationError(
            "Enter a valid contact number (7 to 15 digits, optional leading +)."
        )


def validate_profile_photo_size(file):
    if file.size > MAX_PROFILE_PHOTO_BYTES:
        raise ValidationError("Profile photo must be 2 MB or smaller.")
