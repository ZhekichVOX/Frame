from django.shortcuts import render

import roster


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

