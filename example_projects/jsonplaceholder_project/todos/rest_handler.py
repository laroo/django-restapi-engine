import requests
from django.db import NotSupportedError

from django_restapi_engine.query import get_filters, get_offset_and_limit, get_ordering
from django_restapi_engine.rest_api_handler import ModelApiHandler, ModelRouterHandler

from .models import Todo

URL = "https://jsonplaceholder.typicode.com/todos"


class TodoApiHandler(ModelApiHandler):
    """
    Supported API features: https://github.com/typicode/json-server
    """

    field_map = {"user_id": "userId"}  # Model -> API
    supports_bulk_delete = True

    def list(self, *, columns, query):
        ordering = get_ordering(query, self.mapper)
        offset, limit = get_offset_and_limit(query)
        params = {
            **self._get_filter_params(query),
            "_sort": ",".join(name.lstrip("-") for name in ordering) or None,
            "_order": ",".join("desc" if name.startswith("-") else "asc" for name in ordering) or None,
            "_start": offset,
            "_end": None if limit is None else offset + limit,
        }
        return self.mapper.to_rows(self._request("GET", params=params).json(), columns)

    def count(self, *, query):
        return len(self._request("GET", params=self._get_filter_params(query)).json())

    def get(self, *, pk, columns):
        response = requests.get(f"{URL}/{pk}")
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return self.mapper.to_row(response.json(), columns)

    def insert(self, *, obj, fields, returning_fields):
        response = self._request("POST", json=self.mapper.obj_to_resource(obj, fields))
        return self.mapper.to_row(response.json(), returning_fields)

    def update(self, *, pk, values):
        self._request("PATCH", f"/{pk}", json=self.mapper.values_to_resource(values))
        return 1

    def delete(self, *, pk):
        self._request("DELETE", f"/{pk}")

    def _request(self, method, path="", **kwargs):
        response = requests.request(method, f"{URL}{path}", **kwargs)
        response.raise_for_status()
        return response

    def _get_filter_params(self, query):
        params = {}
        for name, value in get_filters(query, self.mapper).items():
            name = name.removesuffix("__in")  # The API accepts a repeated parameter: ?id=1&id=2
            if "__" in name:
                raise NotSupportedError(f"The API does not support the filter '{name}'")
            params[name] = str(value).lower() if isinstance(value, bool) else value
        return params


class ApiHandler(ModelRouterHandler):
    handlers = {Todo: TodoApiHandler}
