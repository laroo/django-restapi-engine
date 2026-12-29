import pytest
from django.db import NotSupportedError, transaction

from tests.conftest import FakeRestApiHandler
from tests.models import Todo


@pytest.fixture(autouse=True)
def rows():
    FakeRestApiHandler.rows = {
        1: {"id": 1, "title": "some title", "completed": False},
        2: {"id": 2, "title": "another title", "completed": True},
    }
    return FakeRestApiHandler.rows


@pytest.fixture
def todos():
    return Todo.objects.using("restapi")


def test_list(todos):
    assert [(todo.pk, todo.title, todo.completed) for todo in todos.all()] == [
        (1, "some title", False),
        (2, "another title", True),
    ]


def test_list_empty(todos, rows):
    rows.clear()
    assert list(todos.all()) == []


def test_values_list(todos):
    assert list(todos.values_list("title", flat=True)) == ["some title", "another title"]


def test_iterator(todos):
    assert [todo.pk for todo in todos.iterator()] == [1, 2]


def test_count(todos):
    assert todos.count() == 2


def test_get(todos):
    todo = todos.get(pk=2)
    assert (todo.pk, todo.title, todo.completed) == (2, "another title", True)


def test_create(todos, rows):
    todo = todos.create(title="new title", completed=False)
    assert todo.pk == 3
    assert rows[3] == {"id": 3, "title": "new title", "completed": False}


def test_save_new(rows):
    todo = Todo(title="new title")
    todo.save(using="restapi")
    assert todo.pk == 3
    assert rows[3]["title"] == "new title"


def test_save_existing(todos, rows):
    todo = todos.get(pk=1)
    todo.title = "changed"
    todo.save(using="restapi")
    assert rows[1] == {"id": 1, "title": "changed", "completed": False}
    assert len(rows) == 2


def test_update_by_pk(todos, rows):
    assert todos.filter(pk=1).update(title="changed") == 1
    assert rows[1]["title"] == "changed"


def test_update_without_pk_is_not_supported(todos):
    with pytest.raises(NotImplementedError):
        todos.filter(title="some title").update(title="changed")


def test_delete(todos, rows):
    todo = todos.get(pk=1)
    todo.delete(using="restapi")
    assert list(rows) == [2]


def test_get_missing(todos):
    with pytest.raises(Todo.DoesNotExist):
        todos.get(pk=99)


def test_exists(todos, rows):
    assert todos.exists() is True
    assert todos.filter(pk=1).exists() is True
    assert todos.filter(pk=99).exists() is False
    assert todos.none().exists() is False
    rows.clear()
    assert todos.exists() is False


def test_count_by_pk(todos):
    assert todos.filter(pk=1).count() == 1
    assert todos.filter(pk=99).count() == 0


def test_filter_that_matches_nothing_does_not_call_the_api(todos):
    # The handler ignores filters and would return all rows.
    assert list(todos.filter(pk__in=[])) == []
    assert todos.filter(pk__in=[]).count() == 0


@pytest.mark.parametrize(
    "queryset",
    [
        lambda todos: todos.all(),
        lambda todos: todos.filter(title="some title"),
        lambda todos: todos.filter(pk__in=[1, 2]),
        lambda todos: todos.exclude(pk=1),
    ],
)
def test_bulk_delete_is_opt_in(todos, rows, queryset):
    with pytest.raises(NotSupportedError, match="supports_bulk_delete"):
        queryset(todos).delete()
    assert len(rows) == 2


def test_atomic(todos, rows):
    with transaction.atomic(using="restapi"), transaction.atomic(using="restapi"):
        todos.filter(pk=1).update(title="changed")
    with pytest.raises(ValueError), transaction.atomic(using="restapi"):
        raise ValueError
    assert rows[1]["title"] == "changed"
