from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from groups.models import Group
from models.subgroups import calc_subgroups_count, get_student_subgroup, get_validation_error
from ...models import Membership, Subgroup


class Command(BaseCommand):
    help = "Формирует равные подгруппы из состава учебной группы."

    def add_arguments(self, parser):
        parser.add_argument("group_id", type=int)
        parser.add_argument("capacity", type=int)

    def handle(self, *args, **options):
        try:
            groups = self.split(options["group_id"], options["capacity"])
        except Group.DoesNotExist as error:
            raise CommandError("Учебная группа не найдена.") from error
        except IntegrityError as error:
            raise CommandError("Состав изменился. Проверьте подгруппы и повторите команду.") from error
        self.stdout.write(self.style.SUCCESS(f"Сформировано подгрупп: {len(groups)}."))

    @transaction.atomic
    def split(self, group_id, capacity):
        group = Group.objects.select_for_update().get(pk=group_id)
        if group.subgroups.exists():
            raise CommandError("Подгруппы уже сформированы.")
        students = list(group.students.filter(expelled_at__isnull=True))
        students.sort(key=lambda student: (student.name.casefold(), student.pk))
        error = get_validation_error(len(students), capacity)
        if error:
            raise CommandError(error)
        count = calc_subgroups_count(len(students), capacity)
        subgroups = Subgroup.objects.bulk_create(
            Subgroup(group=group, number=number) for number in range(1, count + 1)
        )
        Membership.objects.bulk_create(
            Membership(
                student=student,
                subgroup=subgroups[get_student_subgroup(index, len(students), count) - 1],
            )
            for index, student in enumerate(students, start=1)
        )
        return subgroups
