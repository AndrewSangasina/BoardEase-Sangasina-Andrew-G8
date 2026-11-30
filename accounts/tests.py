from django.test import TestCase
from django.urls import reverse

from .models import Role, User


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
