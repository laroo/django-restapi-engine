from django.db import models

from django_restapi_engine.models import APIModel


class Todo(APIModel):
    # https://jsonplaceholder.typicode.com/todos
    using = "restapi"

    id = models.AutoField(primary_key=True)
    user_id = models.IntegerField(default=0)
    title = models.CharField(max_length=200)
    completed = models.BooleanField(default=True)
