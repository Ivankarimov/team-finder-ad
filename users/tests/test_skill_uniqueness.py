from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import IntegrityError, connection, connections, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase

from users.models import Skill


class SkillConstraintTests(TestCase):
    def test_database_rejects_duplicate_and_invalid_names(self):
        Skill.objects.create(name="Питон")
        for value in ("пИТОН", "", "  ", " Django", "Python\t"):
            with self.subTest(value=value), self.assertRaises(IntegrityError), transaction.atomic():
                Skill.objects.bulk_create([Skill(name=value)])

    def test_normalization_keeps_original_spelling(self):
        original = Skill.objects.create(name="  C++ ")
        skill, created = Skill.get_or_create_by_name(" c++ ")
        self.assertFalse(created)
        self.assertEqual(skill, original)
        self.assertEqual(skill.name, "C++")


class ConcurrentSkillTests(TransactionTestCase):
    def test_concurrent_creation(self):
        barrier = Barrier(2)

        def create(name):
            try:
                barrier.wait(timeout=10)
                skill, created = Skill.get_or_create_by_name(name)
                return skill.pk, created
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.map(create, ("Python", "PYTHON"))
        self.assertEqual(first[0], second[0])
        self.assertNotEqual(first[1], second[1])
        self.assertEqual(Skill.objects.count(), 1)


class SkillMigrationTests(TransactionTestCase):
    def test_merge_preserves_all_relationships(self):
        latest = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(latest))
        old = [
            ("users", "0003_profile_validation"),
            ("projects", "0002_alter_project_options_and_more"),
        ]
        apps = MigrationExecutor(connection).migrate(old).apps
        skills = apps.get_model("users", "Skill").objects
        users = apps.get_model("users", "User").objects
        projects = apps.get_model("projects", "Project").objects
        original = skills.create(name=" Python ")
        duplicate = skills.create(name="python")
        for i in range(2):
            user = users.create(email=f"{i}@example.org")
            project = projects.create(owner=user, title=str(i))
            user.skills.add(duplicate)
            project.required_skills.add(duplicate)
            if i:
                user.skills.add(original)
                project.required_skills.add(original)

        MigrationExecutor(connection).migrate(latest)
        self.assertEqual(skills.get().name, "Python")
        for user in users.all():
            self.assertEqual(user.skills.get().pk, original.pk)
        for project in projects.only("id"):
            self.assertEqual(project.required_skills.get().pk, original.pk)
