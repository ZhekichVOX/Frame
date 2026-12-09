from django.core import signing
from django.db import transaction
from django.db.models import Max

from groups.models import Group
from students.models import Student
from .models import Membership, Subgroup


@transaction.atomic
def create_subgroup(group):
    locked = Group.objects.select_for_update().get(pk=group.pk)
    last = locked.subgroups.aggregate(last=Max("number"))["last"] or 0
    return Subgroup.objects.create(group=locked, number=last + 1)


@transaction.atomic
def assign_students(subgroup, student_ids, confirmation=""):
    locked = Subgroup.objects.select_for_update().get(pk=subgroup.pk)
    students = list(Student.objects.select_for_update().filter(
        pk__in=student_ids, group_id=locked.group_id, expelled_at__isnull=True,
    ).order_by("pk"))
    if len(students) != len(student_ids):
        raise ValueError("Можно назначать только действующих студентов этой группы.")
    memberships = {
        row.student_id: row for row in Membership.objects.select_for_update()
        .filter(student_id__in=student_ids).select_related("subgroup")
    }
    transfers = [
        (student, memberships[student.pk].subgroup)
        for student in students
        if student.pk in memberships and memberships[student.pk].subgroup_id != locked.pk
    ]
    state = [locked.pk, [[student.pk, old.pk] for student, old in transfers], sorted(student_ids)]
    if transfers:
        try:
            confirmed = signing.loads(confirmation, salt="frame.subgroups.transfer", max_age=600)
        except signing.BadSignature:
            confirmed = None
        if confirmed != state:
            return transfers, signing.dumps(state, salt="frame.subgroups.transfer")
    for student in students:
        Membership.objects.update_or_create(student=student, defaults={"subgroup": locked})
    return [], ""
