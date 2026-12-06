from django.shortcuts import render

import roster


def subgroups(request):
    raw = request.GET.get("group", "")
    group_id = int(raw) if len(raw) <= 9 and raw.isascii() and raw.isdecimal() else None
    return render(request, "subgroups/subgroup_list.html", {"subgroups": roster.subgroup_items(group_id)})


def subgroup_detail(request, subgroup_id):
    subgroup = roster.subgroup_detail(subgroup_id)
    return render(request, "subgroups/subgroup_detail.html", {"subgroup": subgroup},
                  status=200 if subgroup is not None else 404)

