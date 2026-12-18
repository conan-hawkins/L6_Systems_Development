# HelpBot

An AI-powered help desk chatbot built with Flask. It talks to the OpenAI
API, stores users and conversations in a SQL database (Postgres on Neon)
and chat messages in a NoSQL database (MongoDB Atlas).

## Project structure

```
helpbot/              Flask application package
  __init__.py         application factory (create_app)
  config.py           configuration classes
  extensions.py       SQLAlchemy, login manager, CSRF
  views/              HTML page blueprints (main, auth, chat, admin)
  api/                REST API blueprint (/api/v1)
  models/             SQL models (SQLAlchemy)
  nosql/              MongoDB repositories
  services/           business logic and OpenAI wrapper
  templates/          Jinja templates
  static/             CSS and JavaScript
cloud_functions/      serverless functions deployed separately
tests/                pytest unit tests
docs/                 architecture, database, security and deployment docs
```

## Setup

Install the application before trying to run it.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -e ".[dev]"
copy .env.example .env          # then fill in your keys
```

## Run

The `--app` option tells Flask where to find the application factory:

```
flask --app helpbot run --debug
```

## Test

```
pytest
```

## AI use acknowledgement

AI (Claude) was used to generate the initial project structure, as
permitted under Tier 2 of the coursework brief. `CLAUDE.md` records the
rules Claude Code follows when working in this repository.

**R1 user accounts (Nov 2026).** I wrote the User model, forms, auth
routes, templates, migrations and tests. Claude Code was used to:

- research Neon setup (pooled and direct connections, scale to zero,
  free-tier limits) and suggest the branch workflow;
- review my code and identify errors, including a check that returned
  strings instead of `False` (which would have let wrong passwords log in),
  a missing `form` in a template, and a test that never reached the
  duplicate-email check;
- suggest the security design (Argon2id, lowercase-email constraint,
  POST-only logout, generic login error).

**Google sign-in (Nov 2026).** Claude Code guided the setup 
(Google Cloud OAuth client, Authlib, a Neon branch for the feature). 
Claude helped me write the `oauth.register` call,
the check-constraint lines in the migration, the
`google_callback` logic (token error handling, email verification, the
find, link or create flow).
It also helped debug wrong route paths, a mis-indented `return`. 
I chose to link Google sign-in to existing password accounts only when 
Google reports the email as verified.

**R2a vehicle reference data (Nov 2026).** Claude Code suggested the
three-table design (service schedules, schedule items, vehicle variants). 
It gave the skeleton of `commands.py` (imports, `@click.command`, `DATA_DIR`), 
the `app.cli.add_command` registration line, and an outline of the upsert
logic and the three seed tests. I wrote the models, the seed logic and
the tests from that outline. Claude reviewed my code and identified
errors: wrong column types (`ScheduleItem.id`, `engine_cc`,
`oil_capacity_litres`).

**R2b user vehicles (Nov 2026).** I used Claude (through Claude Code and
the Claude chat app) in two ways:

- **Step-by-step guidance.** Claude suggested the `vehicles` table
  design, the variant matching rules, the `VehicleForm` fields and the
  dynamic option questions. It then walked me through building the
  `Vehicle` model, `VehicleForm`, the variant matching service, the add
  page and the tests one step at a time. I wrote the code for each step.
- **Suggested improvements.** Once a part worked, Claude reviewed it and
  suggested improvements, which I made. It identified errors including
  validators defined outside the form class, option fields added inside
  `__init__`, and a first edit page that skipped the matching (so a car
  with build year 15 could be saved). It also reviewed how car-specific
  the matching is.

I wrote the "My cars" page, the ownership check (`get_own_vehicle`), the
form pre-filling and the ownership tests, and moved the add page's checks
into a shared helper for the edit page. I tested in the browser and found
usability problems: option questions showing for the wrong range, the
engine list not following the trim, unclear matching errors and impossible
build years. Claude suggested fixes and I made the changes. I chose to
keep the form short (progressive profiling), with gearbox still required.

**Vehicle ranges table (Dec 2026, issue #22).** I decided the app should
read vehicle data only from the database, with the JSON files used only to
seed it. Claude first suggested normalising the
range data to 3NF (six tables). I decided that was too complex for this
unit and chose one table with JSON columns as semi-structured data. I renamed a column, family to range_id to be more descriptive. 

- **Suggested improvements.** The `VehicleRange` model was debugged by claude, same as migration, seed changes, and database-backed `vehicle_catalogue.py`.

**Database design notes (Dec 2026, issue #24).** I drew the first ERD in
`docs/database-design.md`; Claude corrected its relationships and layout.
Claude drafted the design notes from my code and planning document and cut
them down to the points the marking criteria reward. I then rewrote the
notes in my own words. Claude only checked the facts, and where something
was wrong it asked me questions rather than giving me the wording (for
example, I had the `range_id` duplication the wrong way round, and first
credited the foreign keys instead of `match_variants` for keeping it
consistent).

**R3 service due (Dec 2026, issue #21).** I wrote `service_due.py`
(`add_months`, `next_due`, `due_status`, `applies` and `due_items`) and
chose the baseline rule: if there is no service history, the item counts
as overdue. Claude reviewed each function and identified errors, including
`applies` using attributes the model doesn't have, `next_due` crashing when
there was no last service, and `due_status` returning "not_due" when it
could not tell. I wrote the tests and cut the planned list down to the ones
that cover the main rules.

**Chat with safety rules (Dec 2026, issue #26).** I wrote the manual
search, the safety check, the conversation store, the OpenAI call, the
prompt, `send_message`, the chat page and the tests. Claude walked me
through each part one step at a time: the MongoDB connection 
(`init_mongo` and `get_db`), and skeletons for the API endpoint, 
the chat JavaScript and the two tests (which I filled in).
Claude reviewed my code and identified errors, including the safety check
treating unknown car ranges as safe, an OpenAI client created outside the
app context, and a name clash. Claude explained why weak search matches
caused a false brake warning on a turbo question and suggested a minimum 
search score, which I added.

**R8 delete account (Dec 2026, issue #28).** I wrote `delete_conversations`,
`delete_account`, the `DELETE /api/v1/account` endpoint, the delete button
and its JavaScript. Claude suggested the order (MongoDB first, then vehicles
before the user because of the foreign key, in one commit). Claude reviewed 
my code and identified errors, including a delete that ran twice so the count 
was always 0, a name clash between the endpoint and the service function, and
a CSRF token name that didn't match the HTML. It also pointed out that the
test could pass even if my car was never added, so I added a check before
the delete. I tested the button in the browser with a throwaway account.

**R3 reminders endpoint (Dec 2026, issue #30).** Claude suggested one
endpoint for the cloud function instead of the per-car endpoint in my
plan, protected by a secret key. I wrote the test, and checked the 
output against real data.

**R4 reminder emails (Dec 2026, issue #32).** Claude identified a bug 
that one refused email in build_email would stop all the others, and I 
added a try/except to fix this. Claude also fixed a crash in my email 
formatting when a due date was missing.I tested it locally and received 
the reminder email.

**Deployment (Dec 2026, issue #34).** Claude gave step-by-step console
instructions for Render, Google Cloud and Cloud Scheduler, and helped me
debug the failed deploys from the logs (the migration running against the
dev database, the missing secret permission, and the missing requirements).
Claude helped me draft `docs/deployment.md` from the steps I did; I checked it
against the Render, Atlas and Resend consoles and corrected it. I chose to
send reminders weekly instead of daily to avoid repeat emails. I also used
Claude to help with formatting the markdown.