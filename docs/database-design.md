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

| Data | Store | Type |
|--------|--------|--------|
| Users, vehicles | Postgres | Structured |
| Ranges, variants, schedules, schedule items | Postgres | Structured with JSON columns |
| Manual sections | MongoDB | Unstructured text with semi-structured metadata |
| Conversations (R7, planned) | MongoDB | Semi-structured |

- Data that other records depend on, or that must remain consistent, is stored in **Postgres**.
- Large, irregular, document-shaped data is stored in **MongoDB**.
- The **R3 "What's Due"** feature uses joins between vehicles, variants, schedules, and schedule items.

## Postgres decisions

- **`vehicle_ranges`** stores data shared by all variants within a range, avoiding duplication and update anomalies. It also provides a foreign key target for `range_id`.
- **JSON columns** store nested data such as trims, trim rules, options, engine sizes, and tyre pressures. These values are always read as a whole, so normalising them into separate tables would add complexity with little benefit. **Trade-off:** Postgres cannot enforce constraints inside JSON values, so validation must be handled by the seed process and tests.
- **Keys:** reference data uses readable IDs from the seed files (for example, `vw_golf_mk2_8v_post85`), allowing `flask seed-vehicles` to update rows in place when data changes rather than creating duplicates. User data uses generated integer IDs.
- **Normalisation:** the schema is mostly in 3NF. The main exceptions are the JSON columns and the duplication of `range_id` in `vehicles`. When `variant_id` is null, `range_id` identifies the vehicle range. Once a variant is matched, the range can also be reached through `variant_id`, but `range_id` is retained because vehicles are initially identified at range level before variant matching. **This creates a risk that the two values could disagree, but `match_variants` only selects variants from the vehicle's stored range, preventing inconsistent combinations from being created.**

## MongoDB decisions

- **`manual_sections`** stores one document per manual section, containing metadata and unstructured text. Manual sections vary from a few lines to several pages and some fields are optional, making them a good fit for MongoDB. A weighted text index prioritises titles over body text during searches.
- **`conversations`** (planned) stores one document per conversation with an embedded messages array. Message structures vary, and conversations are normally read and updated as a single document. A separate messages collection would only be worthwhile for very large conversations or cross-conversation searches.

## Cost of using two databases

- Cross-database references are not enforced.
- Transactions cannot span both databases.
- **R8 account deletion:** MongoDB conversations are deleted first, followed by Postgres vehicles and users in a transaction. If the Postgres transaction fails, the account still exists and the user can retry. Deleting in the opposite order could leave personal data without an associated account.

## Alternatives

- **Everything in Postgres (`jsonb` and full-text search):** this would provide foreign keys, constraints, and transactions across all data while simplifying deletion workflows. It was not chosen because the brief requires a NoSQL database and the manuals and conversations are naturally document-shaped.
- **Neon over Supabase:** both platforms support database branching, but Neon provides branching on its free tier, making it a better fit for the project's free-tier budget.
- **Atlas over Firestore:** Atlas was chosen because its free tier includes a built-in text index suitable for searching manual content.