from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

import roster
from homepage.roles import role_context
from .assignments import assign_students
from .models import Subgroup


def subgroups(request):
    raw = request.GET.get("group", "")
    group_id = int(raw) if len(raw) <= 9 and raw.isascii() and raw.isdecimal() else None
    return render(request, "subgroups/subgroup_list.html", {"subgroups": roster.subgroup_items(group_id)})


def subgroup_detail(request, subgroup_id):
    subgroup = roster.subgroup_detail(subgroup_id)
    return render(request, "subgroups/subgroup_detail.html", {"subgroup": subgroup},
                  status=200 if subgroup is not None else 404)


@require_http_methods(["GET", "POST"])
def subgroup_edit(request, subgroup_id):
    if not role_context(request)["can_assign_subgroups"]:
        raise PermissionDenied
    subgroup = get_object_or_404(Subgroup.objects.select_related("group"), pk=subgroup_id)
    rows = list(roster.students_query(group_id=subgroup.group_id, sort="name"))
    selected = request.POST.getlist("students")
    context = {"subgroup": subgroup, "students": rows, "selected": selected}
    if request.method == "POST":
        ids = {str(student.pk): student.pk for student in rows}
        if not selected or any(value not in ids for value in selected):
            context["error"] = "Выберите действующих студентов этой группы."
        else:
            chosen = sorted({ids[value] for value in selected})
            try:
                transfers, token = assign_students(
                    subgroup, chosen, request.POST.get("confirmation", ""),
                )
            except (ValueError, IntegrityError):
                context["error"] = "Состав изменился. Попробуйте ещё раз."
            else:
                if not transfers:
                    return redirect("subgroups:detail", subgroup_id=subgroup.pk)
                context.update(transfers=transfers, token=token, target=subgroup)
    return render(request, "subgroups/subgroup_edit.html", context)
