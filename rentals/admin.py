from django.contrib import admin

from .models import Property, Room


class RoomInline(admin.TabularInline):
    model = Room
    extra = 0
    readonly_fields = ("created_by",)


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "address", "created_at")
    list_filter = ("created_at",)
    search_fields = ("name", "address", "owner__username")
    inlines = [RoomInline]

    def save_formset(self, request, form, formset, change):
        # Rooms added through the admin record who created them.
        instances = formset.save(commit=False)
        for obj in formset.deleted_objects:
            obj.delete()
        for instance in instances:
            if isinstance(instance, Room) and instance.created_by_id is None:
                instance.created_by = request.user
            instance.save()
        formset.save_m2m()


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
    readonly_fields = ("created_by",)

    def save_model(self, request, obj, form, change):
        if obj.created_by_id is None:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
