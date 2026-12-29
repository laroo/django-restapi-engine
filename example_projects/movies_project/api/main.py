"""
Movie API with data in memory. It knows nothing about Django. A restart restores the data of data.json.

List endpoints support:
- filters on each field: ?countryId=1&isMostWatched=true. Repeat a field to match one of the values: ?id=1&id=2
- text search: ?titleContains=dark
- sorting: ?sort=-rating,title
- paging: ?offset=10&limit=5
"""

import json
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field

app = FastAPI(title="Movie API", description=__doc__)

DATA_FILE = Path(__file__).parent / "data.json"
RESERVED_PARAMS = {"sort", "offset", "limit"}


class Country(BaseModel):
    name: str
    code: str = Field(min_length=2, max_length=2)


class Movie(BaseModel):
    title: str
    description: str
    rating: int = Field(ge=0, le=10)
    countryId: int
    releaseDate: date
    isMostWatched: bool = False
    createdAt: datetime


class Genre(BaseModel):
    movieId: int
    name: str


class Person(BaseModel):
    name: str
    birthDate: date | None = None


class Role(BaseModel):
    movieId: int
    personId: int
    type: Literal["actor", "director"]
    character: str | None = None


RESOURCES: dict[str, type[BaseModel]] = {
    "countries": Country,
    "movies": Movie,
    "genres": Genre,
    "people": Person,
    "roles": Role,
}
# Field -> the resource that it refers to
REFERENCES = {"countryId": "countries", "movieId": "movies", "personId": "people"}

db: dict[str, dict[int, dict[str, Any]]] = {}


def load_data() -> None:
    for name, rows in json.loads(DATA_FILE.read_text()).items():
        model = RESOURCES[name]
        db[name] = {row["id"]: {"id": row["id"], **model(**row).model_dump(mode="json")} for row in rows}


def validate(model: type[BaseModel], data: dict[str, Any]) -> dict[str, Any]:
    row = model(**data).model_dump(mode="json")
    for field, resource in REFERENCES.items():
        if field in row and row[field] not in db[resource]:
            raise HTTPException(422, f"{field} {row[field]} does not exist")
    return row


def matches(row: dict[str, Any], name: str, values: list[str]) -> bool:
    if name not in row and name.endswith("Contains"):
        text = str(row.get(name.removesuffix("Contains"), "")).lower()
        return all(value.lower() in text for value in values)
    if name not in row:
        raise HTTPException(400, f"Unknown filter: {name}")
    value = row[name]
    return (str(value).lower() if isinstance(value, bool) else str(value)) in values


def add_resource(name: str, model: type[BaseModel]) -> None:
    def get_row(pk: int) -> dict[str, Any]:
        if pk not in db[name]:
            raise HTTPException(404, f"{model.__name__} {pk} does not exist")
        return db[name][pk]

    @app.get(f"/{name}", tags=[name])
    def list_rows(
        request: Request,
        sort: str = "id",
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int | None, Query(ge=0)] = None,
    ) -> dict[str, Any]:
        rows = list(db[name].values())
        for param in set(request.query_params) - RESERVED_PARAMS:
            values = request.query_params.getlist(param)
            rows = [row for row in rows if matches(row, param, values)]
        for field in reversed(sort.split(",")):
            # Empty values come first
            rows.sort(
                key=lambda row: ((value := row[field.removeprefix("-")]) is not None, value),
                reverse=field.startswith("-"),
            )
        return {"total": len(rows), "items": rows[offset:][:limit]}

    @app.get(f"/{name}/{{pk}}", tags=[name])
    def get(pk: int) -> dict[str, Any]:
        return get_row(pk)

    @app.post(f"/{name}", tags=[name], status_code=201)
    def create(data: model) -> dict[str, Any]:  # type: ignore[valid-type]
        pk = max(db[name], default=0) + 1
        db[name][pk] = {"id": pk, **validate(model, data.model_dump())}  # type: ignore[attr-defined]
        return db[name][pk]

    @app.put(f"/{name}/{{pk}}", tags=[name])
    def update(pk: int, data: model) -> dict[str, Any]:  # type: ignore[valid-type]
        get_row(pk).update(validate(model, data.model_dump()))  # type: ignore[attr-defined]
        return db[name][pk]

    @app.delete(f"/{name}/{{pk}}", tags=[name], status_code=204)
    def delete(pk: int) -> None:
        get_row(pk)
        for field, resource in REFERENCES.items():
            if resource == name and any(row.get(field) == pk for rows in db.values() for row in rows.values()):
                raise HTTPException(409, f"{model.__name__} {pk} is in use")
        del db[name][pk]


load_data()
for resource_name, resource_model in RESOURCES.items():
    add_resource(resource_name, resource_model)
