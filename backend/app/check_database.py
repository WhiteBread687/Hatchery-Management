"""Read-only connection, schema, and access check: python -m app.check_database."""

import sys

import psycopg

from app.database.connection import get_connection


def main() -> int:
    try:
        with get_connection() as connection:
            database, user, timezone = connection.execute(
                "SELECT current_database(), current_user, current_setting('TimeZone')"
            ).fetchone()

            for table in ("data_sources", "measurement_points", "readings"):
                # Fixed identifiers; never substitute request data into SQL text.
                connection.execute(f"SELECT 1 FROM public.{table} LIMIT 0")

            insert_allowed, sequence_allowed = connection.execute(
                """
                SELECT has_table_privilege(current_user, 'public.readings', 'INSERT'),
                       has_sequence_privilege(
                           current_user,
                           pg_get_serial_sequence('public.readings', 'id'),
                           'USAGE'
                       )
                """
            ).fetchone()

        print(f"Connected to: {database}")
        print(f"Database account: {user}")
        print(f"Session timezone: {timezone}")
        print("SELECT access to all three public tables: OK")
        if not insert_allowed or not sequence_allowed:
            print("Missing INSERT or identity-sequence permission; apply backend_access.sql.")
            return 1
        print("Reading INSERT and identity-sequence permissions: OK")
        print("No data was inserted or changed. Actual inserts will be tested next.")
        return 0
    except ValueError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
    except psycopg.Error as error:
        # Avoid echoing connection strings or credentials to logs.
        print(f"Database check failed ({type(error).__name__}).", file=sys.stderr)
        print(
            "Check .env, PostgreSQL availability, database/table names, and account grants.",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
