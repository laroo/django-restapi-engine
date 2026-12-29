import pytest
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import connections, router
from django.forms import modelform_factory

from tests.api import CommentHandler, TaskHandler
from tests.models import Comment, Task


@pytest.fixture(autouse=True)
def rows(settings):
    settings.DATABASE_ROUTERS = ["django_restapi_engine.routers.APIRouter"]
    TaskHandler.rows = {pk: {"id": pk, "title": f"task {pk}", "userId": 1, "labels": []} for pk in (1, 2)}
    CommentHandler.rows = {
        1: {"id": 1, "taskId": 1, "text": "a"},
        2: {"id": 2, "taskId": 1, "text": "b"},
        3: {"id": 3, "taskId": 2, "text": "c"},
    }


def test_forward_and_reverse():
    assert Comment.objects.get(pk=3).task == Task(pk=2)
    assert [comment.text for comment in Task.objects.get(pk=1).comments.all()] == ["a", "b"]


def test_select_related_and_prefetch_related():
    comments = Comment.objects.select_related("task")
    assert [comment.task.title for comment in comments] == ["task 1", "task 1", "task 2"]
    comments = Comment.objects.prefetch_related("task")
    assert [comment.task.title for comment in comments] == ["task 1", "task 1", "task 2"]
    tasks = Task.objects.prefetch_related("comments")
    assert [len(task.comments.all()) for task in tasks] == [2, 1]


def test_form():
    form_class = modelform_factory(Comment, fields=["task", "text"])
    form = form_class({"task": 2, "text": "new"})
    assert form.is_valid(), form.errors
    assert form.save().pk == 4
    assert CommentHandler.rows[4]["taskId"] == 2
    assert form_class({"task": 99, "text": "new"}).errors == {
        "task": ["Select a valid choice. That choice is not one of the available choices."]
    }


def test_validate_foreign_key():
    with pytest.raises(ValidationError, match="with id 99"):
        Comment(task_id=99, text="x").full_clean()


def test_cascade():
    Task.objects.get(pk=1).delete()
    assert list(TaskHandler.rows) == [2]
    assert list(CommentHandler.rows) == [3]


def test_relation_with_database_model():
    task = Task.objects.get(pk=1)
    assert router.db_for_read(User, instance=task) == "default"
    task.user = User(pk=5, username="x")
    task.save()
    assert TaskHandler.rows[1]["userId"] == 5


def test_no_migrations_on_api_connection():
    assert router.allow_migrate("router", "auth") is False
    assert router.allow_migrate("default", "auth") is True
    assert connections["router"].vendor == "restapi"
