from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class Subgroup(models.Model):
    group = models.ForeignKey("groups.Group", on_delete=models.PROTECT, related_name="subgroups")
    number = models.PositiveIntegerField()
    members = models.ManyToManyField(
        "students.Student", through="Membership", related_name="subgroups",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["group", "number"], name="number_per_group"),
            models.CheckConstraint(condition=Q(number__gt=0), name="subgroup_positive_number"),
        ]

    @property
    def students(self):
        return self.members.all()

    @property
    def size(self):
        if hasattr(self, "member_count"):
            return self.member_count
        return self.members.count()

    def clean(self):
        super().clean()
        if self.pk and self.members.exclude(group_id=self.group_id).exists():
            raise ValidationError({"group": "Сначала удалите участников прежней группы."})

    def __str__(self):
        return f"{self.group.name}, подгруппа {self.number}"


class Membership(models.Model):
    subgroup = models.ForeignKey(Subgroup, on_delete=models.CASCADE, related_name="memberships")
    student = models.OneToOneField("students.Student", on_delete=models.CASCADE, related_name="membership")

    def clean(self):
        super().clean()
        if self.student_id and self.student.expelled_at:
            raise ValidationError({"student": "Отчисленного студента нельзя включить в подгруппу."})
        if self.subgroup_id and self.student_id and self.subgroup.group_id != self.student.group_id:
            raise ValidationError({"student": "Студент должен учиться в той же группе."})
