# Cloud security design

Short notes on how HelpBot is protected, and the limits I accepted.

## Accounts and login

- **Passwords** are hashed with **Argon2**, a slow, salted password hash, and must be 12 to 128 characters. A failed login says "Invalid email or password" either way, so it doesn't reveal which emails have accounts.
- **Google sign-in** (OAuth 2.0 through Authlib) only accepts a **verified** Google email, and stores Google's ID, not a password.
- **Cookies** (session and "remember me") are `HttpOnly` and `SameSite=Lax`, and `Secure` (HTTPS only) in production. Checked on the live site.

## Requests

- **CSRF:** every form and `fetch` call that changes data sends a CSRF token (Flask-WTF). Logging out is a POST for the same reason.
- **Ownership:** cars are loaded with `get_own_vehicle`, which returns **404** for anyone else's car, so it doesn't even reveal that the car exists. Conversations are looked up by ID **and** user. Tests cover this.
- **XSS:** chat messages are shown with `textContent`, never `innerHTML`, and Jinja escapes everything else. All traffic uses HTTPS or TLS.

## Secrets

- Secrets live in `.env` locally (in `.gitignore`), in Render's environment settings in production, and in **Google Secret Manager** for the function. Production has its own keys.
- Each key has the least access available (for example, the Resend key can only send email), and budget limits on Google Cloud and OpenAI cap the cost if one is abused.

## Reminders endpoint and cloud function

- `GET /api/v1/reminders` returns owners' emails, so it needs a secret key in the `X-API-Key` header, compared with `hmac.compare_digest`. It **fails closed**: with no key configured, every request gets 401.
- The function **requires authentication**. Only the `reminders-scheduler` service account, which has just the **Cloud Run Invoker** role on this one function, can call it, using an OIDC token. Anyone else gets 403.

## Chat safety

Brakes, steering and suspension questions get a **fixed warning written in code**, not an LLM answer, so the model can't be talked into giving repair steps. Unknown cars get the warning too (fail closed), and once a chat has a warning, every later reply does. The page also locks the chat, but the server rule is the real block.

## MongoDB Atlas

### Database users and roles

Each database user on MongoDB Atlas has only the access it needs to do its job. There are two:

- **helpbot-ingest** has the built-in `readWrite` role on the `helpbot` database only. The ingestion script uses it to delete and re-insert a vehicle's manual sections and to create the text index, so it needs full read and write access. It is only used offline during development. Its password is kept in my local `.env` file and is never deployed.
- **helpbot-app** is the user the live app connects as. It has a custom role, `helpbotApp`, which can read `manual_sections` and `conversations`, and can insert, update and remove documents in `conversations` only.

The app uses a custom role instead of the built-in `readWrite` role because `readWrite` can drop collections. With `helpbotApp`, an attacker who compromised the app still could not change the manual data or drop any collections but can still read or delete `conversations`. I tested this: an insert into `manual_sections` as helpbot-app is rejected with "user is not allowed to do action [insert] on [helpbot.manual_sections]".

There is no admin database user. The cluster is managed through my Atlas account login, which uses MFA.

### Network access

During development my home IP kept changing, which broke the connection, so I added `0.0.0.0/0` (allow any IP) as a temporary entry. For production I kept it as a permanent entry, which my tutor agreed was acceptable for this coursework. Render's free tier has no fixed outbound IP, and the IPs it does use are shared with other Render customers, so allowing only those would only partly help. Render's outbound IPs are already in the list, so removing `0.0.0.0/0` later is a single change.

This removes one layer of protection: if the connection string leaked, the IP list would not stop an attacker. What still protects the data is the least-privilege `helpbot-app` user, its strong password and TLS. For a real launch I would use a host with a static IP or private networking and remove `0.0.0.0/0`.

### Security contact and patching

MongoDB Atlas has a security contact email set in Organization Settings. Atlas is a managed service, so MongoDB applies security patches to the cluster itself. The contact email means I am notified about security incidents and vulnerabilities that affect the project, so I can respond quickly, for example by rotating database credentials.

## Known limits

- **No rate limiting** on login or chat. The budget limits are the backstop; Flask-Limiter would be next.
- **Atlas allows any IP** (see above).
- **The LLM may ignore** prompt instructions, but the safety warning doesn't depend on it.
- **Account deletion** can't be one transaction across both databases, so the chat history is deleted first: a failure can leave an account without chats, never chats without an account.
