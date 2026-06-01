-- =============================================================================
-- Aura - AI Agent Engineering Platform
-- PostgreSQL Initialization Script
-- Runs once when the container is first created
-- =============================================================================

-- ---------------------------------------------------------------------------
-- Timezone
-- ---------------------------------------------------------------------------
SET TIME ZONE 'UTC';

-- ---------------------------------------------------------------------------
-- Extensions
-- ---------------------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";      -- UUID generation
CREATE EXTENSION IF NOT EXISTS "pgcrypto";        -- Cryptographic functions
CREATE EXTENSION IF NOT EXISTS "pg_trgm";         -- Trigram text search
CREATE EXTENSION IF NOT EXISTS "btree_gin";       -- GIN index for btree operators
CREATE EXTENSION IF NOT EXISTS "btree_gist";      -- GiST index for btree operators
CREATE EXTENSION IF NOT EXISTS "unaccent";        -- Remove accents for search

-- ---------------------------------------------------------------------------
-- Schemas
-- ---------------------------------------------------------------------------
-- Main application schema (public is used by default)
-- Create additional schemas for logical separation if needed in future

-- Ensure search path
ALTER DATABASE aura_db SET search_path TO public;
ALTER DATABASE aura_db SET timezone TO 'UTC';

-- ---------------------------------------------------------------------------
-- Roles & Permissions
-- ---------------------------------------------------------------------------
-- Revoke default public privileges
REVOKE ALL ON SCHEMA public FROM PUBLIC;

-- Application role (used by the API service)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'aura_app') THEN
        CREATE ROLE aura_app WITH LOGIN PASSWORD 'aura_app_password' NOINHERIT;
        RAISE NOTICE 'Role aura_app created';
    ELSE
        RAISE NOTICE 'Role aura_app already exists';
    END IF;
END
$$;

-- Read-only role (for reporting, backups, BI tools)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'aura_readonly') THEN
        CREATE ROLE aura_readonly WITH LOGIN PASSWORD 'aura_readonly_password' NOINHERIT;
        RAISE NOTICE 'Role aura_readonly created';
    ELSE
        RAISE NOTICE 'Role aura_readonly already exists';
    END IF;
END
$$;

-- Grant schema access
GRANT USAGE ON SCHEMA public TO aura_app;
GRANT USAGE ON SCHEMA public TO aura_readonly;

-- Grant privileges to app role
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO aura_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO aura_app;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO aura_app;

-- Grant read-only privileges
GRANT SELECT ON ALL TABLES IN SCHEMA public TO aura_readonly;

-- Ensure future tables are also covered
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO aura_app;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO aura_app;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT ON TABLES TO aura_readonly;

-- Grant superuser (aura) ownership
GRANT ALL PRIVILEGES ON DATABASE aura_db TO aura;
GRANT ALL PRIVILEGES ON SCHEMA public TO aura;

-- ---------------------------------------------------------------------------
-- Utility functions
-- ---------------------------------------------------------------------------

-- Function: updated_at trigger
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW() AT TIME ZONE 'UTC';
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Function: generate a short unique ID (base62, 12 chars)
CREATE OR REPLACE FUNCTION public.generate_short_id(length INT DEFAULT 12)
RETURNS TEXT AS $$
DECLARE
    chars  TEXT := 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
    result TEXT := '';
    i      INT;
BEGIN
    FOR i IN 1..length LOOP
        result := result || substr(chars, floor(random() * 62)::int + 1, 1);
    END LOOP;
    RETURN result;
END;
$$ LANGUAGE plpgsql;

-- Function: normalize email address
CREATE OR REPLACE FUNCTION public.normalize_email(email TEXT)
RETURNS TEXT AS $$
BEGIN
    RETURN lower(trim(email));
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- ---------------------------------------------------------------------------
-- Log initialization
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    RAISE NOTICE '=================================================';
    RAISE NOTICE 'Aura database initialization complete';
    RAISE NOTICE 'Extensions: uuid-ossp, pgcrypto, pg_trgm, btree_gin, btree_gist, unaccent';
    RAISE NOTICE 'Roles created: aura_app, aura_readonly';
    RAISE NOTICE 'Utility functions: set_updated_at, generate_short_id, normalize_email';
    RAISE NOTICE '=================================================';
END
$$;
