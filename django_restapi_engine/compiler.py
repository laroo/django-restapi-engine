from contextlib import nullcontext
from typing import Any

from django.db import NotSupportedError
from django.db.models.lookups import Exact, In
from django.db.models.sql.compiler import SQLCompiler as DefaultSQLCompiler
from django.db.models.sql.compiler import SQLDeleteCompiler as DefaultSQLDeleteCompiler
from django.db.models.sql.compiler import SQLInsertCompiler as DefaultSQLInsertCompiler
from django.db.models.sql.compiler import SQLUpdateCompiler as DefaultSQLUpdateCompiler
from django.db.models.sql.constants import CURSOR, GET_ITERATOR_CHUNK_SIZE, MULTI
from django.db.models.sql.query import Query
from django.utils.module_loading import import_string

from .base import DatabaseWrapper
from .query import is_count, is_empty
from .rest_api_handler import BaseRestApiHandler


class RestApiCompilerMixin:
    query: Any

    def __init__(self, query: Query, connection: DatabaseWrapper, using: str, *args, **kwargs):
        super().__init__(query, connection, using, *args, **kwargs)  # type: ignore

        default_handler_class = connection.settings_dict["DEFAULT_HANDLER_CLASS"]
        handler_class = import_string(default_handler_class)
        self.handler: BaseRestApiHandler = handler_class()

    def get_pk_lookup(self):
        """Return the lookup if the primary key is the only filter."""
        where = self.query.where
        if len(where.children) != 1 or where.negated:
            return None
        lookup = where.children[0]
        is_pk = isinstance(lookup, (Exact, In)) and getattr(lookup.lhs, "target", None) == self.query.model._meta.pk
        # The value can also be a subquery or an expression.
        return lookup if is_pk and not hasattr(lookup.rhs, "resolve_expression") else None

    def get_pk_columns(self):
        pk_col = self.query.model._meta.pk.get_col(self.query.get_initial_alias())
        return [(pk_col, self.compile(pk_col), None)]  # type: ignore[attr-defined]


class SQLCompiler(RestApiCompilerMixin, DefaultSQLCompiler):
    def setup_query(self, *args, **kwargs):
        # An API cannot join. Django fetches the related objects on access.
        self.query.select_related = False
        super().setup_query(*args, **kwargs)

    def execute_sql(self, result_type=MULTI, chunked_fetch=False, chunk_size=GET_ITERATOR_CHUNK_SIZE):
        self.pre_sql_setup()

        count = is_count(self.select)
        if is_empty(self.query.where):
            return iter([0 if count else []])

        lookup = self.get_pk_lookup()
        if isinstance(lookup, Exact):
            if count:
                return iter([int(self.has_results())])
            row = self.handler.get(model=self.query.model, pk=lookup.rhs, columns=self.select)
            return iter([[] if row is None else [row]])

        rows = self.handler.list(model=self.query.model, columns=self.select, query=self.query)
        return iter([rows])

    def has_results(self):
        # Django selects the constant 1 here. Select the primary key, because handlers expect model fields.
        if is_empty(self.query.where):
            return False
        model, columns = self.query.model, self.get_pk_columns()
        lookup = self.get_pk_lookup()
        if isinstance(lookup, Exact):
            return self.handler.get(model=model, pk=lookup.rhs, columns=columns) is not None
        return bool(self.handler.list(model=model, columns=columns, query=self.query))


class SQLInsertCompiler(RestApiCompilerMixin, DefaultSQLInsertCompiler):
    def execute_sql(self, returning_fields=None):  # type: ignore[override]
        self.pre_sql_setup()

        model = self.query.model

        assert len(self.query.objs) == 1

        row = self.handler.insert(
            model=model, obj=self.query.objs[0], fields=self.query.fields, returning_fields=returning_fields
        )
        return [row]


class RowCountCursor(nullcontext):
    def __init__(self, rowcount: int):
        super().__init__()
        self.rowcount = rowcount


class SQLDeleteCompiler(RestApiCompilerMixin, DefaultSQLDeleteCompiler):
    def execute_sql(self, result_type=MULTI, chunked_fetch=False, chunk_size=GET_ITERATOR_CHUNK_SIZE):

        pks = self.get_pks()
        for pk in pks:
            self.handler.delete(model=self.query.model, pk=pk)

        # Django 4.2 reads the row count from a cursor. Later versions ask for the row count.
        return RowCountCursor(len(pks)) if result_type == CURSOR else len(pks)

    def get_pks(self):
        if is_empty(self.query.where):
            return []

        lookup = self.get_pk_lookup()
        pks = None
        if isinstance(lookup, Exact):
            pks = [lookup.rhs]
        elif isinstance(lookup, In):
            pks = list(lookup.rhs)
        if pks is not None and len(pks) == 1:
            return pks

        model = self.query.model
        if not self.handler.can_bulk_delete(model=model):
            raise NotSupportedError(
                f"The API handler of '{model._meta.label}' does not support bulk delete. "
                "Set 'supports_bulk_delete = True' if its list() applies all filters."
            )
        if pks is None:
            pks = [row[0] for row in self.handler.list(model=model, columns=self.get_pk_columns(), query=self.query)]
        return pks


class SQLUpdateCompiler(RestApiCompilerMixin, DefaultSQLUpdateCompiler):
    def execute_sql(self, result_type):  # type: ignore[override]
        self.pre_sql_setup()

        if is_empty(self.query.where):
            return 0

        lookup = self.get_pk_lookup()
        if isinstance(lookup, Exact):
            return self.handler.update(model=self.query.model, pk=lookup.rhs, values=self.query.values)
        raise NotImplementedError("Unsupported UPDATE")


class SQLAggregateCompiler(RestApiCompilerMixin, DefaultSQLCompiler):
    pass
