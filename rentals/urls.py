from django.urls import path

from . import views

app_name = "rentals"

urlpatterns = [
    path("properties/", views.property_list, name="property_list"),
    path("properties/new/", views.property_create, name="property_create"),
    path(
        "properties/<int:property_id>/",
        views.property_detail,
        name="property_detail",
    ),
    path(
        "properties/<int:property_id>/edit/",
        views.property_update,
        name="property_update",
    ),
    path(
        "properties/<int:property_id>/delete/",
        views.property_delete,
        name="property_delete",
    ),
    path(
        "properties/<int:property_id>/rooms/new/",
        views.room_create,
        name="room_create",
    ),
    path(
        "properties/<int:property_id>/rooms/<int:room_id>/edit/",
        views.room_update,
        name="room_update",
    ),
    path(
        "properties/<int:property_id>/rooms/<int:room_id>/delete/",
        views.room_delete,
        name="room_delete",
    ),
]
