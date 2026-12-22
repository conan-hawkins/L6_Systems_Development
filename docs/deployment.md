# Deployment

How HelpBot is deployed, step by step, so it can be repeated.
No secret values are in this file: every key lives only in the host's
settings or in Google Secret Manager.

## What runs where

| Part | Service | Notes |
|---|---|---|
| Web app (Flask + gunicorn) | Render, free Docker web service | Built from the `main` branch with the `Dockerfile`. Sleeps when idle, about 1 minute to wake. |
| SQL database | Neon Postgres, `production` branch | Separate branch from `dev`, so testing never touches live data. |
| NoSQL database | MongoDB Atlas | Holds the manual sections and conversations. |
| Reminder function | Google Cloud Run function `send-reminders`, region `europe-west3` (Frankfurt) | European region (GDPR). Neon is in London (`aws-eu-west-2`). |
| Schedule | Google Cloud Scheduler job | Mondays 08:00 UK time. |
| Email | Resend | Sends from `onboarding@resend.dev` (no own domain). |

```
Cloud Scheduler --(OIDC token)--> send-reminders function
    --(X-API-Key)--> Render app: GET /api/v1/reminders --> Neon
    --> Resend --> owner's inbox
```

## 1. Release

Deploy only from `main`, after the normal flow in `CONTRIBUTING.md`:

1. Merge `dev` into `staging`, then `staging` into `main` (merge commits).
2. Tag the release, for example `git tag v1.0.0` and `git push origin v1.0.0`.

## 2. Production SQL database (Neon)

1. In the Neon console, create a branch called `production` and copy its
   **direct** (not pooled) connection string. Change the start to
   `postgresql+psycopg://`.
2. Run the migrations and the seed against it from a local terminal.
   Set **both** variables, because `migrations/env.py` uses
   `DATABASE_URL_DIRECT` first, and the one in `.env` points at `dev`:

   ```powershell
   $env:DATABASE_URL = "<production direct string>"
   $env:DATABASE_URL_DIRECT = "<production direct string>"
   flask --app helpbot db upgrade
   flask --app helpbot seed-vehicles
   Remove-Item Env:DATABASE_URL, Env:DATABASE_URL_DIRECT
   ```

3. Check the line `Running migrations against host: ...` shows the
   **production** endpoint before trusting the result.

## 3. MongoDB Atlas

1. The app uses the existing cluster and the `helpbot-app` database user,
   which has only the custom role `helpbotApp` and is limited to this one
   cluster. Loading the manual uses a separate user, `helpbot-ingest`
   (`readWrite@helpbot`), which the app never uses.
2. Network Access: Render's outbound IPs (Render dashboard, service,
   **Connect**, **Outbound**) are in the IP Access List.
3. `0.0.0.0/0` is also still allowed, because Render's free tier shares its
   IPs with other customers. Removing that entry is the first step for a
   real launch (see "Known limits").
4. A fresh cluster would also need the manual sections loaded with
   `scripts/ingest_manual.py`.

## 4. Web app on Render

1. Render dashboard, **New**, **Web Service**, connect the GitHub repository
   (access to this one repository only).
2. Settings:
   - Branch: `main`
   - Runtime: **Docker** (uses the `Dockerfile`, which runs
     `gunicorn "helpbot:create_app('production')"` on Render's `$PORT`)
   - Instance type: Free
3. **Environment** tab, add (values never committed):

   | Variable | Value |
   |---|---|
   | `SECRET_KEY` | new random value for production (`python -c "import secrets; print(secrets.token_urlsafe(32))"`) |
   | `DATABASE_URL` | Neon `production` connection string (`postgresql+psycopg://...`) |
   | `MONGO_URI` | Atlas connection string for `helpbot-app` |
   | `OPENAI_API_KEY` | OpenAI key (monthly budget limit set in OpenAI billing) |
   | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Google OAuth client |
   | `REMINDERS_API_KEY` | new random value for production, made the same way as `SECRET_KEY` |

4. Deploy, and wait for the service to show **Live**.

## 5. Google sign-in

In Google Cloud console, **APIs & Services**, **Credentials**, the OAuth
client, **Authorised redirect URIs**, add:

```
https://helpbot-4jmq.onrender.com/auth/google/callback
```

Keep the localhost URI for local development.

## 6. Reminder function (Google Cloud)

All in the same Google Cloud project as the OAuth client.

1. **Billing and budget.** Link a billing account. Billing, **Budgets &
   alerts**, create a budget of £5 for the whole billing account, with
   email alerts at 50%, 90% and 100% (alert only, no spend cap).
2. **APIs.** Enable Cloud Run Admin, Cloud Build, Cloud Scheduler and
   Secret Manager.
3. **Secrets.** Security, **Secret Manager**, create:
   - `reminders-api-key`: the **same** production `REMINDERS_API_KEY` as in Render.
   - `resend-api-key`: a Resend key with **sending access** only.
4. **Let the function read only these secrets.** On each secret,
   **Permissions**, grant the function's service account
   (`<project number>-compute@developer.gserviceaccount.com`) the role
   **Secret Manager Secret Accessor**.
5. **Create the function.** Cloud Run, **Write a function**:
   - Service name `send-reminders`, region `europe-west3`, runtime Python 3.12.
   - Authentication: **Require authentication**.
   - Variables & Secrets: `APP_URL` = `https://helpbot-4jmq.onrender.com`
     (no slash at the end); `REMINDERS_API_KEY` and `RESEND_API_KEY` as
     secrets, version `latest`.
   - In the editor, paste `cloud_functions/send_reminders/main.py` and
     `requirements.txt`, set the entry point to `send_reminders`, then
     **Save and redeploy**.
6. **A caller account for the scheduler.** IAM & Admin, **Service
   Accounts**, create `reminders-scheduler` with **no project roles**. On
   the Cloud Run services list, tick `send-reminders`, **Permissions**,
   add `reminders-scheduler@<project id>.iam.gserviceaccount.com` with the
   role **Cloud Run Invoker**.
7. **Schedule.** Cloud Scheduler, **Create job**:
   - Name `send-reminders-daily` (it runs weekly; the name was kept),
     region `europe-west3`.
   - Frequency `0 8 * * 1` (Mondays 08:00), time zone Europe/London.
   - Target HTTP, method POST, URL = the function URL.
   - Auth header **Add OIDC token**, service account `reminders-scheduler`,
     audience = the function URL.
   - Max retry attempts `0`, attempt deadline `3m`.

## 7. Checks after deploying

| Check | Expected |
|---|---|
| Open the site, `/auth/login` | 200 |
| `GET /api/v1/reminders` with no `X-API-Key` | 401 |
| Session cookie | `Secure; HttpOnly; SameSite=Lax` |
| Register, add a car, set a last service, ask a chat question | All work |
| Sign in with Google | Works |
| Call the function URL with no token | 403 |
| Cloud Scheduler, **Force run** | Success, and the reminder email arrives |

## Why some settings were chosen

- **Weekly, not daily.** The function sends every due item each run and
  keeps no record of what it sent, so daily would repeat the same email.
- **No retries.** A retry would re-send emails that already went out.
- **3 minute deadline, 90 second request timeout.** Render can take about
  a minute to wake from sleep.

## Known limits

- Atlas still allows `0.0.0.0/0`. A real launch would allow only the
  host's IPs, or use a host with a static IP or private networking.
- Resend can only send to the account owner's address until a domain is
  verified.
- The function code is pasted into the Cloud console, not deployed from
  Git, so it must be updated by hand when `main.py` changes.
- Free Render sleeps, so the first visit after a quiet period is slow.
