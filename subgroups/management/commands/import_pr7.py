from contextlib import closing
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from groups.models import Group
from roster_sql import DATABASE, connect
from students.models import Student
from subgroups.models import Membership, Subgroup


class Command(BaseCommand):
    help = "Переносит базу ПР7 в чистую базу Django с сохранением идентификаторов."

    def add_arguments(self, parser):
        parser.add_argument("source", type=Path, nargs="?", default=DATABASE)

    def handle(self, *args, **options):
        source = options["source"]
        if not source.is_file():
            raise CommandError("База ПР7 не найдена. Запустите python roster_sql.py.")
        with closing(connect(source)) as conn:
            groups = list(conn.execute("SELECT id,name,course FROM roster_group"))
            students = list(conn.execute("SELECT id,name,group_id FROM roster_student"))
            subgroups = list(conn.execute("SELECT id,number,group_id FROM roster_subgroup"))
            members = list(conn.execute("SELECT student_id,subgroup_id FROM roster_membership"))
        student_groups = {row["id"]: row["group_id"] for row in students}
        subgroup_groups = {row["id"]: row["group_id"] for row in subgroups}
        for row in members:
            if (row["student_id"] not in student_groups or row["subgroup_id"] not in subgroup_groups or
                    student_groups[row["student_id"]] != subgroup_groups[row["subgroup_id"]]):
                raise CommandError("Студент и подгруппа должны относиться к одной учебной группе.")
        try:
            self.move(groups, students, subgroups, members)
        except IntegrityError as error:
            raise CommandError(f"Импорт отменён: {error}") from error
        self.stdout.write(self.style.SUCCESS(
            f"Группы: {len(groups)}; студенты: {len(students)}; подгруппы: {len(subgroups)}; "
            f"участия: {len(members)}."
        ))

    @transaction.atomic
    def move(self, groups, students, subgroups, members):
        if Group.objects.exists() or Student.objects.exists() or Subgroup.objects.exists():
            raise CommandError("Импорт рассчитан на пустой список групп, студентов и подгрупп.")
        Group.objects.bulk_create(Group(**dict(row)) for row in groups)
        Student.objects.bulk_create(Student(**dict(row)) for row in students)
        Subgroup.objects.bulk_create(Subgroup(**dict(row)) for row in subgroups)
        Membership.objects.bulk_create(Membership(**dict(row)) for row in members)

