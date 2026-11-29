-- Run ON THE PI against the existing hatcherydb database:
-- sudo -u postgres psql -d hatcherydb -f database/backend_access.sql
-- This creates no tables and modifies no readings.
\set ON_ERROR_STOP on

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'hatchery_backend') THEN
        CREATE ROLE hatchery_backend LOGIN;
    END IF;
END
$$;

-- Interactive password entry keeps the password out of SQL files and history.
\password hatchery_backend

SELECT format('GRANT CONNECT ON DATABASE %I TO hatchery_backend', current_database()) \gexec
GRANT USAGE ON SCHEMA public TO hatchery_backend;
GRANT SELECT ON public.data_sources, public.measurement_points TO hatchery_backend;
GRANT SELECT, INSERT ON public.readings TO hatchery_backend;
GRANT USAGE ON SEQUENCE public.readings_id_seq TO hatchery_backend;
