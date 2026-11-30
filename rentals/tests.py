from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from .forms import RoomForm
from .models import Property, Room


class RentalInventoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        landlord_role = Role.objects.get(role_name="Landlord")
        tenant_role = Role.objects.get(role_name="Tenant")
        cls.landlord = User.objects.create_user(
            username="landlord",
            email="landlord@example.test",
            password="test-password",
            role=landlord_role,
        )
        cls.other_landlord = User.objects.create_user(
            username="other-landlord",
            email="other-landlord@example.test",
            password="test-password",
            role=landlord_role,
        )
        cls.tenant = User.objects.create_user(
            username="tenant",
            email="tenant@example.test",
            password="test-password",
            role=tenant_role,
        )
        cls.property = Property.objects.create(
            owner=cls.landlord,
            name="BoardEase House",
            address="123 Test Street",
        )
        cls.available_room = Room.objects.create(
            property=cls.property,
            created_by=cls.landlord,
            room_number="101",
            rent_amount=Decimal("8500.00"),
            max_occupants=2,
        )
        cls.unavailable_room = Room.objects.create(
            property=cls.property,
            created_by=cls.landlord,
            room_number="102",
            rent_amount=Decimal("9000.00"),
            is_available=False,
        )

    def test_feature_pages_require_login(self):
        response = self.client.get(reverse("rentals:property_list"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('rentals:property_list')}",
        )

    def test_landlord_can_create_update_and_delete_property(self):
        self.client.force_login(self.landlord)
        response = self.client.post(
            reverse("rentals:property_create"),
            {"name": "New House", "address": "456 Main Road", "description": "Near campus"},
        )
        property_obj = Property.objects.get(name="New House")
        self.assertEqual(property_obj.owner, self.landlord)
        self.assertRedirects(
            response,
            reverse("rentals:property_detail", args=[property_obj.pk]),
        )

        response = self.client.post(
            reverse("rentals:property_update", args=[property_obj.pk]),
            {"name": "Updated House", "address": "789 Main Road", "description": ""},
        )
        property_obj.refresh_from_db()
        self.assertEqual(property_obj.name, "Updated House")
        self.assertRedirects(
            response,
            reverse("rentals:property_detail", args=[property_obj.pk]),
        )

        response = self.client.post(
            reverse("rentals:property_delete", args=[property_obj.pk])
        )
        self.assertFalse(Property.objects.filter(pk=property_obj.pk).exists())
        self.assertRedirects(response, reverse("rentals:property_list"))

    def test_landlord_can_create_update_and_delete_room(self):
        self.client.force_login(self.landlord)
        response = self.client.post(
            reverse("rentals:room_create", args=[self.property.pk]),
            {
                "room_number": "201",
                "description": "Second floor",
                "rent_amount": "9500.00",
                "max_occupants": "2",
                "is_available": "on",
            },
        )
        room = Room.objects.get(property=self.property, room_number="201")
        self.assertEqual(room.created_by, self.landlord)
        self.assertRedirects(
            response,
            reverse("rentals:property_detail", args=[self.property.pk]),
        )

        response = self.client.post(
            reverse("rentals:room_update", args=[self.property.pk, room.pk]),
            {
                "room_number": "201A",
                "description": "Updated room",
                "rent_amount": "10000.00",
                "max_occupants": "3",
                "is_available": "",
            },
        )
        room.refresh_from_db()
        self.assertEqual(room.room_number, "201A")
        self.assertEqual(room.rent_amount, Decimal("10000.00"))
        self.assertFalse(room.is_available)
        self.assertRedirects(
            response,
            reverse("rentals:property_detail", args=[self.property.pk]),
        )

        response = self.client.post(
            reverse("rentals:room_delete", args=[self.property.pk, room.pk])
        )
        self.assertFalse(Room.objects.filter(pk=room.pk).exists())
        self.assertRedirects(
            response,
            reverse("rentals:property_detail", args=[self.property.pk]),
        )

    def test_landlord_cannot_manage_another_landlords_property(self):
        self.client.force_login(self.other_landlord)

        response = self.client.get(
            reverse("rentals:property_update", args=[self.property.pk])
        )

        self.assertEqual(response.status_code, 404)

    def test_tenant_can_browse_only_available_rooms(self):
        self.client.force_login(self.tenant)

        list_response = self.client.get(reverse("rentals:property_list"))
        detail_response = self.client.get(
            reverse("rentals:property_detail", args=[self.property.pk])
        )

        self.assertContains(list_response, "BoardEase House")
        self.assertContains(detail_response, "101")
        self.assertNotContains(detail_response, "102")

    def test_tenant_cannot_create_properties(self):
        self.client.force_login(self.tenant)

        response = self.client.get(reverse("rentals:property_create"))

        self.assertRedirects(
            response,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )
        self.assertFalse(Property.objects.filter(owner=self.tenant).exists())

    def test_room_form_rejects_duplicate_number_and_nonpositive_rent(self):
        form = RoomForm(
            data={
                "room_number": "101",
                "description": "",
                "rent_amount": "0",
                "max_occupants": "1",
                "is_available": "on",
            },
            property_obj=self.property,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("room_number", form.errors)
        self.assertIn("rent_amount", form.errors)
