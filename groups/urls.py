from django.urls import path

from . import views

app_name = "groups"

urlpatterns = [
    path("", views.groups, name="list"),
    path("new/", views.group_form, name="add"),
    path("<int:group_id>/edit/", views.group_form, name="edit"),
    path("<int:group_id>/delete/", views.group_delete, name="delete"),
    path("<int:group_id>/", views.group_detail, name="detail"),
    path("<int:group_id>/composition/", views.composition, name="composition"),
]
