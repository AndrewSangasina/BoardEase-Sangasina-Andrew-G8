from decimal import Decimal
from unittest import mock

from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import Role, User
from .forms import PropertyForm, RoomForm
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


# ---------------------------------------------------------------------------
# PD3 hardening tests
# ---------------------------------------------------------------------------

VALID_PROPERTY = {"name": "Sunrise Lodge", "address": "7 Colon Street", "description": ""}


def room_data(**overrides):
    data = {
        "room_number": "301",
        "description": "",
        "rent_amount": "5000.00",
        "max_occupants": "2",
        "is_available": "on",
    }
    data.update(overrides)
    return data


class RentalFixtures:
    """Shared users, properties and rooms for the hardening tests."""

    @classmethod
    def setUpTestData(cls):
        roles = {role.role_name: role for role in Role.objects.all()}

        def make_user(username, role_name):
            return User.objects.create_user(
                username=username,
                email=f"{username}@example.test",
                password="test-password",
                role=roles[role_name],
            )

        cls.landlord = make_user("landlord", "Landlord")
        cls.other_landlord = make_user("other-landlord", "Landlord")
        cls.caretaker = make_user("caretaker", "Caretaker")
        cls.tenant = make_user("tenant", "Tenant")

        cls.property = Property.objects.create(
            owner=cls.landlord, name="BoardEase House", address="123 Test Street"
        )
        cls.second_property = Property.objects.create(
            owner=cls.landlord, name="Annex", address="9 Side Road"
        )
        cls.other_property = Property.objects.create(
            owner=cls.other_landlord, name="Other House", address="55 Far Street"
        )
        cls.room = Room.objects.create(
            property=cls.property, created_by=cls.landlord,
            room_number="101", rent_amount=Decimal("8500.00"), max_occupants=2,
        )
        cls.hidden_room = Room.objects.create(
            property=cls.property, created_by=cls.landlord,
            room_number="102", rent_amount=Decimal("9000.00"), is_available=False,
        )
        cls.annex_room = Room.objects.create(
            property=cls.second_property, created_by=cls.landlord,
            room_number="A1", rent_amount=Decimal("4000.00"),
        )
        cls.other_room = Room.objects.create(
            property=cls.other_property, created_by=cls.other_landlord,
            room_number="1", rent_amount=Decimal("3000.00"),
        )

    # URLs that only the owning landlord may use.
    def manage_urls(self):
        p, r = self.property.pk, self.room.pk
        return [
            reverse("rentals:property_create"),
            reverse("rentals:property_update", args=[p]),
            reverse("rentals:property_delete", args=[p]),
            reverse("rentals:room_create", args=[p]),
            reverse("rentals:room_update", args=[p, r]),
            reverse("rentals:room_delete", args=[p, r]),
        ]

    # URLs any logged-in user with a role may browse.
    def browse_urls(self):
        return [
            reverse("rentals:property_list"),
            reverse("rentals:property_detail", args=[self.property.pk]),
        ]

    def snapshot(self):
        return (
            list(Property.objects.order_by("pk").values_list("pk", "name", "address", "owner_id")),
            list(Room.objects.order_by("pk").values_list(
                "pk", "room_number", "rent_amount", "is_available", "property_id")),
        )


class RentalLoginRequiredTests(RentalFixtures, TestCase):
    def test_every_rental_page_requires_login(self):
        for url in self.browse_urls() + self.manage_urls():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertRedirects(
                    response, f"{reverse('login')}?next={url}",
                    fetch_redirect_response=False,
                )

    def test_anonymous_post_cannot_change_anything(self):
        before = self.snapshot()
        payload = {**VALID_PROPERTY, **room_data()}
        for url in self.manage_urls():
            with self.subTest(url=url):
                response = self.client.post(url, payload)
                self.assertRedirects(
                    response, f"{reverse('login')}?next={url}",
                    fetch_redirect_response=False,
                )
        self.assertEqual(before, self.snapshot())


class RentalRoleAccessTests(RentalFixtures, TestCase):
    def test_caretaker_and_tenant_cannot_use_management_pages(self):
        before = self.snapshot()
        payload = {**VALID_PROPERTY, **room_data()}
        for user in (self.caretaker, self.tenant):
            self.client.force_login(user)
            for url in self.manage_urls():
                with self.subTest(user=user.username, url=url):
                    for method in (self.client.get, self.client.post):
                        response = method(url, payload) if method == self.client.post else method(url)
                        self.assertRedirects(
                            response, reverse("dashboard"), fetch_redirect_response=False
                        )
        self.assertEqual(before, self.snapshot())

    def test_caretaker_and_tenant_see_only_available_rooms(self):
        for user in (self.caretaker, self.tenant):
            self.client.force_login(user)
            response = self.client.get(
                reverse("rentals:property_detail", args=[self.property.pk])
            )
            with self.subTest(user=user.username):
                self.assertContains(response, "101")
                self.assertNotContains(response, "102")
                self.assertNotContains(response, "Edit")

    def test_property_with_only_unavailable_rooms_is_hidden_from_tenants(self):
        hidden = Property.objects.create(
            owner=self.landlord, name="Hidden Hall", address="Nowhere"
        )
        Room.objects.create(
            property=hidden, created_by=self.landlord, room_number="1",
            rent_amount=Decimal("1000"), is_available=False,
        )
        self.client.force_login(self.tenant)

        listing = self.client.get(reverse("rentals:property_list"))
        detail = self.client.get(reverse("rentals:property_detail", args=[hidden.pk]))

        self.assertNotContains(listing, "Hidden Hall")
        self.assertEqual(detail.status_code, 404)

    def test_user_without_a_role_is_sent_back_to_the_dashboard(self):
        roleless = User.objects.create_user(
            username="roleless", email="roleless@example.test", password="test-password"
        )
        self.client.force_login(roleless)
        for url in self.browse_urls():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertRedirects(
                    response, reverse("dashboard"), fetch_redirect_response=False
                )

    def test_superuser_without_role_is_treated_as_landlord(self):
        admin = User.objects.create_superuser(
            username="boss", email="boss@example.test", password="test-password"
        )
        self.client.force_login(admin)

        response = self.client.get(reverse("rentals:property_create"))

        self.assertEqual(response.status_code, 200)


class RentalOtherUsersRecordsTests(RentalFixtures, TestCase):
    """Changing an ID in the URL must never expose or change someone else's record."""

    def test_other_landlord_gets_404_for_every_url_of_a_property_they_do_not_own(self):
        before = self.snapshot()
        self.client.force_login(self.other_landlord)
        payload = {**VALID_PROPERTY, **room_data(room_number="777")}
        urls = [u for u in self.manage_urls() if u != reverse("rentals:property_create")]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url, payload).status_code, 404)
        # The detail page is read-only, so only GET applies.
        detail = reverse("rentals:property_detail", args=[self.property.pk])
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(before, self.snapshot())

    def test_landlord_list_only_contains_their_own_properties(self):
        self.client.force_login(self.landlord)

        response = self.client.get(reverse("rentals:property_list"))

        self.assertContains(response, "BoardEase House")
        self.assertContains(response, "Annex")
        self.assertNotContains(response, "Other House")

    def test_room_cannot_be_reached_through_a_different_property(self):
        # Same landlord, but the room belongs to `property`, not `second_property`.
        before = self.snapshot()
        self.client.force_login(self.landlord)
        for name in ("rentals:room_update", "rentals:room_delete"):
            url = reverse(name, args=[self.second_property.pk, self.room.pk])
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url, room_data()).status_code, 404)
        self.assertEqual(before, self.snapshot())

    def test_unknown_ids_show_the_custom_404_page(self):
        self.client.force_login(self.landlord)
        missing = 999999
        urls = [
            reverse("rentals:property_detail", args=[missing]),
            reverse("rentals:property_update", args=[missing]),
            reverse("rentals:property_delete", args=[missing]),
            reverse("rentals:room_create", args=[missing]),
            reverse("rentals:room_update", args=[self.property.pk, missing]),
            reverse("rentals:room_delete", args=[self.property.pk, missing]),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 404)
                self.assertTemplateUsed(response, "404.html")


class RentalRequestSafetyTests(RentalFixtures, TestCase):
    def test_get_shows_confirmation_and_never_deletes(self):
        self.client.force_login(self.landlord)
        for url in (
            reverse("rentals:property_delete", args=[self.property.pk]),
            reverse("rentals:room_delete", args=[self.property.pk, self.room.pk]),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "cannot be undone")
                self.assertContains(response, "csrfmiddlewaretoken")
        self.assertTrue(Property.objects.filter(pk=self.property.pk).exists())
        self.assertTrue(Room.objects.filter(pk=self.room.pk).exists())

    def test_property_delete_confirmation_warns_about_rooms(self):
        self.client.force_login(self.landlord)

        response = self.client.get(reverse("rentals:property_delete", args=[self.property.pk]))

        self.assertContains(response, "This will also delete 2 rooms")

    def test_other_http_methods_are_rejected(self):
        before = self.snapshot()
        self.client.force_login(self.landlord)
        delete_url = reverse("rentals:property_delete", args=[self.property.pk])
        self.assertEqual(self.client.delete(delete_url).status_code, 405)
        self.assertEqual(self.client.put(delete_url).status_code, 405)
        self.assertEqual(self.client.post(reverse("rentals:property_list")).status_code, 405)
        self.assertEqual(before, self.snapshot())

    def test_post_without_csrf_token_is_rejected(self):
        before = self.snapshot()
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.landlord)

        create = csrf_client.post(reverse("rentals:property_create"), VALID_PROPERTY)
        delete = csrf_client.post(reverse("rentals:property_delete", args=[self.property.pk]))

        self.assertEqual(create.status_code, 403)
        self.assertEqual(delete.status_code, 403)
        self.assertTemplateUsed(create, "403_csrf.html")
        self.assertEqual(before, self.snapshot())

    def test_forms_render_a_csrf_token(self):
        self.client.force_login(self.landlord)
        for url in self.manage_urls():
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), "csrfmiddlewaretoken")


class PropertyValidationTests(RentalFixtures, TestCase):
    def form(self, owner=None, **overrides):
        return PropertyForm(data={**VALID_PROPERTY, **overrides}, owner=owner or self.landlord)

    def test_valid_property_is_accepted_and_trimmed(self):
        form = self.form(name="  Sunrise Lodge  ", address="  7 Colon Street ")

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["name"], "Sunrise Lodge")
        self.assertEqual(form.cleaned_data["address"], "7 Colon Street")

    def test_invalid_properties_are_rejected(self):
        cases = {
            "blank name": ("name", ""),
            "whitespace name": ("name", "     "),
            "symbols-only name": ("name", "---"),
            "name too long": ("name", "x" * 121),
            "blank address": ("address", ""),
            "symbols-only address": ("address", "???"),
            "address too long": ("address", "x" * 256),
            "description too long": ("description", "x" * 1001),
        }
        for label, (field, value) in cases.items():
            with self.subTest(label):
                form = self.form(**{field: value})
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_duplicate_name_is_rejected_per_owner_ignoring_case(self):
        self.assertIn("name", self.form(name="boardease house").errors)
        self.assertIn("name", self.form(name="  BOARDEASE HOUSE ").errors)

    def test_same_name_is_allowed_for_a_different_landlord(self):
        form = self.form(owner=self.other_landlord, name="BoardEase House")

        self.assertTrue(form.is_valid(), form.errors)

    def test_editing_a_property_may_keep_its_own_name(self):
        form = PropertyForm(
            data={**VALID_PROPERTY, "name": "BoardEase House"},
            owner=self.landlord,
            instance=self.property,
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_post_saves_nothing_and_explains_why(self):
        before = self.snapshot()
        self.client.force_login(self.landlord)

        response = self.client.post(
            reverse("rentals:property_create"), {**VALID_PROPERTY, "name": "BoardEase House"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please correct the errors below.")
        self.assertContains(response, "You already have a property with this name.")
        self.assertEqual(before, self.snapshot())

    def test_double_submit_creates_only_one_property(self):
        self.client.force_login(self.landlord)
        url = reverse("rentals:property_create")

        first = self.client.post(url, VALID_PROPERTY)
        second = self.client.post(url, VALID_PROPERTY)

        self.assertEqual(first.status_code, 302)  # redirect after POST
        self.assertEqual(second.status_code, 200)  # rejected, not saved twice
        self.assertEqual(Property.objects.filter(name="Sunrise Lodge").count(), 1)


class RoomValidationTests(RentalFixtures, TestCase):
    def form(self, **overrides):
        return RoomForm(data=room_data(**overrides), property_obj=self.property)

    def test_valid_room_is_accepted_and_trimmed(self):
        form = self.form(room_number="  301  ")

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["room_number"], "301")

    def test_boundary_values_are_accepted(self):
        for overrides in (
            {"rent_amount": "0.01"},
            {"rent_amount": "1000000.00"},
            {"max_occupants": "1"},
            {"max_occupants": "20"},
        ):
            with self.subTest(overrides):
                form = self.form(**overrides)
                self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_values_are_rejected(self):
        cases = [
            ("rent_amount", ""), ("rent_amount", "0"), ("rent_amount", "-5"),
            ("rent_amount", "abc"), ("rent_amount", "1000000.01"), ("rent_amount", "12.345"),
            ("max_occupants", ""), ("max_occupants", "0"), ("max_occupants", "-1"),
            ("max_occupants", "21"), ("max_occupants", "abc"), ("max_occupants", "2.5"),
            ("room_number", ""), ("room_number", "   "), ("room_number", "!!!"),
            ("room_number", "x" * 31),
            ("description", "x" * 1001),
        ]
        for field, value in cases:
            with self.subTest(field=field, value=value[:12]):
                form = self.form(**{field: value})
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_duplicate_room_number_is_rejected_ignoring_case_and_spaces(self):
        Room.objects.create(
            property=self.property, created_by=self.landlord,
            room_number="B2", rent_amount=Decimal("1000"),
        )
        for number in ("101", " 101 ", "b2", "B2"):
            with self.subTest(number=number):
                self.assertIn("room_number", self.form(room_number=number).errors)

    def test_same_room_number_is_allowed_at_another_property(self):
        form = RoomForm(data=room_data(room_number="101"), property_obj=self.second_property)

        self.assertTrue(form.is_valid(), form.errors)

    def test_editing_a_room_may_keep_its_own_number(self):
        form = RoomForm(
            data=room_data(room_number="101"), property_obj=self.property, instance=self.room
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_post_saves_nothing_and_shows_error_messages(self):
        before = self.snapshot()
        self.client.force_login(self.landlord)

        response = self.client.post(
            reverse("rentals:room_create", args=[self.property.pk]),
            room_data(rent_amount="-10", max_occupants="0"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please correct the errors below.")
        self.assertContains(response, "Monthly rent must be greater than zero.")
        self.assertContains(response, "Maximum occupants must be at least one.")
        self.assertEqual(before, self.snapshot())

    def test_room_is_recorded_with_its_creator_and_property(self):
        self.client.force_login(self.landlord)

        self.client.post(reverse("rentals:room_create", args=[self.property.pk]), room_data())

        room = Room.objects.get(property=self.property, room_number="301")
        self.assertEqual(room.created_by, self.landlord)
        self.assertEqual(room.rent_amount, Decimal("5000.00"))


class RentalMessagesAndErrorHandlingTests(RentalFixtures, TestCase):
    def test_success_messages_are_shown_for_every_action(self):
        self.client.force_login(self.landlord)
        steps = [
            ("rentals:property_create", [], VALID_PROPERTY, "Property created."),
            ("rentals:property_update", [self.second_property.pk],
             {**VALID_PROPERTY, "name": "Annex Renamed"}, "Property updated."),
            ("rentals:room_create", [self.property.pk], room_data(), "Room added."),
            ("rentals:room_update", [self.property.pk, self.room.pk],
             room_data(room_number="101"), "Room updated."),
            ("rentals:room_delete", [self.property.pk, self.room.pk], {}, "Room deleted."),
            ("rentals:property_delete", [self.property.pk], {},
             "Property and its rooms were deleted."),
        ]
        for name, args, data, expected in steps:
            with self.subTest(expected):
                response = self.client.post(reverse(name, args=args), data, follow=True)
                self.assertContains(response, expected)

    def test_database_error_during_save_is_reported_instead_of_crashing(self):
        # Simulates two requests racing past the form's duplicate check.
        self.client.force_login(self.landlord)
        with mock.patch.object(Room, "save", side_effect=IntegrityError("race")):
            response = self.client.post(
                reverse("rentals:room_create", args=[self.property.pk]), room_data()
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "conflicts with an existing record")
        self.assertFalse(Room.objects.filter(room_number="301").exists())

    def test_protected_delete_is_reported_instead_of_crashing(self):
        self.client.force_login(self.landlord)
        error = ProtectedError("protected", [self.room])
        with mock.patch.object(Property, "delete", side_effect=error):
            response = self.client.post(
                reverse("rentals:property_delete", args=[self.property.pk]), follow=True
            )

        self.assertContains(response, "cannot be deleted because other records depend on it")
        self.assertTrue(Property.objects.filter(pk=self.property.pk).exists())


class RentalDataIntegrityTests(RentalFixtures, TestCase):
    def test_database_rejects_rows_that_break_the_rules(self):
        base = {
            "property": self.property, "created_by": self.landlord,
            "rent_amount": Decimal("1000"), "max_occupants": 1,
        }
        bad_rooms = [
            {"room_number": "X1", "rent_amount": Decimal("0")},
            {"room_number": "X2", "rent_amount": Decimal("-1")},
            {"room_number": "X3", "max_occupants": 0},
            {"room_number": "101"},  # duplicate number in the same property
        ]
        for overrides in bad_rooms:
            with self.subTest(overrides):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Room.objects.create(**{**base, **overrides})
        with self.assertRaises(IntegrityError), transaction.atomic():
            Property.objects.create(owner=self.landlord, name="BoardEase House", address="dup")

    def test_deleting_a_property_deletes_its_rooms(self):
        self.property.delete()

        self.assertFalse(Room.objects.filter(property_id=self.property.pk).exists())
        self.assertTrue(Room.objects.filter(pk=self.annex_room.pk).exists())

    def test_landlord_with_properties_cannot_be_deleted(self):
        with self.assertRaises(ProtectedError):
            self.landlord.delete()

        self.assertTrue(Property.objects.filter(owner=self.landlord).exists())

    def test_room_survives_when_its_creator_account_is_removed(self):
        helper = User.objects.create_user(
            username="helper", email="helper@example.test", password="test-password",
            role=Role.objects.get(role_name="Landlord"),
        )
        room = Room.objects.create(
            property=self.property, created_by=helper,
            room_number="H1", rent_amount=Decimal("1500"),
        )

        helper.delete()
        room.refresh_from_db()

        self.assertIsNone(room.created_by)

    def test_property_list_query_count_does_not_grow_with_more_properties(self):
        self.client.force_login(self.landlord)
        url = reverse("rentals:property_list")
        self.client.get(url)  # warm-up (session, caches)

        with CaptureQueriesContext(connection) as few:
            self.client.get(url)
        for number in range(5):
            extra = Property.objects.create(
                owner=self.landlord, name=f"Extra {number}", address="Somewhere"
            )
            Room.objects.create(
                property=extra, created_by=self.landlord,
                room_number="1", rent_amount=Decimal("1000"),
            )
        with CaptureQueriesContext(connection) as many:
            response = self.client.get(url)

        self.assertContains(response, "Extra 4")
        self.assertEqual(len(few), len(many))
