# django-restapi-engine

Use any RestAPI as basic Django Database Engine

## About

A simple Django database engine that interfaces with any RestAPI and perform basic CRUD actions.

![](https://raw.githubusercontent.com/laroo/django-restapi-engine/main/example_projects/jsonplaceholder_project/django-admin-demo.gif)

## Motivation

To interact with rest API's I was creating scripts using `curl` or `Postman` UI. This is quite
cumbersome and often fails as it's missing proper validation and a easy UI.

With Django admin it's possible to create a customizable CRUD interface in a few simple lines of
code, but it only works on database backends. Leveraging Django admin for CRUD operations by
defining a basic database engine that interfaces with any RestAPI.

## Usage

### Installation

Requires Python 3.11+ and Django 4.2 - 6.1.


Stable version:

    pip install django-restapi-engine


Development version:

    pip install git+https://github.com/laroo/django-restapi-engine.git@main

### Create a model

    from django.db import models
    from django_restapi_engine.models import APIModel

    class Todo(APIModel):
        using = "restapi"

        title = models.CharField(max_length=200)
        user_id = models.IntegerField()

`using` is the name of the connection in `DATABASES`, see
[Django Database Configuration](#django-database-configuration). `APIModel` always uses this connection, also in
Django admin.

If the model has its own `Meta`, extend `APIModel.Meta`. Otherwise Django creates a table for it.

### Create a handler

Create a `ModelApiHandler` for each model and register it in a `ModelRouterHandler`:

    import requests
    from django_restapi_engine.query import get_filters, get_offset_and_limit, get_ordering
    from django_restapi_engine.rest_api_handler import ModelApiHandler, ModelRouterHandler

    URL = "https://api.example.com/todos"

    class TodoApiHandler(ModelApiHandler):
        field_map = {"user_id": "userId"}  # Only for fields with a different name in the API

        def list(self, *, columns, query):
            offset, limit = get_offset_and_limit(query)  # limit is None: return all rows
            params = {
                **get_filters(query, self.mapper),
                "sort": get_ordering(query, self.mapper),
                "offset": offset,
                "limit": limit,
            }
            return self.mapper.to_rows(requests.get(URL, params=params).json(), columns)

        def count(self, *, query):
            return requests.get(f"{URL}/count", params=get_filters(query, self.mapper)).json()

        def get(self, *, pk, columns):
            response = requests.get(f"{URL}/{pk}")
            if response.status_code == 404:
                return None  # Django raises Todo.DoesNotExist
            return self.mapper.to_row(response.json(), columns)

        def insert(self, *, obj, fields, returning_fields):
            response = requests.post(URL, json=self.mapper.obj_to_resource(obj, fields))
            return self.mapper.to_row(response.json(), returning_fields)

        def update(self, *, pk, values):
            requests.patch(f"{URL}/{pk}", json=self.mapper.values_to_resource(values))
            return 1  # Number of updated rows

        def delete(self, *, pk):
            requests.delete(f"{URL}/{pk}")

    class ApiHandler(ModelRouterHandler):
        handlers = {Todo: TodoApiHandler}

A method that you do not implement raises `NotImplementedError`.

The mapper converts API values to Python values, for example a date string to a `datetime`. It does not convert
values that you send: use `DjangoJSONEncoder` if you send dates. For other conversions, extend `FieldMapper` and set
`mapper = MyMapper({...})` on the handler.

`get_filters` returns a dict such as `{"userId": 1, "id__in": [2, 3]}`. It raises `NotSupportedError` for filters that
do not fit in a dict, such as `exclude()` and `Q(...) | Q(...)`.

For full control, extend `BaseRestApiHandler`. It gets the calls for all models.

### Foreign keys

Add the router to `settings.py`:

    DATABASE_ROUTERS = ["django_restapi_engine.routers.APIRouter"]

Then a `ForeignKey` between API models works, also in forms and Django admin:

    class Comment(APIModel):
        using = "restapi"

        todo = models.ForeignKey(Todo, on_delete=models.CASCADE, related_name="comments")

- `todo.comments.all()` calls the handler of `Comment` with the filter `{"todo_id": 1}`.
- `select_related` has no effect, because an API cannot join. Use `prefetch_related`. It uses the filter `id__in`.
- `on_delete=CASCADE` needs `supports_bulk_delete = True` on the handler of `Comment`.
- For a foreign key to a normal database model, use `on_delete=DO_NOTHING`.

For many to many, create a model with two foreign keys. See `Role` in the
[movies example](https://github.com/laroo/django-restapi-engine/tree/main/example_projects/movies_project).

### Bulk delete

Bulk delete is off by default. To use `Todo.objects.filter(...).delete()` and the admin action "Delete selected",
set `supports_bulk_delete = True` on the handler.

**Do this only if `list` applies all filters.** Bulk delete calls `list` to find the rows, so a handler that ignores a
filter deletes too many rows.

### Django Database Configuration

In Django's `settings.py` add a new database config after the `default` connection
with the following settings:

- `ENGINE`: Tell Django to use `django_restapi_engine`
- `DEFAULT_HANDLER_CLASS`: Point to the handler class created in the previous step

Example:

    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        },
        'restapi': {
            'ENGINE': 'django_restapi_engine',
            'DEFAULT_HANDLER_CLASS': 'module.location.of.ApiHandler'
        }
    }


### Usage

    todo = Todo.objects.create(user_id=123, title="My new todo!")
    todo = Todo.objects.get(pk=1)

    todo.title = "New title!"
    todo.save()
    todo.delete()

    Todo.objects.filter(user_id=123).order_by("-title")[:10]

A model that does not extend `APIModel` needs the connection in each call, such as
`Todo.objects.using("restapi")` and `todo.save(using="restapi")`.

### Django Admin Configuration

An `APIModel` works with a normal `ModelAdmin`. See the
[example project](https://github.com/laroo/django-restapi-engine/blob/main/example_projects/jsonplaceholder_project/todos/admin.py)

## Example Projects

- [movies_project](https://github.com/laroo/django-restapi-engine/tree/main/example_projects/movies_project): create,
  change and delete, with foreign keys. It includes its own API, made with FastAPI.
- [jsonplaceholder_project](https://github.com/laroo/django-restapi-engine/tree/main/example_projects/jsonplaceholder_project):
  one model on a public API. The API does not save changes.

## Limitations

There is no support for `ManyToManyField`, or for filters on a related model such as `filter(todo__title='a')`

There is no support for `unique` and `unique_together`: the validation uses `exclude()`. Let the API check this.

There are no transactions. `transaction.atomic(using='restapi')` works, but a rollback does not undo API calls. If a
bulk delete fails halfway, the deleted rows stay deleted.

There is no support for `bulk_create`, or for `update()` with a filter other than the primary key

## Releasing

1. Change `__version__` in `django_restapi_engine/__init__.py`.
2. Add the version and date to `CHANGELOG.md`.
3. Merge to `main`.

GitHub Actions then runs the tests, adds the tag `v<version>`, publishes to PyPI and creates the GitHub release.
