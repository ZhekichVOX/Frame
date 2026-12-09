from urllib.parse import urlencode, urlsplit

from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import Resolver404, resolve, reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST


COMPOSITION_PERMISSIONS = (
    "students.add_student",
    "subgroups.add_membership",
    "subgroups.change_membership",
    "subgroups.delete_membership",
)


def role_context(request):
    teacher = request.user.is_staff and request.session.get("frame_role") == "teacher"
    on_teacher_login = (
        request.resolver_match is not None
        and request.resolver_match.view_name == "teacher_login"
    )
    destination = return_to(
        request, request.GET.get("next", "") if on_teacher_login else request.get_full_path(),
    )
    section = request.resolver_match.namespace if request.resolver_match else ""
    if on_teacher_login:
        section = resolve(urlsplit(destination).path).namespace
    return {
        "navigation_section": section,
        "teacher_mode": teacher,
        "can_assign_subgroups": teacher and request.user.has_perms(
            ("subgroups.add_membership", "subgroups.change_membership")
        ),
        "can_edit_composition": teacher and request.user.has_perms(COMPOSITION_PERMISSIONS),
        "on_teacher_login": on_teacher_login,
        "role_destination": destination,
    }


def return_to(request, value):
    if value.startswith("/") and url_has_allowed_host_and_scheme(
        value, allowed_hosts={request.get_host()}, require_https=request.is_secure(),
    ):
        try:
            target = resolve(urlsplit(value).path)
        except Resolver404:
            pass
        else:
            if target.namespace in {"homepage", "groups", "students", "subgroups"}:
                return value
    return reverse("groups:list")


@require_POST
def switch_role(request):
    destination = return_to(request, request.POST.get("next", ""))
    role = request.POST.get("role")
    if role == "teacher" and not request.user.is_staff:
        return redirect(f"{reverse('teacher_login')}?{urlencode({'next': destination})}")
    request.session["frame_role"] = "teacher" if role == "teacher" else "student"
    if role != "teacher":
        try:
            target = resolve(urlsplit(destination).path)
        except Resolver404:
            pass
        else:
            if target.view_name in {"students:expel", "students:delete"}:
                destination = reverse("students:list")
            elif target.view_name == "students:assign":
                destination = reverse("students:detail", kwargs=target.kwargs)
            elif target.view_name == "subgroups:edit":
                destination = reverse("subgroups:detail", kwargs=target.kwargs)
            elif target.view_name == "groups:add":
                destination = reverse("groups:list")
            elif target.view_name in {"groups:composition", "groups:edit", "groups:delete"}:
                destination = reverse("groups:detail", kwargs=target.kwargs)
    return redirect(destination)


class TeacherLoginView(LoginView):
    authentication_form = AdminAuthenticationForm
    template_name = "homepage/teacher_login.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        self.request.session["frame_role"] = "teacher"
        return response

    def get_redirect_url(self):
        return return_to(self.request, super().get_redirect_url())


class TeacherLogoutView(LogoutView):
    def post(self, request, *args, **kwargs):
        if not role_context(request)["teacher_mode"]:
            raise PermissionDenied
        return super().post(request, *args, **kwargs)
