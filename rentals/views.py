from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from accounts.decorators import get_role, role_required
from .forms import PropertyForm, RoomForm
from .models import Property, Room


@login_required
def property_list(request):
    role = get_role(request.user)
    if role not in {"Landlord", "Caretaker", "Tenant"}:
        messages.error(request, "Your account does not have access to rental listings.")
        return redirect("dashboard")

    can_manage = role == "Landlord"
    rooms = Room.objects.select_related("property")
    properties = Property.objects.select_related("owner")
    if can_manage:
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
def property_detail(request, property_id):
    role = get_role(request.user)
    if role not in {"Landlord", "Caretaker", "Tenant"}:
        messages.error(request, "Your account does not have access to rental listings.")
        return redirect("dashboard")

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
def property_create(request):
    form = PropertyForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        property_obj = form.save(commit=False)
        property_obj.owner = request.user
        property_obj.save()
        messages.success(request, "Property created.")
        return redirect("rentals:property_detail", property_id=property_obj.pk)
    return render(
        request,
        "rentals/property_form.html",
        {"form": form, "title": "Add property"},
    )


@role_required("Landlord")
def property_update(request, property_id):
    property_obj = get_object_or_404(
        Property,
        pk=property_id,
        owner=request.user,
    )
    form = PropertyForm(request.POST or None, instance=property_obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Property updated.")
        return redirect("rentals:property_detail", property_id=property_obj.pk)
    return render(
        request,
        "rentals/property_form.html",
        {"form": form, "title": "Edit property", "property": property_obj},
    )


@role_required("Landlord")
def property_delete(request, property_id):
    property_obj = get_object_or_404(
        Property,
        pk=property_id,
        owner=request.user,
    )
    if request.method == "POST":
        property_obj.delete()
        messages.success(request, "Property and its rooms were deleted.")
        return redirect("rentals:property_list")
    return render(
        request,
        "rentals/confirm_delete.html",
        {
            "item_name": property_obj.name,
            "title": "Delete property",
            "cancel_url": reverse(
                "rentals:property_detail",
                kwargs={"property_id": property_obj.pk},
            ),
        },
    )


@role_required("Landlord")
def room_create(request, property_id):
    property_obj = get_object_or_404(
        Property,
        pk=property_id,
        owner=request.user,
    )
    form = RoomForm(
        request.POST or None,
        property_obj=property_obj,
    )
    if request.method == "POST" and form.is_valid():
        room = form.save(commit=False)
        room.property = property_obj
        room.created_by = request.user
        room.save()
        messages.success(request, "Room added.")
        return redirect("rentals:property_detail", property_id=property_obj.pk)
    return render(
        request,
        "rentals/room_form.html",
        {"form": form, "property": property_obj, "title": "Add room"},
    )


@role_required("Landlord")
def room_update(request, property_id, room_id):
    property_obj = get_object_or_404(
        Property,
        pk=property_id,
        owner=request.user,
    )
    room = get_object_or_404(Room, pk=room_id, property=property_obj)
    form = RoomForm(
        request.POST or None,
        property_obj=property_obj,
        instance=room,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Room updated.")
        return redirect("rentals:property_detail", property_id=property_obj.pk)
    return render(
        request,
        "rentals/room_form.html",
        {"form": form, "property": property_obj, "room": room, "title": "Edit room"},
    )


@role_required("Landlord")
def room_delete(request, property_id, room_id):
    property_obj = get_object_or_404(
        Property,
        pk=property_id,
        owner=request.user,
    )
    room = get_object_or_404(Room, pk=room_id, property=property_obj)
    if request.method == "POST":
        room.delete()
        messages.success(request, "Room deleted.")
        return redirect("rentals:property_detail", property_id=property_obj.pk)
    return render(
        request,
        "rentals/confirm_delete.html",
        {
            "item_name": f"Room {room.room_number} at {property_obj.name}",
            "title": "Delete room",
            "cancel_url": reverse(
                "rentals:property_detail",
                kwargs={"property_id": property_obj.pk},
            ),
        },
    )
