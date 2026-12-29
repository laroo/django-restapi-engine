"""Run Django admin against the real Movie API."""

import threading
import time

import uvicorn
from api import main as movie_api
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Country, Genre, Movie, Person, Role


class AdminTest(TestCase):
    databases = {"default", "movie_api"}

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        server = uvicorn.Server(uvicorn.Config(movie_api.app, port=0, log_level="warning"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(setattr, server, "should_exit", True)
        while not server.started:
            assert thread.is_alive(), "The Movie API did not start"
            time.sleep(0.01)
        port = server.servers[0].sockets[0].getsockname()[1]
        cls.enterClassContext(override_settings(MOVIE_API_URL=f"http://127.0.0.1:{port}"))

    def setUp(self):
        movie_api.load_data()
        self.client.force_login(User.objects.create_superuser("admin"))

    def get_movie_form(self, movie=None, genres=(), roles=()):
        data = {
            "title": "Turkish Delight",
            "description": "A sculptor falls in love.",
            "rating": 7,
            "country": Country.objects.get(code="NL").pk,
            "release_date": "1973-02-22",
        }
        for prefix, rows in (("genres", genres), ("roles", roles)):
            data[f"{prefix}-TOTAL_FORMS"] = len(rows)
            data[f"{prefix}-INITIAL_FORMS"] = sum("id" in row for row in rows)
            for i, row in enumerate(rows):
                data |= {f"{prefix}-{i}-{name}": value for name, value in row.items()}
                if movie:
                    data[f"{prefix}-{i}-movie"] = movie.pk
        return data

    def post(self, url, data):
        response = self.client.post(url, data)
        errors = response.context["errors"] if response.context and "errors" in response.context else None
        self.assertEqual(response.status_code, 302, errors)

    def test_pages(self):
        movie = reverse("admin:movies_movie_changelist")
        urls = [
            reverse("index"),
            movie,
            f"{movie}?country__id__exact=5",
            f"{movie}?is_most_watched__exact=1&o=-5.1&p=1",
            reverse("admin:movies_movie_add"),
            reverse("admin:movies_movie_change", args=[1]),
            reverse("admin:movies_movie_delete", args=[1]),
            reverse("admin:movies_person_changelist"),
            reverse("admin:movies_person_change", args=[1]),
            reverse("admin:movies_country_changelist"),
        ]
        for url in urls:
            with self.subTest(url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_filter_and_search(self):
        url = reverse("admin:movies_movie_changelist")
        response = self.client.get(url, {"country__id__exact": Country.objects.get(code="NL").pk})
        self.assertEqual({m.title for m in response.context["cl"].result_list}, {"Soldier of Orange", "Black Book"})
        response = self.client.get(url, {"q": "dark"})
        self.assertEqual([m.title for m in response.context["cl"].result_list], ["The Dark Knight"])

    def test_autocomplete(self):
        params = {"term": "taran", "app_label": "movies", "model_name": "role", "field_name": "person"}
        response = self.client.get(reverse("admin:autocomplete"), params)
        self.assertEqual([result["text"] for result in response.json()["results"]], ["Quentin Tarantino"])

    def test_create_and_change(self):
        director = Person.objects.get(name="Paul Verhoeven")
        actor = Person.objects.get(name="Rutger Hauer")
        self.post(
            reverse("admin:movies_movie_add"),
            self.get_movie_form(
                genres=[{"name": "Drama"}, {"name": "Romance"}],
                roles=[
                    {"person": director.pk, "type": "director"},
                    {"person": actor.pk, "type": "actor", "character": "Eric"},
                ],
            ),
        )
        movie = Movie.objects.get(title="Turkish Delight")
        self.assertEqual(movie.country.name, "Netherlands")
        self.assertEqual([genre.name for genre in movie.genres.all()], ["Drama", "Romance"])
        self.assertEqual(
            [str(role) for role in movie.roles.all()], ["Paul Verhoeven as Director", "Rutger Hauer as Eric"]
        )

        drama, romance = movie.genres.all()
        self.post(
            reverse("admin:movies_movie_change", args=[movie.pk]),
            self.get_movie_form(
                movie,
                genres=[{"id": drama.pk, "name": "Romantic drama"}, {"id": romance.pk, "name": "x", "DELETE": "on"}],
            )
            | {"title": "Turks fruit"},
        )
        movie.refresh_from_db()
        self.assertEqual(movie.title, "Turks fruit")
        self.assertEqual([genre.name for genre in movie.genres.all()], ["Romantic drama"])

    def test_delete_movie_with_genres_and_roles(self):
        self.post(reverse("admin:movies_movie_delete", args=[2]), {"post": "yes"})
        self.assertFalse(Movie.objects.filter(pk=2).exists())
        self.assertFalse(Genre.objects.filter(movie=2).exists())
        self.assertFalse(Role.objects.filter(movie=2).exists())
        self.assertEqual(Movie.objects.count(), 14)

    def test_bulk_delete(self):
        data = {"action": "delete_selected", "_selected_action": [1, 2, 3], "post": "yes"}
        self.post(reverse("admin:movies_movie_changelist"), data)
        self.assertEqual(Movie.objects.count(), 12)

    def test_country_in_use_is_protected(self):
        response = self.client.post(reverse("admin:movies_country_delete", args=[1]), {"post": "yes"})
        self.assertContains(response, "The Godfather", status_code=200)
        self.assertTrue(Country.objects.filter(pk=1).exists())
