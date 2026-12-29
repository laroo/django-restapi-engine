from __future__ import annotations

from django.core import checks
from django.db import models


class APIManager(models.Manager):
    def get_queryset(self):
        queryset = super().get_queryset()
        # Keep the connection of db_manager("other")
        return queryset if self._db else queryset.using(self.model.using)


class APIModel(models.Model):
    """
    Model that always uses the connection in `using`.

    A subclass with its own Meta must extend `APIModel.Meta`. Otherwise Django creates a table for it.
    """

    using: str | None = None

    objects = APIManager()

    class Meta:
        abstract = True
        managed = False

    def save(self, *args, **kwargs):
        # Django < 6.0 accepts "using" as the third positional argument.
        if len(args) < 3 and kwargs.get("using") is None:
            kwargs["using"] = self.using
        return super().save(*args, **kwargs)

    def delete(self, using=None, keep_parents=False):
        return super().delete(using=using or self.using, keep_parents=keep_parents)

    @classmethod
    def check(cls, **kwargs):
        errors = super().check(**kwargs)
        if not cls.using:
            errors.append(checks.Error("'using' is not set.", obj=cls, id="django_restapi_engine.E001"))
        if cls._meta.managed:
            errors.append(
                checks.Warning(
                    "Django manages a table for this API model.",
                    hint="Use 'class Meta(APIModel.Meta)'.",
                    obj=cls,
                    id="django_restapi_engine.W001",
                )
            )
        return errors
