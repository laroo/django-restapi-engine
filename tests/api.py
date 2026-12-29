"""API with two models behind a ModelRouterHandler. The rows are JSON, as in a real API."""

from django_restapi_engine.query import get_filters, get_offset_and_limit, get_ordering
from django_restapi_engine.rest_api_handler import ModelApiHandler, ModelRouterHandler
from tests.models import Comment, Note, Task


class TaskHandler(ModelApiHandler):
    field_map = {"user": "userId", "created": "createdAt"}
    supports_bulk_delete = True
    rows: dict[int, dict] = {}

    def list(self, *, columns, query):
        rows = self._filter(query)
        for name in reversed(get_ordering(query, self.mapper)):
            rows.sort(key=lambda row: row[name.lstrip("-")], reverse=name.startswith("-"))
        offset, limit = get_offset_and_limit(query)
        return self.mapper.to_rows(rows[offset:][:limit], columns)

    def count(self, *, query):
        return len(self._filter(query))

    def get(self, *, pk, columns):
        row = self.rows.get(pk)
        return None if row is None else self.mapper.to_row(row, columns)

    def insert(self, *, obj, fields, returning_fields):
        pk = max(self.rows, default=0) + 1
        self.rows[pk] = {"id": pk, **self.mapper.obj_to_resource(obj, fields)}
        return self.mapper.to_row(self.rows[pk], returning_fields)

    def update(self, *, pk, values):
        self.rows[pk].update(self.mapper.values_to_resource(values))
        return 1

    def delete(self, *, pk):
        del self.rows[pk]

    def _filter(self, query):
        rows = list(self.rows.values())
        for name, value in get_filters(query, self.mapper).items():
            if name.endswith("__in"):
                rows = [row for row in rows if row[name.removesuffix("__in")] in value]
            else:
                rows = [row for row in rows if row[name] == value]
        return rows


class CommentHandler(TaskHandler):
    field_map = {"task": "taskId"}
    rows: dict[int, dict] = {}


class NoteHandler(ModelApiHandler):
    pass


class Router(ModelRouterHandler):
    handlers = {Task: TaskHandler, Comment: CommentHandler, Note: NoteHandler}
