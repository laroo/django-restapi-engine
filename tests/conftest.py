import pytest
from django.db.models.aggregates import Count

from django_restapi_engine.rest_api_handler import BaseRestApiHandler


class FakeRestApiHandler(BaseRestApiHandler):
    """In-memory API. Rows are keyed by primary key."""

    rows: dict[int, dict] = {}

    def list(self, *, model, columns, query):
        if len(columns) == 1 and isinstance(columns[0][0], Count):
            return len(self.rows)
        return [self._to_row(row, columns) for row in self.rows.values()]

    def get(self, *, model, pk, columns):
        return self._to_row(self.rows[pk], columns) if pk in self.rows else None

    def insert(self, *, model, obj, fields, returning_fields):
        pk = max(self.rows, default=0) + 1
        self.rows[pk] = {"id": pk, **{field.name: getattr(obj, field.name) for field in fields}}
        return [self.rows[pk][field.name] for field in returning_fields]

    def update(self, *, model, pk, values):
        self.rows[pk].update({field.name: value for field, _, value in values})
        return 1

    def delete(self, *, model, pk):
        del self.rows[pk]

    @staticmethod
    def _to_row(row, columns):
        return [row[col.target.name] for col, _, _ in columns]


@pytest.fixture(autouse=True)
def allow_db(django_db_blocker):
    # The "django_db" marker creates test databases. An API does not support that.
    with django_db_blocker.unblock():
        yield


def pytest_configure():
    from django.conf import settings

    MIDDLEWARE = ("django.middleware.common.CommonMiddleware",)

    settings.configure(
        DEBUG_PROPAGATE_EXCEPTIONS=True,
        DATABASES={
            "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"},
            "restapi": {
                "ENGINE": "django_restapi_engine",
                "DEFAULT_HANDLER_CLASS": "tests.conftest.FakeRestApiHandler",
            },
            "router": {"ENGINE": "django_restapi_engine", "DEFAULT_HANDLER_CLASS": "tests.api.Router"},
        },
        SITE_ID=1,
        SECRET_KEY="dummy test secret",
        USE_I18N=True,
        USE_TZ=True,
        DEFAULT_AUTO_FIELD="django.db.models.AutoField",
        STATIC_URL="/static/",
        ROOT_URLCONF="tests.urls",
        TEMPLATES=[
            {
                "BACKEND": "django.template.backends.django.DjangoTemplates",
                "APP_DIRS": True,
            },
        ],
        MIDDLEWARE=MIDDLEWARE,
        MIDDLEWARE_CLASSES=MIDDLEWARE,
        INSTALLED_APPS=(
            "django.contrib.auth",
            "django.contrib.contenttypes",
            "django.contrib.sessions",
            "django.contrib.sites",
            "django.contrib.staticfiles",
            "tests",
        ),
        PASSWORD_HASHERS=("django.contrib.auth.hashers.MD5PasswordHasher",),
    )

    try:
        import django

        django.setup()
    except AttributeError:
        pass
