from django.urls import path

from . import views

app_name = "students"

urlpatterns = [
    path("", views.students, name="list"),
    path("<int:student_id>/", views.student_detail, name="detail"),
    path("<int:student_id>/assign/", views.student_assign, name="assign"),
    path("<int:student_id>/expel/", views.student_action, {"action": "expel"}, name="expel"),
    path("<int:student_id>/delete/", views.student_action, {"action": "delete"}, name="delete"),
]
