"""QuerySets used by Frame's catalogues, detail pages and dashboard."""
from django.db.models import Count, Exists, Func, OuterRef, Prefetch, Q

from groups.models import Group
from students.models import Student
from subgroups.models import Subgroup


class CaseFold(Func):
    function = "FRAME_FOLD"


def group_items(course=None, query="", minimum=0, sort="course"):
    groups = Group.objects.annotate(
        students_count=Count("students", filter=Q(students__expelled_at__isnull=True)),
        is_split=Exists(Subgroup.objects.filter(group_id=OuterRef("pk"))),
    )
    if course is not None:
        groups = groups.filter(course=course)
    if query:
        groups = groups.annotate(search_name=CaseFold("name")).filter(search_name__contains=query.casefold())
    if minimum:
        groups = groups.filter(students_count__gte=minimum)
    if sort == "name":
        groups = groups.order_by("name", "id")
    else:
        groups = groups.order_by("course", "name", "id")
    return [
        {"group": group, "students_count": group.students_count, "is_split": group.is_split}
        for group in groups
    ]


def group_detail(pk):
    group = Group.objects.filter(pk=pk).first()
    if group is None:
        return dict(group=None, students=[], subgroups=[], is_split=False)
    subgroups = list(subgroup_items(group_id=pk))
    students = group.students.filter(expelled_at__isnull=True).order_by("name", "id")
    return dict(group=group, students=students, subgroups=subgroups, is_split=bool(subgroups))


def students_query(group_id=None, query="", subgroup_status="", sort="group", enrollment="active"):
    students = Student.objects.select_related("group", "membership__subgroup")
    if enrollment != "all":
        students = students.filter(expelled_at__isnull=enrollment != "expelled")
    if group_id is not None:
        students = students.filter(group_id=group_id)
    if query:
        students = students.annotate(
            search_name=CaseFold("name"), search_group=CaseFold("group__name"),
        ).filter(Q(search_name__contains=query.casefold()) | Q(search_group__contains=query.casefold()))
    if subgroup_status == "assigned":
        students = students.exclude(membership__isnull=True)
    elif subgroup_status == "unassigned":
        students = students.filter(membership__isnull=True)
    if sort == "name":
        return students.order_by("name", "id")
    return students.order_by("group__course", "group__name", "name", "id")


def student_item(student):
    membership = getattr(student, "membership", None)
    return dict(student=student, subgroup=membership.subgroup if membership else None)


def student_detail(pk, include_expelled=False):
    enrollment = "all" if include_expelled else "active"
    student = students_query(enrollment=enrollment).filter(pk=pk).first()
    return student_item(student) if student is not None else None


def subgroup_items(group_id=None):
    subgroups = Subgroup.objects.select_related("group").annotate(member_count=Count("members"))
    if group_id is not None:
        subgroups = subgroups.filter(group_id=group_id)
    return subgroups.order_by("group__name", "number", "id")


def subgroup_detail(pk):
    return subgroup_items().prefetch_related(
        Prefetch("members", queryset=Student.objects.order_by("name", "id"))
    ).filter(pk=pk).first()


def dashboard():
    counts = Group.objects.aggregate(
        groups_count=Count("pk", distinct=True),
        students_count=Count("students", distinct=True, filter=Q(students__expelled_at__isnull=True)),
        subgroups_count=Count("subgroups", distinct=True),
    )
    courses = Group.objects.values("course").annotate(groups=Count("pk", distinct=True),
                                                       students=Count("students", filter=Q(students__expelled_at__isnull=True))).order_by("course")
    sizes = {}
    for subgroup in subgroup_items():
        sizes.setdefault(subgroup.group.name, []).append(subgroup.member_count)
    return dict(
        **counts,
        courses=courses,
        sizes=[dict(name=name, smallest=min(values), largest=max(values)) for name, values in sizes.items()],
    )
