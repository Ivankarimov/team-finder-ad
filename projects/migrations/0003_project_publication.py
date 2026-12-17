from django.db import migrations, models


def convert_statuses(apps, schema_editor):
    projects = apps.get_model("projects", "Project").objects.using(schema_editor.connection.alias)
    if projects.exclude(status__in=("DRAFT", "OPEN", "CLOSED")).exists():
        raise ValueError("Неизвестный статус проекта")
    memberships = apps.get_model("projects", "ProjectMembership").objects.using(
        schema_editor.connection.alias
    )
    if memberships.exclude(
        role__in=("BACKEND", "FRONTEND", "ML_ENGINEER", "DATA_ANALYST", "DESIGNER", "OTHER"),
        status__in=("PENDING", "ACCEPTED", "REJECTED"),
    ).exists():
        raise ValueError("Неизвестная роль или статус заявки. Проверьте данные до миграции.")
    projects.filter(status="DRAFT").update(is_draft=True, status="closed")
    projects.filter(status="OPEN").update(status="open")
    projects.filter(status="CLOSED").update(status="closed")


def restore_statuses(apps, schema_editor):
    projects = apps.get_model("projects", "Project").objects.using(schema_editor.connection.alias)
    projects.filter(status="open").update(status="OPEN")
    projects.filter(status="closed").update(status="CLOSED")
    projects.filter(is_draft=True).update(status="DRAFT")


class Migration(migrations.Migration):
    dependencies = [
        ("projects", "0002_alter_project_options_and_more"),
        ("users", "0004_skill_uniqueness"),
    ]
    operations = [
        migrations.RenameField("project", "title", "name"),
        migrations.AddField("project", "is_draft", models.BooleanField("Черновик", default=False)),
        migrations.RunPython(convert_statuses, restore_statuses),
    ]
