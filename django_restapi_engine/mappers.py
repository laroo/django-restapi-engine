from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import Any

from django.db import NotSupportedError
from django.db.models import Field, JSONField


class FieldMapper:
    """Convert between model fields and API resources (dicts)."""

    def __init__(self, field_map: Mapping[str, str] | None = None) -> None:
        self.field_map = field_map or {}

    def get_api_name(self, field: Field) -> str:
        return self.field_map.get(field.name, field.attname)

    def to_row(self, resource: Mapping[str, Any], columns: Iterable) -> list[Any]:
        """`columns` are the columns of a query, or model fields such as `returning_fields`."""
        fields = [_get_field(column) for column in columns]
        return [self.to_python(field, resource.get(self.get_api_name(field))) for field in fields]

    def to_rows(self, resources: Iterable[Mapping[str, Any]], columns: Iterable) -> list[list[Any]]:
        columns = list(columns)
        return [self.to_row(resource, columns) for resource in resources]

    def to_python(self, field: Field, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(field, JSONField):
            # Django decodes the value of a JSONField after the engine returns the row.
            return json.dumps(value, cls=field.encoder)
        return field.to_python(value)

    def obj_to_resource(self, obj: Any, fields: Iterable[Field]) -> dict[str, Any]:
        """For `insert`"""
        return {self.get_api_name(field): getattr(obj, field.attname) for field in fields}

    def values_to_resource(self, values: Iterable[tuple[Field, Any, Any]]) -> dict[str, Any]:
        """For `update`"""
        return {self.get_api_name(field): value for field, _, value in values}


def _get_field(column: Any) -> Field:
    if isinstance(column, Field):
        return column
    expression = column[0]
    if not hasattr(expression, "target"):
        raise NotSupportedError(f"RestAPI Engine does not support the expression {expression!r}")
    return expression.target
