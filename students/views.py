from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

import roster
from homepage.roles import role_context
from subgroups.assignments import assign_students, create_subgroup
from subgroups.models import Membership

from .models import Student


def students(request):
    params = request.GET
    raw = params.get("group", "")
    group_id = int(raw) if len(raw) <= 9 and raw.isascii() and raw.isdecimal() else None
    enrollment = (
        "expelled" if role_context(request)["teacher_mode"] and params.get("enrollment") == "expelled"
        else "active"
    )
    rows = roster.students_query(
        group_id, params.get("q", "").strip()[:100], params.get("status", ""),
        params.get("sort", ""), enrollment,
    )
    page = Paginator(rows, 10).get_page(params.get("page"))
    query = params.copy()
    query.pop("page", None)
    return render(request, "students/student_list.html", {
        "items": [roster.student_item(student) for student in page],
        "page": page, "total": page.paginator.count, "number_offset": page.start_index() - 1,
        "filters": query.urlencode(), "enrollment": enrollment,
    })


def student_detail(request, student_id):
    item = roster.student_detail(student_id, include_expelled=role_context(request)["teacher_mode"])
    context = item or {"student": None, "subgroup": None}
    return render(request, "students/student_detail.html", context, status=200 if item else 404)


@require_http_methods(["GET", "POST"])
def student_action(request, student_id, action):
    permission = "students.change_student" if action == "expel" else "students.delete_student"
    if not role_context(request)["teacher_mode"] or not request.user.has_perm(permission):
        raise PermissionDenied
    if request.method == "POST":
        with transaction.atomic():
            student = get_object_or_404(Student.objects.select_for_update(), pk=student_id)
            if action == "expel":
                if student.expelled_at is None:
                    student.expelled_at = timezone.now()
                    student.save(update_fields=["expelled_at"])
                    Membership.objects.filter(student_id=student.pk).delete()
                messages.success(request, "Студент отчислен.")
                return redirect("students:detail", student_id=student_id)
            student.delete()
        messages.success(request, "Запись студента удалена.")
        return redirect("students:list")
    student = get_object_or_404(Student, pk=student_id)
    return render(request, "students/student_action.html", {"student": student, "action": action})


@require_http_methods(["GET", "POST"])
def student_assign(request, student_id):
    if not role_context(request)["can_assign_subgroups"]:
        raise PermissionDenied
    student = get_object_or_404(
        Student.objects.select_related("group", "membership__subgroup"),
        pk=student_id, expelled_at__isnull=True,
    )
    subgroups = student.group.subgroups.order_by("number")
    context = {"student": student, "subgroups": subgroups}
    if request.method == "POST":
        if request.POST.get("action") == "create":
            if not request.user.has_perm("subgroups.add_subgroup"):
                raise PermissionDenied
            try:
                create_subgroup(student.group)
            except IntegrityError:
                context["error"] = "Не удалось создать подгруппу. Попробуйте ещё раз."
            else:
                return redirect("students:assign", student_id=student.pk)
        else:
            raw = request.POST.get("subgroup", "")
            subgroup = subgroups.filter(pk=int(raw)).first() if raw.isascii() and raw.isdecimal() and len(raw) <= 18 else None
            if subgroup is None:
                context["error"] = "Выберите подгруппу этого студента."
            else:
                try:
                    transfers, token = assign_students(
                        subgroup, [student.pk], request.POST.get("confirmation", ""),
                    )
                except (ValueError, IntegrityError):
                    context["error"] = "Назначение не сохранено. Проверьте состав группы."
                else:
                    if not transfers:
                        messages.success(request, "Подгруппа назначена.")
                        return redirect("students:detail", student_id=student.pk)
                    context.update(transfers=transfers, token=token, target=subgroup)
    return render(request, "students/student_assign.html", context)
