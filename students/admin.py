from django.contrib import admin

from .models import Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("name", "group")
    list_select_related = ("group",)
    list_filter = ("group__course", "group", "expelled_at")
    search_fields = ("name", "group__name")
