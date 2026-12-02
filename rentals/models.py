from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxLengthValidator, MaxValueValidator, MinValueValidator
from django.db import models

MAX_ROOM_RENT = Decimal("1000000.00")
MAX_ROOM_OCCUPANTS = 20


class Property(models.Model):
    # PROTECT: a landlord who still owns properties cannot be deleted by accident.
    # Remove or reassign the properties first.
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="rental_properties",
    )
    name = models.CharField(max_length=120)
    address = models.CharField(max_length=255)
    description = models.TextField(blank=True, validators=[MaxLengthValidator(1000)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        verbose_name_plural = "properties"
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"],
                name="unique_property_name_per_owner",
            ),
        ]

    def __str__(self):
        return self.name


class Room(models.Model):
    # CASCADE: rooms are part of a property, so they go when the property is deleted.
    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name="rooms",
    )
    # SET_NULL: created_by is only an audit trail. The room survives if that account is removed.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_rental_rooms",
    )
    room_number = models.CharField(max_length=30)
    description = models.TextField(blank=True, validators=[MaxLengthValidator(1000)])
    rent_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01")), MaxValueValidator(MAX_ROOM_RENT)],
    )
    max_occupants = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(MAX_ROOM_OCCUPANTS)],
    )
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["property__name", "room_number"]
        indexes = [
            models.Index(fields=["property", "is_available"], name="room_property_available_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["property", "room_number"],
                name="unique_room_number_per_property",
            ),
            models.CheckConstraint(
                condition=models.Q(rent_amount__gt=0),
                name="room_rent_must_be_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(max_occupants__gt=0),
                name="room_occupants_must_be_positive",
            ),
        ]

    def __str__(self):
        return f"{self.property.name} - Room {self.room_number}"
