from django.contrib import admin

from .models import Country, Genre, Movie, Person, Role


class GenreInline(admin.TabularInline):
    model = Genre
    extra = 1


class RoleInline(admin.TabularInline):
    model = Role
    extra = 1
    autocomplete_fields = ("person",)


class PersonRoleInline(RoleInline):
    autocomplete_fields = ("movie",)


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = ("title", "genre_names", "directors", "country", "rating", "release_date", "is_most_watched")
    list_filter = ("is_most_watched", "country")
    list_per_page = 10
    search_fields = ("title",)
    readonly_fields = ("created_at",)
    inlines = (GenreInline, RoleInline)

    def get_queryset(self, request):
        # Without prefetch_related, each row needs its own API calls.
        return super().get_queryset(request).prefetch_related("country", "genres", "roles__person")

    @admin.display(description="genres")
    def genre_names(self, movie):
        return ", ".join(genre.name for genre in movie.genres.all())

    @admin.display
    def directors(self, movie):
        return ", ".join(role.person.name for role in movie.roles.all() if role.type == Role.Type.DIRECTOR)


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = ("name", "birth_date")
    search_fields = ("name",)
    ordering = ("name",)
    inlines = (PersonRoleInline,)


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ("name", "code")
    ordering = ("name",)
