from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

# With DEBUG=False Django automatically renders the custom pages in templates/:
# 400.html, 403.html, 403_csrf.html (CSRF failures), 404.html and 500.html.
# No traceback or debug page is ever shown to the user.

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("rentals/", include("rentals.urls")),
    # Uploaded profile photos. Django's static() helper does nothing when DEBUG=False,
    # so serve /media/ explicitly. Render's free disk is ephemeral: uploads reset on redeploy.
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]




# PD4: serves uploaded media explicitly because DEBUG=False in production