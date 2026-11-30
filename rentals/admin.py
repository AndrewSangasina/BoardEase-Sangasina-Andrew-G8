from django.contrib import admin

from .models import Property, Room


class RoomInline(admin.TabularInline):
    model = Room
    extra = 0


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "address", "created_at")
    list_filter = ("created_at",)
    search_fields = ("name", "address", "owner__username")
    inlines = [RoomInline]


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = (
        "room_number",
        "property",
        "rent_amount",
        "max_occupants",
        "is_available",
    )
    list_filter = ("is_available", "property")
    search_fields = ("room_number", "property__name")
