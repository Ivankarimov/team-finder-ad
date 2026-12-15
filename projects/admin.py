
from django.contrib import admin

from .models import Project, ProjectMembership


class ProjectMembershipInline(admin.TabularInline):
    model = ProjectMembership
    extra = 0
    autocomplete_fields = ("user",)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "owner",
        "status",
        "created_at",
    )

    list_filter = (
        "status",
        "created_at",
    )

    search_fields = (
        "title",
        "description",
        "owner__email",
    )

    filter_horizontal = ("required_skills",)

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    inlines = (ProjectMembershipInline,)


@admin.register(ProjectMembership)
class ProjectMembershipAdmin(admin.ModelAdmin):
    list_display = (
        "project",
        "user",
        "role",
        "status",
        "created_at",
    )

    list_filter = (
        "status",
        "role",
        "created_at",
    )

    search_fields = (
        "project__title",
        "user__email",
    )

    autocomplete_fields = (
        "project",
        "user",
    )

    readonly_fields = (
        "created_at",
    )

