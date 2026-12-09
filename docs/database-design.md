# Database design

Two cloud databases: **Neon Postgres** (SQL) and **MongoDB Atlas** (NoSQL).

## Entity-relationship diagram

```text
NEON POSTGRES (SQL)

+------------------------------+          +------------------------------+          +------------------------------+
|            users             |          |        vehicle_ranges        |          |      service_schedules       |
+------------------------------+          +------------------------------+ 1      * +------------------------------+
| id (PK)                      |          | id (PK)                      |----------| id (PK)                      |
| email (UK)                   |          | make                         |          | range_id (FK)                |
| google_sub (UK)              |          | models (json)                |          | name                         |
| password_hash                |          | trims (json)                 |          +------------------------------+
+------------------------------+          | trim_rules (json)            |
          | 1                             | options (json)               |               | 1            | 1
          |                               +------------------------------+               |              |
          |                                    | 1       | 1                             |              |
          |              +---------------------+         |         +---------------------+              |
          | *            | *                             | *       | *                                  | *
+------------------------------+          +------------------------------+          +------------------------------+
|           vehicles           |          |       vehicle_variants       |          |        schedule_items        |
+------------------------------+ *   0..1 +------------------------------+          +------------------------------+
| id (PK)                      |----------| id (PK)                      |          | id (PK)                      |
| user_id (FK)                 |          | range_id (FK)                |          | schedule_id (FK)             |
| range_id (FK)                |          | schedule_id (FK)             |          | task                         |
| variant_id (FK, nullable)    |          | engine_cc (json)             |          | manual_section -> Mongo      |
| options (json)               |          | tyre_pressures_cold (json)   |          +------------------------------+
+------------------------------+          +------------------------------+


MONGODB ATLAS (NoSQL) - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -

+------------------------------+          +------------------------------+
|   conversations (planned)    |          |       manual_sections        |
+------------------------------+          +------------------------------+
| _id (PK)                     |          | _id (PK)                     |
| user_id -> users             |          | vehicle_id -> vehicle_ranges |
| vehicle_id -> vehicles       |          | chapter, section             |
| messages[] (embedded)        |          | title                        |
+------------------------------+          | difficulty (1-5)             |
                                          | pages[]                      |
                                          | text (unstructured)          |
                                          +------------------------------+
```

Key:

- `1` and `*` show the cardinality at each end of a line: one and many. `0..1` means zero or one (a vehicle's variant is null until it is confirmed).
- Every line is a foreign key that Postgres enforces.
- `->` marks a reference between Postgres and MongoDB. Nothing enforces it, so it has no line.
- `(json)` columns hold semi-structured data; `text` in `manual_sections` is unstructured.
- Only the key columns are shown.

## What goes where, and why

| Data | Store | Kind |
| --- | --- | --- |
| Users, their vehicles | Postgres | Structured |
| Ranges, variants, schedules, schedule items | Postgres | Structured, with JSON columns |
| Manual sections (394 for the Golf Mk2) | MongoDB | Unstructured text, semi-structured metadata |
| Conversations (planned, R7) | MongoDB | Semi-structured |

- **Rule:** data that other rows point at, or that must stay consistent, goes in Postgres. Large, irregular data that is read as a whole goes in MongoDB.
- **Postgres** enforces foreign keys and constraints: unique lower-case email, at least one login method per user, a valid gearbox, mileage of 0 or more.
- **What's due (R3)** is a join: vehicle → variant → schedule → items.

## Postgres decisions

- **`vehicle_ranges` table.** Range facts (make, trims, option questions) belong to the whole range. Storing them on every variant would repeat them five times for the Mk2, so copies could disagree: an update anomaly. The table also gives `range_id` a foreign key target. The app now reads vehicle data only from the database; the JSON files only seed it.
- **JSON columns** (trims, trim rules, options, engine sizes, tyre pressures). They are nested, always read as a whole, and nothing points into them. A fully normalised version needed six tables, so it was rejected as too much for no benefit. **Trade-off:** Postgres can't check what's inside JSON, so the seed command and tests have to.
- **Keys.** Reference data uses readable IDs from the seed files (`vw_golf_mk2_8v_post85`), so re-seeding updates rows in place. User data uses database-generated integers.
- **Normalisation.** The tables are 3NF except: (1) the JSON columns aren't atomic; (2) `vehicles.range_id` can also be reached through `variant_id`. It is kept because `variant_id` is null until the variant is matched.

## MongoDB decisions

- **`manual_sections`:** one document per manual section, e.g. `_id: "vw_golf_mk2:1:18"` (range : chapter : section), with `title`, `difficulty`, `pages` and `text`. Text length varies from a few lines to several pages, and some fields are missing on some sections. The app only does text search and fetch by ID. A text index weights titles 10 times more than body text. The app can only read the collection (`helpbot-app` role).
- **`conversations`** (planned): one document per conversation with `user_id`, `vehicle_id` and an embedded `messages` array. Messages vary in shape: only assistant messages have a warning level and the sections used. A conversation is shown as one read and grows with one `$push`. A separate messages collection is only worth it for very long chats or cross-chat search.

## The cost of two stores

- These references aren't enforced: `schedule_items.manual_section` => `manual_sections._id`, `manual_sections.vehicle_id` => `vehicle_ranges.id`, and `conversations.user_id`/`vehicle_id` => Postgres. No transaction covers both stores.
- **R8 delete order:** MongoDB conversations first, then Postgres vehicles and user in one transaction. If Postgres fails, the account still exists and the user can retry. The other order could leave personal data with no account linked to it.

## Alternatives

- **Everything in Postgres** (full-text search, `jsonb`): foreign keys and transactions everywhere, and a simpler R8. Not chosen because the brief needs NoSQL and the manual and chats are document-shaped. This is the strongest alternative.
- **Neon over Supabase:** database branches follow Git branches. **Atlas over Firestore:** free tier and a built-in text index.
