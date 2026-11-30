from django import forms

from accounts.forms import StyledFormMixin
from .models import Property, Room


class PropertyForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Property
        fields = ["name", "address", "description"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_name(self):
        return self.cleaned_data["name"].strip()

    def clean_address(self):
        return self.cleaned_data["address"].strip()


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
            "description": forms.Textarea(attrs={"rows": 3}),
            "rent_amount": forms.NumberInput(attrs={"min": "0.01", "step": "0.01"}),
            "max_occupants": forms.NumberInput(attrs={"min": "1", "step": "1"}),
        }
        labels = {
            "rent_amount": "Monthly rent",
            "max_occupants": "Maximum occupants",
            "is_available": "Available for rent",
        }

    def clean_room_number(self):
        room_number = self.cleaned_data["room_number"].strip()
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
        return rent_amount

    def clean_max_occupants(self):
        max_occupants = self.cleaned_data["max_occupants"]
        if max_occupants < 1:
            raise forms.ValidationError("Maximum occupants must be at least one.")
        return max_occupants
