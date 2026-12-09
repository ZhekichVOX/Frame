from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from urllib.parse import urlencode

import roster
from homepage.roles import role_context
from students.models import Student
from subgroups.assignments import assign_students, create_subgroup
from subgroups.models import Membership

from .forms import AddStudentForm, AssignmentForm, GroupForm
from .models import Group


def groups(request):
    raw = request.GET.get("course", "")
    course = int(raw) if raw in ("1", "2", "3", "4", "5", "6") else None
    minimum = 1 if request.GET.get("with_students") == "1" else 0
    items = roster.group_items(
        course, request.GET.get("q", "").strip()[:100], minimum, request.GET.get("sort", ""),
    )
    return render(request, "groups/group_list.html", {"items": items})


def group_detail(request, group_id):
    context = roster.group_detail(group_id)
    return render(request, "groups/group_detail.html", context,
                  status=200 if context["group"] is not None else 404)


@require_http_methods(["GET", "POST"])
def composition(request, group_id):
    if not role_context(request)["can_edit_composition"]:
        raise PermissionDenied
    group = get_object_or_404(Group, pk=group_id)
    action = request.POST.get("action")
    if action == "add_subgroup":
        require_teacher_permission(request, "subgroups.add_subgroup")
        try:
            subgroup = create_subgroup(group)
        except IntegrityError:
            messages.error(request, "Подгруппу не удалось создать. Попробуйте ещё раз.")
        else:
            messages.success(request, f"Создана подгруппа {subgroup.number}.")
        location = reverse("groups:composition", kwargs={"group_id": group.pk})
        opened = request.POST.get("open_student", "")
        if opened.isascii() and opened.isdecimal() and len(opened) <= 18:
            location += "?" + urlencode({"open_student": opened})
        return redirect(location)
    add_form = AddStudentForm(request.POST if action == "add" else None)
    assignment_form = AssignmentForm(group, request.POST if action == "assign" else None)
    if action == "add" and add_form.is_valid():
        try:
            with transaction.atomic():
                Student.objects.create(group=group, name=add_form.cleaned_data["name"])
        except IntegrityError:
            add_form.add_error("name", "Студент с таким именем уже есть в группе.")
        else:
            messages.success(request, "Студент добавлен в группу.")
            return redirect("groups:composition", group_id=group.pk)
    if action == "assign" and assignment_form.is_valid():
        student = assignment_form.cleaned_data["student"]
        subgroup = assignment_form.cleaned_data["subgroup"]
        if subgroup is None:
            Membership.objects.filter(student=student).delete()
        else:
            try:
                transfers, token = assign_students(
                    subgroup, [student.pk], request.POST.get("confirmation", ""),
                )
            except (ValueError, IntegrityError):
                assignment_form.add_error(None, "Назначение не сохранено. Проверьте состав группы.")
            else:
                if transfers:
                    return render(request, "groups/composition.html", {
                        "group": group, "student": student, "transfers": transfers,
                        "target": subgroup, "token": token, "from_composition": True,
                    })
        if not assignment_form.errors:
            messages.success(request, "Назначение подгруппы сохранено.")
            return redirect("groups:composition", group_id=group.pk)
    return render(request, "groups/composition.html", {
        "group": group, "add_form": add_form,
        "assignment_errors": assignment_form.errors,
        "students": roster.students_query(group_id=group.pk, sort="name"),
        "subgroups": group.subgroups.order_by("number"),
    })


def require_teacher_permission(request, permission):
    if not role_context(request)["teacher_mode"] or not request.user.has_perm(permission):
        raise PermissionDenied


@require_http_methods(["GET", "POST"])
def group_form(request, group_id=None):
    permission = "groups.change_group" if group_id is not None else "groups.add_group"
    require_teacher_permission(request, permission)
    group = get_object_or_404(Group, pk=group_id) if group_id is not None else None
    form = GroupForm(request.POST if request.method == "POST" else None, instance=group)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                saved = form.save()
        except IntegrityError:
            form.add_error("name", "Группа с таким названием уже есть.")
        else:
            return redirect("groups:detail", group_id=saved.pk)
    return render(request, "groups/group_form.html", {
        "form": form,
        "heading": "Редактировать группу" if group else "Добавить группу",
        "cancel_url": reverse("groups:detail", args=[group.pk]) if group else reverse("groups:list"),
    })


@require_http_methods(["GET", "POST"])
def group_delete(request, group_id):
    require_teacher_permission(request, "groups.delete_group")
    group = get_object_or_404(Group, pk=group_id)
    blocked = group.students.exists() or group.subgroups.exists()
    if request.method == "POST" and not blocked:
        try:
            group.delete()
        except ProtectedError:
            blocked = True
        else:
            return redirect("groups:list")
    return render(request, "groups/group_delete.html", {
        "group": group, "blocked": blocked,
    }, status=409 if blocked and request.method == "POST" else 200)
