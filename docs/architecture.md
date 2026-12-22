# System architecture

## System design

HelpBot is a Flask app with layers. A request passes through them like this:

```
Browser ──► views/ or api/   (routes: take the request, return HTML or JSON)
                 │
                 ▼
            services/        (business logic: rules and calculations)
                 │
        ┌────────┴────────┐
        ▼                 ▼
    models/            nosql/
 (SQL via SQLAlchemy)  (MongoDB repositories)
```

## Deployed system

```
                         Render (PaaS)
Browser ──HTTPS──► Flask app in a Docker container (gunicorn)
                      │            │             │
                      ▼            ▼             ▼
               Neon Postgres  MongoDB Atlas   OpenAI API
                  (DBaaS)        (DBaaS)        (SaaS)

Cloud Scheduler ──► send-reminders function ──► GET /api/v1/reminders
   (weekly)         (Google Cloud Run, FaaS)  ──► Resend API ──► email
```

## Technology stack

| Layer | Choice |
|---|---|
| App | Python, Flask, Jinja templates, plain CSS and JavaScript |
| SQL | Neon Postgres, SQLAlchemy, Flask-Migrate |
| NoSQL | MongoDB Atlas, PyMongo |
| Security | Flask-Login, Argon2, Flask-WTF (CSRF), Authlib (Google sign-in) |
| APIs | OpenAI (`gpt-4o-mini`), Resend (email) |
| Hosting | Render (Docker), Google Cloud Run functions, Cloud Scheduler |
| Testing | pytest, Git and GitHub |

## Cloud deployment and service models

- **Deployment model: public cloud.** No servers of my own, and free tiers. The data sits with third parties, so I chose European regions (Neon in London, the function in Frankfurt) for GDPR.
- **Service models:** Render is **PaaS** (I supply the container, Render runs it). The reminder function is **FaaS** (it only runs when called). Neon and Atlas are **DBaaS**. OpenAI and Resend are **SaaS** APIs.
- **Trade-off:** a virtual machine (**IaaS**) would give a fixed IP and no sleeping, but I would have to manage the operating system, patching and TLS myself.

## Conventions used

This project follows some conventions from the Flask docs, plus common full-stack conventions I chose myself to organise the code.

### Flask docs conventions

**Application factory** ([docs](https://flask.palletsprojects.com/en/latest/patterns/appfactories/))
Instead of creating the app at the top of `helpbot/__init__.py`, the app is built inside a function, `create_app()`. This means I can create several instances with different configurations, for example one each for testing, development and production. In the tests, every test gets a fresh app and an in-memory database.
Trade-off: it adds complexity, and `app` no longer exists at import time, which is why blueprints and unbound extensions are needed. For a project this size I think that is worth it.

**Blueprints** ([docs](https://flask.palletsprojects.com/en/latest/blueprints/))
A blueprint is a bundle of routes for one area of the site. This project has blueprints such as `auth`, `vehicles` and `chat`. They group related code together instead of putting every route in one file, and they let routes be defined before the app exists.
Trade-offs: more files, and route names gain a prefix (`url_for("vehicles.add")`). A blueprint that is not registered in `create_app()` simply doesn't exist, and the result is a 404 with no other clue. Flask also has no way to unregister a blueprint once it is registered.

**Unbound extensions** ([docs](https://flask.palletsprojects.com/en/latest/patterns/appfactories/#factories-extensions))
Extension objects such as `db` and `login_manager` are created without an app at the top of `extensions.py`, because the app doesn't exist yet. `create_app()` then binds each one by calling `init_app(app)` through `init_extensions(app)`. Because `extensions.py` imports nothing from the app, any file can import `db` without causing circular imports, and all extensions live in one place.
Trade-off: there is an extra setup step, and forgetting `init_app` causes "working outside of application context" errors.

**Config file** ([docs](https://flask.palletsprojects.com/en/latest/config/))
`config.py` has a shared `Config` base class and one subclass per environment, selected by name through `config_by_name`. The base class reads secrets and connection strings (database URLs, API keys, the Google OAuth credentials) from environment variables loaded from `.env`, so none are committed to version control. It also sets `SESSION_COOKIE_HTTPONLY` and `SESSION_COOKIE_SAMESITE = "Lax"` for every environment.
- Development: `DEBUG = True`.
- Testing: `TESTING = True`, an in-memory SQLite database so tests are fast and isolated, and CSRF protection switched off so tests can submit forms without a token.
- Production: `SESSION_COOKIE_SECURE = True`, so the session cookie is only sent over HTTPS.
Trade-offs: a setting added to one class is easy to forget in another, and disabling CSRF in tests means the CSRF check itself isn't exercised by them.

**Templates and static files** ([docs](https://flask.palletsprojects.com/en/latest/templating/))
The `templates/` and `static/` folders sit inside the `helpbot` package, which is where Flask looks by default, so no extra configuration is needed. Pages extend a shared `layout.html`.

**Migrations folder** ([docs](https://flask-migrate.readthedocs.io/))
Created by Flask-Migrate. Each file in `versions/` is one step in changing the SQL schema, with an upgrade and a downgrade, so a schema change can be reversed if it causes a problem. It tracks the structure of the tables, not the data inside them.
Trade-off: generated files need reviewing before they are applied.

**Tests folder** ([docs](https://flask.palletsprojects.com/en/latest/testing/))
`conftest.py` holds shared pytest fixtures. The `app` fixture builds a new app through the factory with the testing config and an in-memory database, `client` acts as a fake browser, and `seeded` loads the vehicle reference data for tests that need it. Test files are named `test_<area>.py`.


## Common full-stack conventions

**Services layer**
Routes in `views/` only take a request and return a response. The logic behind the responses lives in `services/`. This keeps routes short and gives the business rules their own home, and it lets me test the logic without making a web request.
Trade-off: following one process from start to finish means reading across more files. It was worth it here because the vehicle matching logic is extensive and would have cluttered the route files.

**NoSQL repositories**
`nosql/` holds a small set of functions, such as adding and getting chat messages, that wrap the raw MongoDB calls. It is the only code that touches MongoDB other than `scripts/ingest_manual.py` that seeds the database. A change to how MongoDB data is structured only affects this folder, and the functions are easy to replace with fakes in tests.
Trade-off: it is an extra layer to write, and if the database never changes it could be wasted effort. I chose it to make a future redesign or swap cheaper.

**Versioned API**
The JSON API is a single blueprint at `/api/v1`, split into modules by resource. The version number means a future `/api/v2` could change behaviour without breaking anything still using v1.
Trade-off: a little structure up front for a benefit that may never be needed, especially if only my own front end uses the API.

**Scripts**
`scripts/` holds standalone tools that run outside Flask. `ingest_manual.py` splits a Haynes manual PDF into sections and loads them into MongoDB. They sit outside the package because they are one-off data jobs, not part of serving requests.

**Cloud functions**
`cloud_functions/` holds serverless functions that are deployed separately from the Flask app, each with its own `main.py` and `requirements.txt`.
Trade-off: a separate deployment to manage and keep in sync with the app.

**Grouping by layer**
I grouped files by layer (all views together, all models together) so I can tell what a folder does at a glance. I have used this structure before, so the learning curve was small, and it is widely used, so other developers can find their way around quickly.
Trade-off compared with grouping by feature: following one process means switching between folders. Grouping by feature could also reduce merge conflicts when several developers work on different features, and it tends to scale better as an app grows.