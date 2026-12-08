"""Create one test account per role plus sample inventory. Safe to run repeatedly."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Role
from rentals.models import Property, Room

TEST_PASSWORD = "BoardEase#Test2026"  # test password only (listed in README)

ACCOUNTS = [
    # username, email, role, first, last, contact
    ("landlord_test", "landlord.test@boardease.example", "Landlord", "Lara", "Landlord", "09170000001"),
    ("caretaker_test", "caretaker.test@boardease.example", "Caretaker", "Carlo", "Caretaker", "09170000002"),
    ("tenant_test", "tenant.test@boardease.example", "Tenant", "Tina", "Tenant", "09170000003"),
]

PROPERTIES = {
    "Sunrise Boarding House": (
        "12 Mabini St., Naga, Cebu",
        "Quiet boarding house near the market and jeepney route.",
        [("101", "Single room with fan", "2500.00", 1, True),
         ("102", "Double room with own comfort room", "4200.00", 2, True),
         ("103", "Bedspace, shared room", "1500.00", 4, True),
         ("201", "Single room, second floor", "2800.00", 1, False)],
    ),
    "Riverside Apartments": (
        "45 Rizal Ave., Naga, Cebu",
        "Apartment units with kitchenette and parking.",
        [("A1", "Studio unit", "6500.00", 2, True),
         ("A2", "One-bedroom unit", "8500.00", 3, True),
         ("B1", "Two-bedroom unit", "11000.00", 5, False)],
    ),
}


class Command(BaseCommand):
    help = "Create test accounts (one per role) and sample properties/rooms."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        users = {}
        for username, email, role_name, first, last, contact in ACCOUNTS:
            role, _ = Role.objects.get_or_create(role_name=role_name)
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"email": email, "first_name": first, "last_name": last,
                          "role": role, "contact_no": contact},
            )
            user.role = role
            user.set_password(TEST_PASSWORD)
            user.save()
            users[role_name] = user
            self.stdout.write(f"{'Created' if created else 'Updated'} {username} ({role_name})")

        landlord = users["Landlord"]
        for name, (address, desc, rooms) in PROPERTIES.items():
            prop, _ = Property.objects.get_or_create(
                owner=landlord, name=name, defaults={"address": address, "description": desc}
            )
            for number, rdesc, rent, cap, available in rooms:
                Room.objects.get_or_create(
                    property=prop, room_number=number,
                    defaults={"description": rdesc, "rent_amount": Decimal(rent),
                              "max_occupants": cap, "is_available": available,
                              "created_by": landlord},
                )
        self.stdout.write(self.style.SUCCESS("Demo data ready."))



# PD4: seeds test accounts per role and sample properties for the deployed demo