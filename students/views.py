from django.core.paginator import Paginator
from django.shortcuts import render

import roster


def students(request):
    params = request.GET
    raw = params.get("group", "")
    group_id = int(raw) if len(raw) <= 9 and raw.isascii() and raw.isdecimal() else None
    rows = roster.students_query(
        group_id, params.get("q", "").strip()[:100], params.get("status", ""), params.get("sort", ""),
    )
    page = Paginator(rows, 10).get_page(params.get("page"))
    query = params.copy()
    query.pop("page", None)
    return render(request, "students/student_list.html", {
        "items": [roster.student_item(student) for student in page],
        "page": page, "total": page.paginator.count, "number_offset": page.start_index() - 1,
        "filters": query.urlencode(),
    })


def student_detail(request, student_id):
    item = roster.student_detail(student_id)
    context = item or {"student": None, "subgroup": None}
    return render(request, "students/student_detail.html", context, status=200 if item else 404)

