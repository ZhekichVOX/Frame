from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
import pytest

from groups.models import Group
from students.models import Student
from subgroups.models import Membership, Subgroup


def test_import_preserves_ids_and_memberships(client, tmp_path):
    membership = Membership.objects.select_related("subgroup", "student").get(student_id=1)
    assert membership.subgroup.number == 1
    assert membership.student.group_id == membership.subgroup.group_id
    before = Student.objects.count()
    with pytest.raises(CommandError, match="пустой"):
        call_command("import_pr7", tmp_path / "source.sqlite3")
    assert Student.objects.count() == before


def test_search_pagination_and_filter(client):
    group = Group.objects.get(pk=1)
    Student.objects.bulk_create(
        Student(name=f"Дополнительный {index}", group=group) for index in range(12)
    )
    response = client.get("/students/", {"q": "дОпОлНиТеЛьНыЙ", "status": "unassigned", "page": 2})
    assert response.status_code == 200
    assert response.context["total"] == 12
    assert response.context["number_offset"] == 10
    assert len(response.context["items"]) == 2


def test_member_cannot_join_another_group(client):
    other = Group.objects.get(pk=2)
    outsider = Student.objects.create(name="Другой студент", group=other)
    subgroup = Subgroup.objects.get(pk=1)
    with pytest.raises(ValidationError, match="той же группе"):
        Membership(student=outsider, subgroup=subgroup).full_clean()


def test_split_group_keeps_balanced_sizes_and_prevents_duplicates(client):
    group = Group.objects.get(pk=2)
    Student.objects.bulk_create(
        Student(name=f"Студент новой группы {index}", group=group) for index in range(5)
    )
    call_command("split_group", group.pk, 3)
    assert [subgroup.size for subgroup in group.subgroups.order_by("number")] == [3, 2]
    with pytest.raises(CommandError, match="уже сформированы"):
        call_command("split_group", group.pk, 3)
    assert Membership.objects.filter(subgroup__group=group).count() == 5
