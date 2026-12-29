import unittest

import pytest
from django.core.management import call_command
from django.db import NotSupportedError, connections
from django.test import TestCase
from django.test.utils import setup_databases, teardown_databases

from tests.api import TaskHandler
from tests.models import Task


class Router:
    pass


def test_makemigrations_with_router(settings, capsys):
    # Django checks the migrations of all connections only if there is a router.
    settings.DATABASE_ROUTERS = [Router()]
    call_command("makemigrations", "auth", check=True, dry_run=True)
    assert "No changes detected" in capsys.readouterr().out


def test_sql_is_not_supported():
    with connections["router"].cursor() as cursor, pytest.raises(NotSupportedError):
        cursor.execute("SELECT 1")


def test_testcase_with_api_connection():
    class ApiTestCase(TestCase):
        databases = {"default", "router"}

        def test_api(self):
            self.assertEqual(Task.objects.get(pk=1).title, "a")

    TaskHandler.rows = {1: {"id": 1, "title": "a", "userId": 1, "labels": []}}
    config = setup_databases(verbosity=0, interactive=False, aliases={"default", "router"})
    try:
        result = unittest.TestResult()
        unittest.defaultTestLoader.loadTestsFromTestCase(ApiTestCase).run(result)
    finally:
        teardown_databases(config, verbosity=0)
    assert result.testsRun == 1
    assert result.wasSuccessful(), result.errors + result.failures
