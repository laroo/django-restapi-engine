# Example project: movies

Django admin for a movie API. You can create, change and delete movies, people and countries.

The API is a small [FastAPI](https://fastapi.tiangolo.com/) app in `api/main.py`, with data in memory. Restart it to
restore the original data.

## Models

- `Movie` has a foreign key to `Country`.
- `Genre` has a foreign key to `Movie` (one to many).
- `Role` connects `Movie` and `Person` (many to many). A person can be the director and an actor in the same movie.

The handlers are in `movies/api_handlers.py`. The foreign keys need `APIRouter` in `DATABASE_ROUTERS`, see
`config/settings.py`.

## Running example project

1. Create and activate a virtual environment

        python3 -m venv .venv
        source .venv/bin/activate

2. Install requirements

        pip install -r requirements.txt

3. Start the API

        uvicorn api.main:app --port 8100

4. In a second terminal, create the local SQLite database with an admin user, and start Django

        source .venv/bin/activate
        python manage.py migrate
        python manage.py loaddata admin_user
        python manage.py runserver

5. Take a look at:
    - Movies: <http://127.0.0.1:8000/>
    - Django admin: <http://127.0.0.1:8000/admin/> (log in with username `admin` and password `admin`)
    - API: <http://127.0.0.1:8100/docs>

Delete a movie in Django admin and check in the API that it is gone.

To use another port for the API, set `MOVIE_API_URL`, such as `MOVIE_API_URL=http://127.0.0.1:9000`.

## Tests

    python manage.py test

The tests start the API on a free port.
