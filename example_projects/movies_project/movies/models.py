from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from django_restapi_engine.models import APIModel


class MovieAPIModel(APIModel):
    using = "movie_api"

    class Meta(APIModel.Meta):
        abstract = True


class Country(MovieAPIModel):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=2)

    class Meta(MovieAPIModel.Meta):
        verbose_name_plural = "countries"

    def __str__(self):
        return self.name


class Person(MovieAPIModel):
    name = models.CharField(max_length=200)
    birth_date = models.DateField(null=True, blank=True)

    class Meta(MovieAPIModel.Meta):
        verbose_name_plural = "people"

    def __str__(self):
        return self.name


class Movie(MovieAPIModel):
    title = models.CharField(max_length=200)
    description = models.TextField(max_length=10000)
    rating = models.IntegerField(validators=[MinValueValidator(0), MaxValueValidator(10)])
    country = models.ForeignKey(Country, on_delete=models.PROTECT, related_name="movies")
    release_date = models.DateField()
    is_most_watched = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    def __str__(self):
        return self.title


class Genre(MovieAPIModel):
    """One to many: a movie has one or more genres."""

    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name="genres")
    name = models.CharField(max_length=50)

    def __str__(self):
        return self.name


class Role(MovieAPIModel):
    """Many to many: movie <- role -> person. A person can have more than one role in a movie."""

    class Type(models.TextChoices):
        ACTOR = "actor"
        DIRECTOR = "director"

    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name="roles")
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="roles")
    type = models.CharField(max_length=10, choices=Type.choices, default=Type.ACTOR)
    character = models.CharField(max_length=200, null=True, blank=True)

    def __str__(self):
        return f"{self.person} as {self.character or self.Type(self.type).label}"
