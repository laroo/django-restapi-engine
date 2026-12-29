from django.shortcuts import render

from .models import Movie


def index(request):
    movies = Movie.objects.order_by("-rating", "title").prefetch_related("country", "genres", "roles__person")
    return render(request, "movies/index.html", {"movies": movies})
