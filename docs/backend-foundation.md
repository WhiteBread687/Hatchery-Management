# Database connection foundation

These files implement configuration and reusable PostgreSQL connections. Incoming
JSON formats, API endpoints, survey storage, and anomaly detection are deferred.
The existing main.py, queries.py, and schema.sql are preserved.

## 1. Synchronize your repository

The inspected desktop database/schema.sql was empty. Bring in the schema exported
on the Pi through your normal Git workflow. These connection files do not create
tables or replace schema.sql. Do not restore a full schema dump over existing tables.

## 2. Install dependencies (Pi)

From the repository root, activate your existing virtual environment:

```bash
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
```

If the virtual environment does not exist, create it first with
`python3 -m venv .venv`.

If psycopg[binary] has no wheel for your Pi architecture, install the system
libpq package (`sudo apt install libpq5`), use `psycopg>=3.2,<4` instead of the
binary requirement, and rerun installation.

## 3. Provision database access (Pi)

From the repository root:

```bash
sudo -u postgres psql -d hatcherydb -f database/backend_access.sql
```

Enter a new backend password at the prompts. Re-running the script resets that
account's password. It grants read access to source/point definitions and read/insert
access to readings. Register sources/points with an administrator for now. No
superuser access is granted. Future migrations must grant access to new tables.

## 4. Configure the backend

Create a `.env` at the REPOSITORY ROOT from `.env.example`, only if `.env` does
not already exist. Edit existing files rather than replacing your credentials.

```bash
cp -n .env.example .env
chmod 600 .env
nano .env
git check-ignore .env
```

Set DB_PASSWORD to the password from step 3. Quote values as needed, for example
`DB_PASSWORD='your password'`. Set the other DB_* fields to the real connection
settings. Existing process environment variables override .env. Passwords are
never embedded in a database URL or printed in configuration representations.

Run on the Pi first with DB_HOST=localhost. A desktop run requires a reachable Pi
address AND PostgreSQL to be configured to accept that remote connection; Tailscale
alone does not configure PostgreSQL remote access. No remote access changes are
needed for the first Pi check.

## 5. Verify (Pi)

```bash
cd backend
python -m app.check_database
```

Expected: hatcherydb, hatchery_backend, UTC, SELECT access OK, and INSERT/sequence
permissions OK. The check does not insert data; privilege checks are not a full
write test. Missing settings, connection problems, absent tables, or missing grants
produce a nonzero exit status.

## Using connections later

```python
from app.database.connection import get_connection

with get_connection() as connection:
    row = connection.execute(
        "SELECT id FROM public.data_sources WHERE source_key = %s",
        ("simulated_plc",),
    ).fetchone()
```

Normal exit commits; an exception rolls back; either closes the connection.
Always bind submitted VALUES as query parameters. Connections are opened when
requested, not on module import. This first version opens one connection per unit
of work; connection pooling can be added when the API workload warrants it.

## Validation available without a database

From the repository root, after installing the dependencies:

```bash
python -m unittest discover -s tests -p test_foundation.py -v
```

These tests verify configuration, environment precedence, password redaction,
and connection options. Run the real Pi database
check separately. Actual database inserts are the next implementation milestone.
