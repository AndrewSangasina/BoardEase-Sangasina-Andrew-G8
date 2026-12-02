from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods

from .forms import RegisterForm, ProfileForm
from .decorators import role_required, get_role


@require_http_methods(["GET", "HEAD", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegisterForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if form.is_valid():
            try:
                with transaction.atomic():
                    form.save()
            except IntegrityError:
                # Two people registering the same username/email at the same moment.
                form.add_error(None, "That username or email was just taken. Please choose another.")
            else:
                messages.success(request, "Account created! You can now log in.")
                return redirect("login")
        messages.error(request, "Please fix the errors below.")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def dashboard(request):
    target = {
        "Landlord": "landlord_dashboard",
        "Caretaker": "caretaker_dashboard",
        "Tenant": "tenant_dashboard",
    }.get(get_role(request.user))
    if target:
        return redirect(target)
    return render(request, "accounts/no_role.html")


@role_required("Landlord")
def landlord_dashboard(request):
    return render(request, "accounts/landlord_dashboard.html")


@role_required("Caretaker")
def caretaker_dashboard(request):
    return render(request, "accounts/caretaker_dashboard.html")


@role_required("Tenant")
def tenant_dashboard(request):
    return render(request, "accounts/tenant_dashboard.html")


@login_required
def profile(request):
    # Always the logged-in user's own record. There is no user id in the URL to tamper with.
    return render(request, "accounts/profile.html")


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def profile_edit(request):
    is_post = request.method == "POST"
    form = ProfileForm(
        request.POST if is_post else None,
        request.FILES if is_post else None,
        instance=request.user,
    )
    if is_post:
        if form.is_valid():
            try:
                with transaction.atomic():
                    form.save()
            except IntegrityError:
                form.add_error("email", "This email is already in use.")
            else:
                messages.success(request, "Profile updated.")
                return redirect("profile")
        messages.error(request, "Please fix the errors below.")
    return render(request, "accounts/profile_edit.html", {"form": form})
