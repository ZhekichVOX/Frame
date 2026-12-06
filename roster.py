"""Data functions used by the pages. PR7 implementation calls sqlite3."""
from types import SimpleNamespace

import roster_sql as sql
from models import Group, Student


def group_items(course=None, query="", minimum=0):
    return [
        {"group": Group.from_data(row), "students_count": row["students_count"],
         "is_split": row["subgroup_count"] > 0}
        for row in sql.group_data(course, query, minimum)
    ]


def group_detail(pk):
    group = sql.group_detail(pk)
    if group is None:
        return dict(group=None, students=[], subgroups=[], is_split=False)
    subgroups = subgroup_items(group_id=pk)
    students = [item["student"] for item in student_items(group_id=pk)]
    return dict(group=group, students=students, subgroups=subgroups, is_split=bool(subgroups))


def related_group(row):
    return Group(row["group_id"], row["group_name"], row["course"])


def student_items(group_id=None, query="", student_id=None):
    result = []
    for row in sql.student_data(group_id, query, student_id):
        group = related_group(row)
        subgroup = (
            SimpleNamespace(id=row["subgroup_id"], group=group, number=row["number"])
            if row["subgroup_id"] is not None else None
        )
        result.append(dict(student=Student(row["id"], row["name"], group), subgroup=subgroup))
    return result


def subgroup_items(group_id=None, subgroup_id=None):
    return [
        SimpleNamespace(id=row["id"], number=row["number"], group=related_group(row), size=row["size"])
        for row in sql.subgroup_data(group_id, subgroup_id)
    ]


def subgroup_detail(pk):
    items = subgroup_items(subgroup_id=pk)
    if not items:
        return None
    item = items[0]
    item.students = [Student(row["id"], row["name"], item.group) for row in sql.members(pk)]
    return item


def dashboard():
    counts = sql.totals()
    return dict(
        groups_count=counts["groups"], students_count=counts["students"], subgroups_count=counts["subgroups"],
        courses=[dict(row) for row in sql.by_course()],
        sizes=[dict(row) for row in sql.subgroup_sizes()],
    )

