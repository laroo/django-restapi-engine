from django.db import models

from django_restapi_engine.models import APIModel


class Todo(models.Model):
    id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=200)
    completed = models.BooleanField(default=True)

    class Meta:
        managed = False


class Task(APIModel):
    using = "router"

    title = models.CharField(max_length=200)
    user = models.ForeignKey("auth.User", on_delete=models.DO_NOTHING, db_constraint=False)
    created = models.DateTimeField(null=True)
    labels = models.JSONField(default=list)


class Note(APIModel):
    using = "router"


class Comment(APIModel):
    using = "router"

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="comments")
    text = models.CharField(max_length=200)


class Unregistered(APIModel):
    using = "router"
