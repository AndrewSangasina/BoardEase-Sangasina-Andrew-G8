from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Prefetch, ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe

from accounts.decorators import get_role, role_required
from .forms import PropertyForm, RoomForm
from .models import Property, Room

BROWSING_ROLES = {"Landlord", "Caretaker", "Tenant"}
# Create / update / delete screens: GET shows the form or the confirmation page,
# only POST changes data. Everything else (PUT, DELETE, ...) gets a 405.
FORM_METHODS = ["GET", "HEAD", "POST"]

SAVE_CONFLICT_MESSAGE = (
    "Could not save because it conflicts with an existing record. "
    "Please review the details and try again."
)
FORM_ERROR_MESSAGE = "Please correct the errors below."


def _no_rental_access(request):
    messages.error(request, "Your account does not have access to rental listings.")
    return redirect("dashboard")


@login_required
@require_safe
def property_list(request):
    role = get_role(request.user)
    if role not in BROWSING_ROLES:
        return _no_rental_access(request)

    can_manage = role == "Landlord"
    rooms = Room.objects.select_related("property")
    properties = Property.objects.select_related("owner")
    if can_manage:
        # Landlords only ever see their own properties.
        properties = properties.filter(owner=request.user)
    else:
        rooms = rooms.filter(is_available=True)
        properties = properties.filter(rooms__is_available=True).distinct()

    properties = properties.prefetch_related(
        Prefetch("rooms", queryset=rooms.order_by("room_number"))
    )
    return render(
        request,
        "rentals/property_list.html",
        {"properties": properties, "can_manage": can_manage},
    )


@login_required
@require_safe
def property_detail(request, property_id):
    role = get_role(request.user)
    if role not in BROWSING_ROLES:
        return _no_rental_access(request)

    property_queryset = Property.objects.select_related("owner")
    if role == "Landlord":
        property_queryset = property_queryset.filter(owner=request.user)
    else:
        property_queryset = property_queryset.filter(rooms__is_available=True).distinct()

    property_obj = get_object_or_404(property_queryset, pk=property_id)
    room_queryset = property_obj.rooms.order_by("room_number")
    if role != "Landlord":
        room_queryset = room_queryset.filter(is_available=True)

    return render(
        request,
        "rentals/property_detail.html",
        {
            "property": property_obj,
            "rooms": room_queryset,
            "can_manage": role == "Landlord",
        },
    )


@role_required("Landlord")
@require_http_methods(FORM_METHODS)
def property_create(request):
    is_post = request.method == "POST"
    form = PropertyForm(request.POST if is_post else None, owner=request.user)
    if is_post:
        if form.is_valid():
            try:
                with transaction.atomic():
                    property_obj = form.save(commit=False)
                    property_obj.owner = request.user
                    property_obj.save()
            except IntegrityError:
                form.add_error(None, SAVE_CONFLICT_MESSAGE)
            else:
                messages.success(request, "Property created.")
                return redirect("rentals:property_detail", property_id=property_obj.pk)
        messages.error(request, FORM_ERROR_MESSAGE)
    return render(
        request,
        "rentals/property_form.html",
        {"form": form, "title": "Add property"},
    )


@role_required("Landlord")
@require_http_methods(FORM_METHODS)
def property_update(request, property_id):
    property_obj = get_object_or_404(
        Property,
        pk=property_id,
        owner=request.user,
    )
    is_post = request.method == "POST"
    form = PropertyForm(
        request.POST if is_post else None,
        owner=request.user,
        instance=property_obj,
    )
    if is_post:
        if form.is_valid():
            try:
                with transaction.atomic():
                    form.save()
            except IntegrityError:
                form.add_error(None, SAVE_CONFLICT_MESSAGE)
            else:
                messages.success(request, "Property updated.")
                return redirect("rentals:property_detail", property_id=property_obj.pk)
        messages.error(request, FORM_ERROR_MESSAGE)
    return render(
        request,
        "rentals/property_form.html",
        {"form": form, "title": "Edit property", "property": property_obj},
    )


@role_required("Landlord")
@require_http_methods(FORM_METHODS)
def property_delete(request, property_id):
    property_obj = get_object_or_404(
        Property,
        pk=property_id,
        owner=request.user,
    )
    detail_url = reverse("rentals:property_detail", kwargs={"property_id": property_obj.pk})
    if request.method == "POST":
        try:
            with transaction.atomic():
                property_obj.delete()
        except ProtectedError:
            messages.error(
                request,
                "This property cannot be deleted because other records depend on it.",
            )
            return redirect(detail_url)
        messages.success(request, "Property and its rooms were deleted.")
        return redirect("rentals:property_list")

    room_count = property_obj.rooms.count()
    warning = ""
    if room_count:
        warning = (
            f"This will also delete {room_count} room{'s' if room_count != 1 else ''} "
            "at this property."
        )
    return render(
        request,
        "rentals/confirm_delete.html",
        {
            "item_name": property_obj.name,
            "title": "Delete property",
            "warning": warning,
            "cancel_url": detail_url,
        },
    )


@role_required("Landlord")
@require_http_methods(FORM_METHODS)
def room_create(request, property_id):
    property_obj = get_object_or_404(
        Property,
        pk=property_id,
        owner=request.user,
    )
    is_post = request.method == "POST"
    form = RoomForm(
        request.POST if is_post else None,
        property_obj=property_obj,
    )
    if is_post:
        if form.is_valid():
            try:
                with transaction.atomic():
                    room = form.save(commit=False)
                    room.property = property_obj
                    room.created_by = request.user
                    room.save()
            except IntegrityError:
                form.add_error(None, SAVE_CONFLICT_MESSAGE)
            else:
                messages.success(request, "Room added.")
                return redirect("rentals:property_detail", property_id=property_obj.pk)
        messages.error(request, FORM_ERROR_MESSAGE)
    return render(
        request,
        "rentals/room_form.html",
        {"form": form, "property": property_obj, "title": "Add room"},
    )


@role_required("Landlord")
@require_http_methods(FORM_METHODS)
def room_update(request, property_id, room_id):
    property_obj = get_object_or_404(
        Property,
        pk=property_id,
        owner=request.user,
    )
    # The room must belong to THIS property, which in turn must belong to this landlord.
    room = get_object_or_404(Room, pk=room_id, property=property_obj)
    is_post = request.method == "POST"
    form = RoomForm(
        request.POST if is_post else None,
        property_obj=property_obj,
        instance=room,
    )
    if is_post:
        if form.is_valid():
            try:
                with transaction.atomic():
                    form.save()
            except IntegrityError:
                form.add_error(None, SAVE_CONFLICT_MESSAGE)
            else:
                messages.success(request, "Room updated.")
                return redirect("rentals:property_detail", property_id=property_obj.pk)
        messages.error(request, FORM_ERROR_MESSAGE)
    return render(
        request,
        "rentals/room_form.html",
        {"form": form, "property": property_obj, "room": room, "title": "Edit room"},
    )


@role_required("Landlord")
@require_http_methods(FORM_METHODS)
def room_delete(request, property_id, room_id):
    property_obj = get_object_or_404(
        Property,
        pk=property_id,
        owner=request.user,
    )
    room = get_object_or_404(Room, pk=room_id, property=property_obj)
    detail_url = reverse("rentals:property_detail", kwargs={"property_id": property_obj.pk})
    if request.method == "POST":
        try:
            with transaction.atomic():
                room.delete()
        except ProtectedError:
            messages.error(
                request,
                "This room cannot be deleted because other records depend on it.",
            )
            return redirect(detail_url)
        messages.success(request, "Room deleted.")
        return redirect(detail_url)
    return render(
        request,
        "rentals/confirm_delete.html",
        {
            "item_name": f"Room {room.room_number} at {property_obj.name}",
            "title": "Delete room",
            "warning": "",
            "cancel_url": detail_url,
        },
    )
