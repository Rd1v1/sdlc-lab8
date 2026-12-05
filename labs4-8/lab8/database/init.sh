#!/bin/sh
set -eu

LAB8_APP_PASSWORD="$(cat /run/secrets/app_password)"
export LAB8_APP_PASSWORD
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set ON_ERROR_STOP=1 <<'SQL'
\getenv app_password LAB8_APP_PASSWORD
CREATE ROLE lab8_app LOGIN PASSWORD :'app_password';
CREATE TABLE notes (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    body text NOT NULL CHECK (char_length(body) BETWEEN 1 AND 240)
);
REVOKE CONNECT, TEMP ON DATABASE lab8 FROM PUBLIC;
GRANT CONNECT ON DATABASE lab8 TO lab8_app;
GRANT USAGE ON SCHEMA public TO lab8_app;
GRANT SELECT, INSERT ON TABLE notes TO lab8_app;
GRANT USAGE ON SEQUENCE notes_id_seq TO lab8_app;
SQL
