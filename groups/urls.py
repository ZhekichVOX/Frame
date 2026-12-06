from django.urls import path

from . import views

app_name = "groups"

urlpatterns = [
    path("", views.groups, name="list"),
    path("<int:group_id>/", views.group_detail, name="detail"),
    path("<int:group_id>/composition/", views.composition, name="composition"),
]
