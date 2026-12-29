from django.db import DEFAULT_DB_ALIAS, connections

from .models import APIModel


class APIRouter:
    """Database router for foreign keys from and to an `APIModel`."""

    def db_for_read(self, model, instance=None, **hints):
        if issubclass(model, APIModel):
            return model.using
        if isinstance(instance, APIModel):
            # Without this, Django looks for the related object in the API.
            return DEFAULT_DB_ALIAS
        return None

    db_for_write = db_for_read

    def allow_relation(self, obj1, obj2, **hints):
        return True if isinstance(obj1, APIModel) or isinstance(obj2, APIModel) else None

    def allow_migrate(self, db, app_label, **hints):
        return False if connections[db].vendor == "restapi" else None
