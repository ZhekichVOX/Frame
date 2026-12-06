from django.shortcuts import render

import roster


def students(request):
    raw = request.GET.get("group", "")
    group_id = int(raw) if len(raw) <= 9 and raw.isascii() and raw.isdecimal() else None
    items = roster.student_items(group_id, request.GET.get("q", "").strip()[:100])
    return render(request, "students/student_list.html", {"items": items})


def student_detail(request, student_id):
    items = roster.student_items(student_id=student_id)
    context = items[0] if items else {"student": None, "subgroup": None}
    return render(request, "students/student_detail.html", context, status=200 if items else 404)

