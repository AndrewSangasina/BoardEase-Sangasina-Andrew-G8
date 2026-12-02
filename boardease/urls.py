from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

# With DEBUG=False Django automatically renders the custom pages in templates/:
# 400.html, 403.html, 403_csrf.html (CSRF failures), 404.html and 500.html.
# No traceback or debug page is ever shown to the user.

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("rentals/", include("rentals.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
