from django.db import migrations


def remove_inactive_records(apps, schema_editor):
    Student = apps.get_model("students", "Student")
    Student.objects.using(schema_editor.connection.alias).filter(expelled_at__isnull=False).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("students", "0002_student_expelled_at"),
        ("subgroups", "0001_initial"),
    ]
    operations = [
        migrations.RunPython(remove_inactive_records),
        migrations.RemoveField(model_name="student", name="expelled_at"),
    ]
