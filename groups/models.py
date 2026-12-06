from django.db import models
from django.db.models import Q


class Group(models.Model):
    name = models.CharField(max_length=100, unique=True)
    course = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(course__gte=1, course__lte=6), name="group_course_1_to_6",
            ),
        ]

    @property
    def course_title(self):
        return f"{self.course} курс"

    def __str__(self):
        return self.name
