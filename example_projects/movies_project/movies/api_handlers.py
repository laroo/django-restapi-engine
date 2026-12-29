import json

import requests
from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import NotSupportedError

from django_restapi_engine.query import get_filters, get_offset_and_limit, get_ordering
from django_restapi_engine.rest_api_handler import ModelApiHandler, ModelRouterHandler

from .models import Country, Genre, Movie, Person, Role


class MovieApiHandler(ModelApiHandler):
    """The endpoints of the Movie API work the same, so the models only differ in `path` and `field_map`."""

    path: str
    supports_bulk_delete = True

    def list(self, *, columns, query):
        offset, limit = get_offset_and_limit(query)
        params = {
            **self._get_filter_params(query),
            "sort": ",".join(get_ordering(query, self.mapper)) or None,
            "offset": offset,
            "limit": limit,
        }
        return self.mapper.to_rows(self._request("GET", params=params).json()["items"], columns)

    def count(self, *, query):
        params = {**self._get_filter_params(query), "limit": 0}
        return self._request("GET", params=params).json()["total"]

    def get(self, *, pk, columns):
        response = requests.get(self._get_url(pk), timeout=10)
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return self.mapper.to_row(response.json(), columns)

    def insert(self, *, obj, fields, returning_fields):
        response = self._request("POST", data=self.mapper.obj_to_resource(obj, fields))
        return self.mapper.to_row(response.json(), returning_fields)

    def update(self, *, pk, values):
        # The API has no PATCH, so send the complete resource.
        resource = self._request("GET", pk).json()
        self._request("PUT", pk, data={**resource, **self.mapper.values_to_resource(values)})
        return 1

    def delete(self, *, pk):
        self._request("DELETE", pk)

    def _get_url(self, pk=None):
        url = f"{settings.MOVIE_API_URL}/{self.path}"
        return url if pk is None else f"{url}/{pk}"

    def _request(self, method, pk=None, params=None, data=None):
        response = requests.request(
            method,
            self._get_url(pk),
            params=params,
            data=None if data is None else json.dumps(data, cls=DjangoJSONEncoder),
            headers={"Content-Type": "application/json"},
            timeout=10,
        )
        response.raise_for_status()
        return response

    def _get_filter_params(self, query):
        """Convert Django filters to the parameters of this API: title__icontains -> titleContains"""
        params = {}
        for name, value in get_filters(query, self.mapper).items():
            field, _, lookup = name.partition("__")
            if lookup == "icontains":
                field = f"{field}Contains"
            elif lookup not in ("", "in"):
                raise NotSupportedError(f"The Movie API does not support the filter '{name}'")
            params[field] = str(value).lower() if isinstance(value, bool) else value
        return params


class CountryHandler(MovieApiHandler):
    path = "countries"


class PersonHandler(MovieApiHandler):
    path = "people"
    field_map = {"birth_date": "birthDate"}


class MovieHandler(MovieApiHandler):
    path = "movies"
    field_map = {
        "country": "countryId",
        "release_date": "releaseDate",
        "is_most_watched": "isMostWatched",
        "created_at": "createdAt",
    }


class GenreHandler(MovieApiHandler):
    path = "genres"
    field_map = {"movie": "movieId"}


class RoleHandler(MovieApiHandler):
    path = "roles"
    field_map = {"movie": "movieId", "person": "personId"}


class MovieApi(ModelRouterHandler):
    handlers = {
        Country: CountryHandler,
        Person: PersonHandler,
        Movie: MovieHandler,
        Genre: GenreHandler,
        Role: RoleHandler,
    }
