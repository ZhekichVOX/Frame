"""Маршрутизация верхнего уровня: адреса распределяются по приложениям."""
from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import include, path

from homepage.roles import TeacherLoginView, switch_role

urlpatterns = [
    path("admin/", admin.site.urls),
    path("mode/", switch_role, name="switch_role"),
    path("teacher/login/", TeacherLoginView.as_view(), name="teacher_login"),
    path("teacher/logout/", LogoutView.as_view(next_page="homepage:index"), name="teacher_logout"),
    path("", include("homepage.urls")),
    path("groups/", include("groups.urls")),
    path("students/", include("students.urls")),
    path("subgroups/", include("subgroups.urls")),
]

# Читается только отсюда и действует для всех приложений сразу.
handler404 = "homepage.views.page_not_found"
