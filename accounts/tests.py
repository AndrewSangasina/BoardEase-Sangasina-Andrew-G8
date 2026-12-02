import io
import tempfile
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .decorators import get_role
from .models import Role, User
from .validators import validate_contact_no
from django.core.exceptions import ValidationError


class AccountFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        tenant_role = Role.objects.get(role_name="Tenant")
        landlord_role = Role.objects.get(role_name="Landlord")
        cls.tenant = User.objects.create_user(
            username="tenant",
            email="tenant@example.test",
            password="test-password",
            role=tenant_role,
        )
        cls.landlord = User.objects.create_user(
            username="landlord",
            email="landlord@example.test",
            password="test-password",
            role=landlord_role,
        )

    def test_registration_creates_tenant_account(self):
        response = self.client.post(
            reverse("register"),
            {
                "first_name": "Test",
                "last_name": "Tenant",
                "username": "newtenant",
                "email": "newtenant@example.test",
                "contact_no": "09171234567",
                "role": Role.objects.get(role_name="Tenant").pk,
                "password1": "StrongTest123!",
                "password2": "StrongTest123!",
            },
        )

        self.assertRedirects(response, reverse("login"))
        user = User.objects.get(username="newtenant")
        self.assertEqual(user.email, "newtenant@example.test")
        self.assertEqual(user.role.role_name, "Tenant")

    def test_login_and_logout(self):
        login = self.client.post(
            reverse("login"),
            {"username": "tenant", "password": "test-password"},
        )
        self.assertRedirects(
            login,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )

        logout = self.client.post(reverse("logout"))
        self.assertRedirects(logout, reverse("login"))
        self.assertFalse("_auth_user_id" in self.client.session)

    def test_role_dashboard_redirect(self):
        self.client.force_login(self.tenant)

        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            reverse("tenant_dashboard"),
            fetch_redirect_response=False,
        )

    def test_profile_view_and_update(self):
        self.client.force_login(self.tenant)

        response = self.client.get(reverse("profile"))
        self.assertContains(response, "tenant")

        response = self.client.post(
            reverse("profile_edit"),
            {
                "first_name": "Updated",
                "last_name": "Tenant",
                "email": "updated-tenant@example.test",
                "contact_no": "09981234567",
            },
        )

        self.assertRedirects(response, reverse("profile"))
        self.tenant.refresh_from_db()
        self.assertEqual(self.tenant.first_name, "Updated")
        self.assertEqual(self.tenant.contact_no, "09981234567")


# ---------------------------------------------------------------------------
# PD3 hardening tests for the standard features
# ---------------------------------------------------------------------------

def register_data(**overrides):
    data = {
        "first_name": "Test",
        "last_name": "Tenant",
        "username": "newtenant",
        "email": "newtenant@example.test",
        "contact_no": "09171234567",
        "role": Role.objects.get(role_name="Tenant").pk,
        "password1": "StrongTest123!",
        "password2": "StrongTest123!",
    }
    data.update(overrides)
    return data


def profile_data(**overrides):
    data = {
        "first_name": "Updated",
        "last_name": "Tenant",
        "email": "tenant@example.test",
        "contact_no": "09981234567",
    }
    data.update(overrides)
    return data


def image_upload(name="photo.png", image_format="PNG"):
    buffer = io.BytesIO()
    Image.new("RGB", (10, 10), "blue").save(buffer, format=image_format)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=f"image/{image_format.lower()}")


class AccountFixtures:
    @classmethod
    def setUpTestData(cls):
        roles = {role.role_name: role for role in Role.objects.all()}
        cls.roles = roles
        cls.tenant = User.objects.create_user(
            username="tenant", email="tenant@example.test",
            password="test-password", role=roles["Tenant"],
        )
        cls.landlord = User.objects.create_user(
            username="landlord", email="landlord@example.test",
            password="test-password", role=roles["Landlord"],
        )
        cls.caretaker = User.objects.create_user(
            username="caretaker", email="caretaker@example.test",
            password="test-password", role=roles["Caretaker"],
        )


class RegistrationHardeningTests(AccountFixtures, TestCase):
    def test_invalid_registrations_are_rejected_and_create_no_account(self):
        landlord_id = self.roles["Landlord"].pk
        cases = {
            "duplicate email": {"email": "tenant@example.test"},
            "duplicate email, other case": {"email": "TENANT@Example.Test"},
            "duplicate username, other case": {"username": "TENANT"},
            "landlord role (tampered POST)": {"role": landlord_id},
            "unknown role id": {"role": 999999},
            "passwords do not match": {"password2": "Different123!"},
            "common password": {"password1": "password123", "password2": "password123"},
            "too short password": {"password1": "Ab1!", "password2": "Ab1!"},
            "numeric-only password": {"password1": "1234567890123", "password2": "1234567890123"},
            "contact is not a number": {"contact_no": "not-a-number"},
            "contact too short": {"contact_no": "123"},
            "blank first name": {"first_name": "   "},
            "blank last name": {"last_name": ""},
            "invalid email": {"email": "not-an-email"},
            "blank username": {"username": ""},
        }
        for label, overrides in cases.items():
            with self.subTest(label):
                before = User.objects.count()
                response = self.client.post(reverse("register"), register_data(**overrides))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Please fix the errors below.")
                self.assertEqual(User.objects.count(), before)

    def test_valid_registration_stores_a_hashed_password_and_lowercase_email(self):
        response = self.client.post(
            reverse("register"), register_data(email="New.Tenant@Example.Test"), follow=True
        )

        self.assertContains(response, "Account created!")
        user = User.objects.get(username="newtenant")
        self.assertEqual(user.email, "new.tenant@example.test")
        self.assertNotEqual(user.password, "StrongTest123!")
        self.assertTrue(user.check_password("StrongTest123!"))

    def test_caretaker_can_register(self):
        response = self.client.post(
            reverse("register"),
            register_data(username="newcaretaker", email="nc@example.test",
                          role=self.roles["Caretaker"].pk),
        )

        self.assertRedirects(response, reverse("login"))
        self.assertEqual(User.objects.get(username="newcaretaker").role.role_name, "Caretaker")

    def test_registration_page_shows_password_rules_as_a_list(self):
        response = self.client.get(reverse("register"))

        self.assertContains(response, "<ul>")  # help text renders as HTML without |safe

    def test_logged_in_user_is_redirected_away_from_registration(self):
        self.client.force_login(self.tenant)

        response = self.client.get(reverse("register"))

        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)

    def test_contact_number_validator(self):
        for good in ("09171234567", "+639171234567", "+63 917 123 4567", "(02) 8123-4567"):
            with self.subTest(good):
                validate_contact_no(good)
        for bad in ("abc", "12345", "0917-ABC-4567", "+", "1" * 16):
            with self.subTest(bad):
                with self.assertRaises(ValidationError):
                    validate_contact_no(bad)


class LoginAndAccessHardeningTests(AccountFixtures, TestCase):
    def test_wrong_password_shows_an_error_and_does_not_log_in(self):
        response = self.client.post(
            reverse("login"), {"username": "tenant", "password": "wrong-password"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid username or password.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_inactive_account_cannot_log_in(self):
        User.objects.filter(pk=self.tenant.pk).update(is_active=False)

        response = self.client.post(
            reverse("login"), {"username": "tenant", "password": "test-password"}
        )

        self.assertContains(response, "Invalid username or password.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post(self):
        self.client.force_login(self.tenant)

        response = self.client.get(reverse("logout"))

        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_protected_pages_require_login(self):
        for name in ("dashboard", "landlord_dashboard", "caretaker_dashboard",
                     "tenant_dashboard", "profile", "profile_edit"):
            url = reverse(name)
            with self.subTest(name):
                response = self.client.get(url)
                self.assertRedirects(
                    response, f"{reverse('login')}?next={url}", fetch_redirect_response=False
                )

    def test_each_role_is_sent_to_its_own_dashboard(self):
        expected = {
            self.landlord: "landlord_dashboard",
            self.caretaker: "caretaker_dashboard",
            self.tenant: "tenant_dashboard",
        }
        for user, name in expected.items():
            with self.subTest(user.username):
                self.client.force_login(user)
                response = self.client.get(reverse("dashboard"))
                self.assertRedirects(response, reverse(name), fetch_redirect_response=False)

    def test_users_cannot_open_another_roles_dashboard(self):
        blocked = [
            (self.tenant, "landlord_dashboard"), (self.tenant, "caretaker_dashboard"),
            (self.caretaker, "landlord_dashboard"), (self.caretaker, "tenant_dashboard"),
            (self.landlord, "tenant_dashboard"), (self.landlord, "caretaker_dashboard"),
        ]
        for user, name in blocked:
            with self.subTest(f"{user.username} -> {name}"):
                self.client.force_login(user)
                response = self.client.get(reverse(name), follow=True)
                self.assertContains(response, "You are not allowed to open that page.")

    def test_user_without_a_role_sees_the_no_role_page_and_no_role_menu(self):
        roleless = User.objects.create_user(
            username="roleless", email="roleless@example.test", password="test-password"
        )
        self.client.force_login(roleless)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "no role yet")
        self.assertNotContains(response, "Properties &amp; rooms")

    def test_superuser_without_a_role_is_a_landlord(self):
        admin = User.objects.create_superuser(
            username="boss", email="boss@example.test", password="test-password"
        )

        self.assertEqual(get_role(admin), "Landlord")
        self.client.force_login(admin)
        self.assertRedirects(
            self.client.get(reverse("dashboard")),
            reverse("landlord_dashboard"),
            fetch_redirect_response=False,
        )


class ProfileHardeningTests(AccountFixtures, TestCase):
    def setUp(self):
        media = tempfile.TemporaryDirectory()
        self.addCleanup(media.cleanup)
        override = override_settings(MEDIA_ROOT=media.name)
        override.enable()
        self.addCleanup(override.disable)
        self.client.force_login(self.tenant)

    def test_profile_page_shows_only_the_logged_in_users_data(self):
        response = self.client.get(reverse("profile"))

        self.assertContains(response, "tenant@example.test")
        self.assertNotContains(response, "landlord@example.test")

    def test_invalid_profile_updates_are_rejected(self):
        cases = {
            "email used by someone else": {"email": "landlord@example.test"},
            "email used by someone else, other case": {"email": "LANDLORD@example.test"},
            "invalid email": {"email": "nope"},
            "blank email": {"email": ""},
            "invalid contact number": {"contact_no": "call-me-maybe"},
            "first name too long": {"first_name": "x" * 151},
        }
        for label, overrides in cases.items():
            with self.subTest(label):
                response = self.client.post(reverse("profile_edit"), profile_data(**overrides))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Please fix the errors below.")
                self.tenant.refresh_from_db()
                self.assertEqual(self.tenant.email, "tenant@example.test")

    def test_valid_update_shows_success_message_and_normalizes_email(self):
        response = self.client.post(
            reverse("profile_edit"), profile_data(email="Fresh@Example.Test"), follow=True
        )

        self.assertContains(response, "Profile updated.")
        self.tenant.refresh_from_db()
        self.assertEqual(self.tenant.email, "fresh@example.test")

    def test_user_cannot_change_their_role_or_permissions_through_the_form(self):
        self.client.post(
            reverse("profile_edit"),
            profile_data(
                role=self.roles["Landlord"].pk, username="hacker",
                is_superuser="on", is_staff="on",
            ),
        )

        self.tenant.refresh_from_db()
        self.assertEqual(self.tenant.role.role_name, "Tenant")
        self.assertEqual(self.tenant.username, "tenant")
        self.assertFalse(self.tenant.is_superuser)
        self.assertFalse(self.tenant.is_staff)

    def test_valid_profile_photo_is_saved(self):
        response = self.client.post(
            reverse("profile_edit"), {**profile_data(), "profile_photo": image_upload()}
        )

        self.assertRedirects(response, reverse("profile"))
        self.tenant.refresh_from_db()
        self.assertTrue(self.tenant.profile_photo.name.startswith("profiles/"))

    def test_bad_profile_photos_are_rejected(self):
        cases = {
            "not an image": SimpleUploadedFile("photo.png", b"definitely not an image", "image/png"),
            "disallowed file type": image_upload("photo.bmp", "BMP"),
            "script disguised as image": SimpleUploadedFile("x.php", b"<?php ?>", "image/png"),
        }
        for label, upload in cases.items():
            with self.subTest(label):
                response = self.client.post(
                    reverse("profile_edit"), {**profile_data(), "profile_photo": upload}
                )
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Please fix the errors below.")
                self.tenant.refresh_from_db()
                self.assertFalse(self.tenant.profile_photo)

    def test_oversized_profile_photo_is_rejected(self):
        with mock.patch("accounts.validators.MAX_PROFILE_PHOTO_BYTES", 10):
            response = self.client.post(
                reverse("profile_edit"), {**profile_data(), "profile_photo": image_upload()}
            )

        self.assertContains(response, "2 MB or smaller")
        self.tenant.refresh_from_db()
        self.assertFalse(self.tenant.profile_photo)

    def test_profile_edit_post_without_csrf_token_is_rejected(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.tenant)

        response = csrf_client.post(reverse("profile_edit"), profile_data(first_name="Hacked"))

        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, "403_csrf.html")
        self.tenant.refresh_from_db()
        self.assertNotEqual(self.tenant.first_name, "Hacked")

    def test_registration_and_login_post_without_csrf_token_are_rejected(self):
        csrf_client = Client(enforce_csrf_checks=True)

        register = csrf_client.post(reverse("register"), register_data())
        login = csrf_client.post(
            reverse("login"), {"username": "tenant", "password": "test-password"}
        )

        self.assertEqual(register.status_code, 403)
        self.assertEqual(login.status_code, 403)
        self.assertFalse(User.objects.filter(username="newtenant").exists())
