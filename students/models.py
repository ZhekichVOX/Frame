from django.core.exceptions import ValidationError
from django.db import models


class Student(models.Model):
    name = models.CharField(max_length=160)
    expelled_at = models.DateTimeField(null=True, blank=True, editable=False)
    group = models.ForeignKey("groups.Group", on_delete=models.PROTECT, related_name="students")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["group", "name"], name="student_name_per_group"),
        ]

    def clean(self):
        super().clean()
        membership = getattr(self, "membership", None) if self.pk else None
        if membership and membership.subgroup.group_id != self.group_id:
            raise ValidationError({"group": "Сначала удалите студента из прежней подгруппы."})

    def __str__(self):
        return self.name
