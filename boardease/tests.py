import os
from unittest import mock

from django.http import HttpResponse
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import path

from .settings import env_bool, env_list


def explode(request):
    raise RuntimeError("secret-internal-detail")


# Extra URL used only by the 500-page test below.
urlpatterns = [path("boom/", explode), path("ok/", lambda request: HttpResponse("ok"))]


class ErrorPageTests(TestCase):
    """No Django debug page or traceback may ever reach the user."""

    def test_unknown_url_shows_the_custom_404_page(self):
        response = self.client.get("/this-page-does-not-exist/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Page not found", status_code=404)
        self.assertNotContains(response, "URLconf", status_code=404)

    def test_unknown_url_for_a_logged_in_user_is_also_a_custom_404(self):
        from accounts.models import User

        user = User.objects.create_user(
            username="someone", email="someone@example.test", password="test-password"
        )
        self.client.force_login(user)

        response = self.client.get("/rentals/properties/not-a-number/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")

    @override_settings(ROOT_URLCONF="boardease.tests")
    def test_unexpected_error_shows_the_custom_500_page_without_a_traceback(self):
        client = Client(raise_request_exception=False)

        response = client.get("/boom/")

        self.assertEqual(response.status_code, 500)
        self.assertTemplateUsed(response, "500.html")
        self.assertContains(response, "Something went wrong", status_code=500)
        self.assertNotContains(response, "Traceback", status_code=500)
        self.assertNotContains(response, "RuntimeError", status_code=500)
        self.assertNotContains(response, "secret-internal-detail", status_code=500)

    def test_csrf_failure_shows_the_custom_403_page(self):
        client = Client(enforce_csrf_checks=True)

        response = client.post("/login/", {"username": "a", "password": "b"})

        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, "403_csrf.html")
        self.assertContains(response, "Request rejected", status_code=403)


class EnvironmentSettingsTests(SimpleTestCase):
    def test_debug_style_switches_are_read_from_the_environment(self):
        for value, expected in (("True", True), ("true", True), ("1", True), ("yes", True),
                                ("False", False), ("0", False), ("", False), ("nonsense", False)):
            with self.subTest(value), mock.patch.dict(os.environ, {"SOME_SWITCH": value}):
                self.assertIs(env_bool("SOME_SWITCH"), expected)

    def test_missing_switch_uses_the_safe_default(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SOME_SWITCH", None)
            self.assertIs(env_bool("SOME_SWITCH"), False)
            self.assertIs(env_bool("SOME_SWITCH", default=True), True)

    def test_lists_are_split_and_trimmed(self):
        with mock.patch.dict(os.environ, {"SOME_LIST": " a.com , b.com,, "}):
            self.assertEqual(env_list("SOME_LIST"), ["a.com", "b.com"])

    def test_tests_never_run_in_debug_mode(self):
        from django.conf import settings

        self.assertFalse(settings.DEBUG)
