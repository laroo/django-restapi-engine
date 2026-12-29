from __future__ import annotations

import builtins
from collections.abc import Mapping
from typing import Any

from django.db.models import Model
from django.utils.functional import cached_property

from .mappers import FieldMapper
from .query import is_count


class BaseRestApiHandler:
    # Bulk delete calls `list` to find the rows. Enable it only if `list` applies all filters:
    # a handler that ignores a filter deletes too many rows.
    supports_bulk_delete = False

    def list(self, *, model, columns, query):
        raise NotImplementedError

    def get(self, *, model, pk, columns):
        """Return None if the row does not exist."""
        raise NotImplementedError

    def insert(self, *, model, obj, fields, returning_fields):
        raise NotImplementedError

    def update(self, *, model, pk, values):
        raise NotImplementedError

    def delete(self, *, model, pk):
        raise NotImplementedError

    def can_bulk_delete(self, *, model) -> bool:
        return self.supports_bulk_delete


class ModelApiHandler:
    """Handler for one model. Register it in a `ModelRouterHandler`."""

    # Model field name -> API field name. Fields that are not in the map keep their name.
    field_map: Mapping[str, str] = {}

    # See BaseRestApiHandler.supports_bulk_delete
    supports_bulk_delete = False

    @cached_property
    def mapper(self) -> FieldMapper:
        return FieldMapper(self.field_map)

    def list(self, *, columns, query) -> builtins.list[builtins.list[Any]]:
        raise NotImplementedError(f"{type(self).__name__} does not support list")

    def count(self, *, query) -> int:
        raise NotImplementedError(f"{type(self).__name__} does not support count")

    def get(self, *, pk, columns) -> builtins.list[Any] | None:
        """Return None if the row does not exist."""
        raise NotImplementedError(f"{type(self).__name__} does not support get")

    def insert(self, *, obj, fields, returning_fields) -> builtins.list[Any]:
        """Return the values of `returning_fields`."""
        raise NotImplementedError(f"{type(self).__name__} does not support insert")

    def update(self, *, pk, values) -> int:
        """Return the number of updated rows."""
        raise NotImplementedError(f"{type(self).__name__} does not support update")

    def delete(self, *, pk) -> None:
        raise NotImplementedError(f"{type(self).__name__} does not support delete")


class ModelRouterHandler(BaseRestApiHandler):
    """Send each call to the `ModelApiHandler` of the model."""

    handlers: Mapping[type[Model], type[ModelApiHandler]] = {}

    def get_handler(self, model) -> ModelApiHandler:
        try:
            handler_class = self.handlers[model]
        except KeyError:
            raise LookupError(
                f"No API handler for model '{model._meta.label}'. Add it to {type(self).__name__}.handlers"
            ) from None
        return handler_class()

    def list(self, *, model, columns, query):
        handler = self.get_handler(model)
        if is_count(columns):
            return handler.count(query=query)
        return handler.list(columns=columns, query=query)

    def get(self, *, model, pk, columns):
        return self.get_handler(model).get(pk=pk, columns=columns)

    def insert(self, *, model, obj, fields, returning_fields):
        return self.get_handler(model).insert(obj=obj, fields=fields, returning_fields=returning_fields)

    def update(self, *, model, pk, values):
        return self.get_handler(model).update(pk=pk, values=values)

    def delete(self, *, model, pk):
        return self.get_handler(model).delete(pk=pk)

    def can_bulk_delete(self, *, model) -> bool:
        return self.get_handler(model).supports_bulk_delete
