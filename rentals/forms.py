from django import forms

from accounts.forms import StyledFormMixin
from .models import MAX_ROOM_OCCUPANTS, MAX_ROOM_RENT, Property, Room


def _require_letters_or_digits(value, label):
    """Reject values such as '---' or '   ' that are technically non-empty."""
    if not any(char.isalnum() for char in value):
        raise forms.ValidationError(f"{label} must contain letters or numbers.")


class PropertyForm(StyledFormMixin, forms.ModelForm):
    def __init__(self, *args, owner, **kwargs):
        self.owner = owner
        super().__init__(*args, **kwargs)

    class Meta:
        model = Property
        fields = ["name", "address", "description"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "maxlength": "1000"}),
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        _require_letters_or_digits(name, "Property name")
        duplicates = Property.objects.filter(owner=self.owner, name__iexact=name)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("You already have a property with this name.")
        return name

    def clean_address(self):
        address = self.cleaned_data["address"].strip()
        _require_letters_or_digits(address, "Address")
        return address


class RoomForm(StyledFormMixin, forms.ModelForm):
    def __init__(self, *args, property_obj, **kwargs):
        self.property_obj = property_obj
        super().__init__(*args, **kwargs)

    class Meta:
        model = Room
        fields = [
            "room_number",
            "description",
            "rent_amount",
            "max_occupants",
            "is_available",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "maxlength": "1000"}),
            "rent_amount": forms.NumberInput(
                attrs={"min": "0.01", "max": str(MAX_ROOM_RENT), "step": "0.01"}
            ),
            "max_occupants": forms.NumberInput(
                attrs={"min": "1", "max": str(MAX_ROOM_OCCUPANTS), "step": "1"}
            ),
        }
        labels = {
            "rent_amount": "Monthly rent",
            "max_occupants": "Maximum occupants",
            "is_available": "Available for rent",
        }

    def clean_room_number(self):
        room_number = self.cleaned_data["room_number"].strip()
        _require_letters_or_digits(room_number, "Room number")
        duplicates = Room.objects.filter(
            property=self.property_obj,
            room_number__iexact=room_number,
        )
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError(
                "A room with this number already exists at this property."
            )
        return room_number

    def clean_rent_amount(self):
        rent_amount = self.cleaned_data["rent_amount"]
        if rent_amount <= 0:
            raise forms.ValidationError("Monthly rent must be greater than zero.")
        if rent_amount > MAX_ROOM_RENT:
            raise forms.ValidationError(
                f"Monthly rent cannot be more than {MAX_ROOM_RENT:,.2f}."
            )
        return rent_amount

    def clean_max_occupants(self):
        max_occupants = self.cleaned_data["max_occupants"]
        if max_occupants < 1:
            raise forms.ValidationError("Maximum occupants must be at least one.")
        if max_occupants > MAX_ROOM_OCCUPANTS:
            raise forms.ValidationError(
                f"Maximum occupants cannot be more than {MAX_ROOM_OCCUPANTS}."
            )
        return max_occupants
