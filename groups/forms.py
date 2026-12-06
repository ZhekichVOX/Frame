from django import forms

from students.models import Student
from subgroups.models import Subgroup

from .models import Group


class AddStudentForm(forms.Form):
    name = forms.CharField(label="Ф. И. О. студента", max_length=160, strip=True)


class AssignmentForm(forms.Form):
    student = forms.ModelChoiceField(label="Студент", queryset=Student.objects.none())
    subgroup = forms.ModelChoiceField(
        label="Подгруппа", queryset=Subgroup.objects.none(),
        required=False, empty_label="Без подгруппы",
    )

    def __init__(self, group, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = group.students.filter(expelled_at__isnull=True).order_by("name", "id")
        self.fields["subgroup"].queryset = group.subgroups.select_related("group").order_by("number")

class GroupForm(forms.ModelForm):
    course = forms.IntegerField(label="Курс", min_value=1, max_value=6)

    class Meta:
        model = Group
        fields = ("name", "course")
        labels = {"name": "Название группы"}
        error_messages = {"name": {"unique": "Группа с таким названием уже есть."}}
