-- Enable pgvector extension on first container initialization.
-- Runs automatically via the postgres docker-entrypoint-initdb.d hook.
CREATE EXTENSION IF NOT EXISTS vector;