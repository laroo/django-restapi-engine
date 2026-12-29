from datetime import datetime, timezone

import pytest
from django.db import NotSupportedError, models
from django.db.models import F, Max, Q
from django.db.models.signals import post_delete
from django.test.utils import isolate_apps

from django_restapi_engine.models import APIModel
from django_restapi_engine.query import get_filters, get_offset_and_limit, get_ordering
from tests.api import TaskHandler
from tests.models import Note, Task, Unregistered


@pytest.fixture(autouse=True)
def rows():
    TaskHandler.rows = {
        1: {"id": 1, "title": "a", "userId": 7, "createdAt": "2026-01-02T03:04:05Z", "labels": ["x"]},
        2: {"id": 2, "title": "b", "userId": 7, "createdAt": None, "labels": []},
        3: {"id": 3, "title": "c", "userId": 8, "createdAt": None, "labels": {"k": 1}},
    }
    return TaskHandler.rows


def pks(queryset):
    return [task.pk for task in queryset]


def test_values_are_python_values():
    task = Task.objects.get(pk=1)
    assert (task.user_id, task.labels) == (7, ["x"])
    assert task.created == datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    assert Task.objects.get(pk=2).created is None


def test_filter_order_and_slice():
    assert pks(Task.objects.filter(user=7)) == [1, 2]
    assert pks(Task.objects.filter(user=7, title="b")) == [2]
    assert pks(Task.objects.filter(pk__in=[1, 3])) == [1, 3]
    assert pks(Task.objects.order_by("-user", "title")) == [3, 1, 2]
    assert pks(Task.objects.all()[1:2]) == [2]
    assert Task.objects.first() == Task(pk=1)
    assert Task.objects.last() == Task(pk=3)
    assert Task.objects.filter(user=7).count() == 2
    assert Task.objects.filter(user=9).exists() is False


def test_create_update_and_delete(rows):
    task = Task.objects.create(title="new", user_id=9, labels=["y"])
    assert task.pk == 4
    assert rows[4] == {"id": 4, "title": "new", "userId": 9, "createdAt": None, "labels": ["y"]}

    task.user_id = 10
    task.save()
    assert rows[4]["userId"] == 10

    task.refresh_from_db()
    task.delete()
    assert 4 not in rows


@pytest.mark.parametrize(
    "queryset, remaining",
    [
        (lambda: Task.objects.all(), []),
        (lambda: Task.objects.filter(user=7), [3]),
        (lambda: Task.objects.filter(pk__in=[1, 3]), [2]),
        (lambda: Task.objects.none(), [1, 2, 3]),
        (lambda: Task.objects.filter(pk__in=[]), [1, 2, 3]),
    ],
)
@pytest.mark.parametrize("with_signal", [False, True])
def test_bulk_delete(rows, queryset, remaining, with_signal):
    def receiver(**kwargs):
        pass

    # Django deletes with one query if there are no signal receivers. Otherwise it first fetches the rows.
    if with_signal:
        post_delete.connect(receiver, sender=Task)
    try:
        deleted, _ = queryset().delete()
    finally:
        post_delete.disconnect(receiver, sender=Task)
    assert list(rows) == remaining
    assert deleted == 3 - len(remaining)


def test_unsupported_filter_does_not_delete(rows):
    with pytest.raises(NotSupportedError):
        Task.objects.exclude(user=7).delete()
    assert len(rows) == 3


def test_not_implemented_methods_raise():
    with pytest.raises(NotImplementedError, match="NoteHandler does not support list"):
        list(Note.objects.all())
    with pytest.raises(NotImplementedError, match="NoteHandler does not support insert"):
        Note.objects.create()


def test_model_without_handler():
    with pytest.raises(LookupError, match="tests.Unregistered"):
        list(Unregistered.objects.all())


def test_unsupported_aggregate():
    with pytest.raises(NotSupportedError):
        Task.objects.aggregate(Max("id"))


def test_get_filters():
    query = Task.objects.filter(user=1, created__isnull=False).filter(title__gt="a").query
    assert get_filters(query) == {"user_id": 1, "created__isnull": False, "title__gt": "a"}
    assert get_filters(Task.objects.filter(Q(title="a") & Q(id=1)).query) == {"title": "a", "id": 1}
    assert get_filters(Task.objects.all().query) == {}


@pytest.mark.parametrize(
    "queryset",
    [
        lambda: Task.objects.exclude(title="a"),
        lambda: Task.objects.filter(Q(title="a") | Q(title="b")),
        lambda: Task.objects.filter(title="a").filter(title="b"),
        lambda: Task.objects.filter(title=F("id")),
        lambda: Task.objects.filter(user__username="a"),
        lambda: Task.objects.filter(labels__key=1),
        lambda: Task.objects.filter(pk__in=Task.objects.filter(user=1)),
    ],
)
def test_get_filters_unsupported(queryset):
    with pytest.raises(NotSupportedError):
        get_filters(queryset().query)


def test_get_ordering():
    assert get_ordering(Task.objects.order_by("-user", "pk").query) == ["-user_id", "id"]
    assert get_ordering(Task.objects.order_by("-user", "pk").reverse().query) == ["user_id", "-id"]
    assert get_ordering(Task.objects.all().query) == []
    for unsupported in ("?", F("title").desc(), "user__username"):
        with pytest.raises(NotSupportedError):
            get_ordering(Task.objects.order_by(unsupported).query)


def test_get_offset_and_limit():
    assert get_offset_and_limit(Task.objects.all().query) == (0, None)
    assert get_offset_and_limit(Task.objects.all()[5:].query) == (5, None)
    assert get_offset_and_limit(Task.objects.all()[5:15].query) == (5, 10)


@isolate_apps("tests")
def test_api_model_checks():
    class Wrong(APIModel):
        title = models.CharField(max_length=10)

        class Meta:
            app_label = "tests"

    ids = [error.id for error in Wrong.check()]
    assert "django_restapi_engine.E001" in ids
    assert "django_restapi_engine.W001" in ids
    assert not [error for error in Task.check() if error.id.startswith("django_restapi_engine")]
