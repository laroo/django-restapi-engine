"""Helpers to convert a Django query to API parameters."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from django.core.exceptions import FieldDoesNotExist
from django.db import NotSupportedError
from django.db.models import Count
from django.db.models.expressions import Col, Star
from django.db.models.lookups import In, Lookup
from django.db.models.sql.where import AND, OR, NothingNode, WhereNode

from .mappers import FieldMapper


def is_count(columns) -> bool:
    """True for `queryset.count()`"""
    if len(columns) != 1 or not isinstance(columns[0][0], Count):
        return False
    count = columns[0][0]
    return isinstance(count.get_source_expressions()[0], Star) and count.filter is None


def get_filters(query, mapper: FieldMapper | None = None) -> dict[str, Any]:
    """
    Return the filters as {name: value}. A lookup other than "exact" is part of the name.

    filter(user=1, id__in=[2, 3]) -> {"user_id": 1, "id__in": [2, 3]}

    Raises NotSupportedError for a filter that does not fit in a dict, such as exclude() or `Q | Q`.
    """
    mapper = mapper or FieldMapper()
    filters: dict[str, Any] = {}
    for lookup in _iter_lookups(query.where):
        lhs, value = lookup.lhs, lookup.rhs
        if hasattr(value, "resolve_expression"):
            raise NotSupportedError(f"RestAPI Engine does not support the filter value {value!r}")
        if isinstance(lookup, In):
            value = list(value)
            if len(getattr(lhs, "targets", ())) == 1:
                # Django 5.2+ prefetches a foreign key with (id) IN ((1), (2))
                lhs, value = Col(lhs.alias, lhs.targets[0]), [item[0] for item in value]
        if not isinstance(lhs, Col) or lhs.alias != query.get_initial_alias():
            raise NotSupportedError(f"RestAPI Engine does not support a filter on {lhs!r}")

        name = mapper.get_api_name(lhs.target)
        if lookup.lookup_name != "exact":
            name = f"{name}__{lookup.lookup_name}"
        if name in filters and filters[name] != value:
            raise NotSupportedError(f"RestAPI Engine does not support two different filters on '{name}'")
        filters[name] = value
    return filters


def get_ordering(query, mapper: FieldMapper | None = None) -> list[str]:
    """order_by("-user", "pk") -> ["-user_id", "id"]"""
    mapper = mapper or FieldMapper()
    meta = query.get_meta()
    ordering = query.order_by or (meta.ordering if query.default_ordering else ())
    result = []
    for item in ordering:
        name = item.removeprefix("-") if isinstance(item, str) else None
        try:
            field = meta.pk if name == "pk" else meta.get_field(name)
        except FieldDoesNotExist:
            raise NotSupportedError(f"RestAPI Engine does not support ordering by {item!r}") from None
        descending = item.startswith("-") == query.standard_ordering
        result.append(f"{'-' if descending else ''}{mapper.get_api_name(field)}")
    return result


def get_offset_and_limit(query) -> tuple[int, int | None]:
    """The limit is None if the queryset has no slice. The handler must then return all rows."""
    if query.high_mark is None:
        return query.low_mark, None
    return query.low_mark, query.high_mark - query.low_mark


def is_empty(node) -> bool:
    """True if the filter cannot match a row, such as none() or filter(pk__in=[])"""
    if isinstance(node, NothingNode):
        return True
    if isinstance(node, In):
        return isinstance(node.rhs, (list, tuple, set, frozenset)) and not node.rhs
    if isinstance(node, WhereNode) and node.children and not node.negated:
        if node.connector == AND:
            return any(is_empty(child) for child in node.children)
        if node.connector == OR:
            return all(is_empty(child) for child in node.children)
    return False


def _iter_lookups(node) -> Iterator[Lookup]:
    if isinstance(node, Lookup):
        yield node
    elif isinstance(node, WhereNode) and not node.negated and (node.connector == AND or len(node.children) == 1):
        for child in node.children:
            yield from _iter_lookups(child)
    elif not (isinstance(node, WhereNode) and not node.children):
        raise NotSupportedError(f"RestAPI Engine does not support the filter {node}")
