from django.contrib import admin

from .models import Membership, Subgroup


@admin.register(Subgroup)
class SubgroupAdmin(admin.ModelAdmin):
    list_display = ("group", "number")
    list_select_related = ("group",)
    list_filter = ("group",)
    search_fields = ("group__name",)


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("student", "subgroup")
    list_select_related = ("student", "subgroup", "subgroup__group")
    search_fields = ("student__name", "subgroup__group__name")
