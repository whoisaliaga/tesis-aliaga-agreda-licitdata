-- Rol de base de datos con mínimo privilegio para la aplicación (T2.3).
--
-- La aplicación y el postgres-exporter conectaban como `postgres`, que es
-- superusuario: con una sola credencial filtrada se tenía el control total
-- de la base (roles, extensiones, datos). Este script crea dos roles:
--
--   * el rol de la aplicación: LOGIN, NOSUPERUSER, NOCREATEDB, NOCREATEROLE.
--     Solo CRUD sobre las tablas del esquema `public` y USAGE sobre las
--     secuencias que usa.
--   * el rol del postgres-exporter: solo lectura y `pg_monitor`.
--
-- Uso (lo invoca el servicio `db-init` de docker-compose.yml):
--
--   psql -v ON_ERROR_STOP=1 \
--        -v app_db=licitdata \
--        -v app_user=licitdata_app        -v app_password=... \
--        -v exporter_user=licitdata_exporter -v exporter_password=... \
--        -f scripts/init_db_role.sql
--
-- El script es idempotente: se puede volver a correr (por ejemplo al rotar
-- una contraseña) sin romper nada.
--
-- Nota sobre `psql`: no interpola variables (`:'var'`) dentro de bloques
-- `$$ ... $$`, porque ahí el lexer lo trata como texto. Por eso los
-- comandos que necesitan el nombre de rol y la contraseña se arman con
-- `format()` y se ejecutan con `\gexec`, que corre el resultado de la
-- consulta anterior.

\set ON_ERROR_STOP on

-- ── Rol de la aplicación ────────────────────────────────────────────────
-- Se crea si no existe; si existe, se le realinea la contraseña y se le
-- quitan los privilegios que no debe tener (por ejemplo, si alguien lo
-- había promotes a superusuario).
SELECT format(
    'CREATE ROLE %I LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT',
    :'app_user', :'app_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'app_user')
\gexec

SELECT format(
    'ALTER ROLE %I WITH LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT',
    :'app_user', :'app_password')
WHERE EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'app_user')
\gexec

-- ── Rol de solo lectura para el exporter ────────────────────────────────
SELECT format(
    'CREATE ROLE %I LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT',
    :'exporter_user', :'exporter_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'exporter_user')
\gexec

SELECT format(
    'ALTER ROLE %I WITH LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT',
    :'exporter_user', :'exporter_password')
WHERE EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'exporter_user')
\gexec

-- ── Base de datos ───────────────────────────────────────────────────────
-- Se le quita a PUBLIC el acceso genérico: cada rol entra con lo que
-- necesita y con nada más.
REVOKE ALL ON DATABASE :"app_db" FROM PUBLIC;

GRANT CONNECT ON DATABASE :"app_db" TO :"app_user";
-- TEMPORARY: las tablas temporales del backend viven en `pg_temp`.
GRANT TEMPORARY ON DATABASE :"app_db" TO :"app_user";
GRANT CONNECT ON DATABASE :"app_db" TO :"exporter_user";

-- ── Esquema ─────────────────────────────────────────────────────────────
-- En PostgreSQL 15+ el esquema `public` ya no da CREATE a PUBLIC; se deja
-- explícito para que el permiso no dependa de la versión.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

GRANT USAGE ON SCHEMA public TO :"app_user";
GRANT USAGE ON SCHEMA public TO :"exporter_user";

-- ── Tablas y secuencias ─────────────────────────────────────────────────
-- Lo que existe ahora y lo que se cree después (las migraciones corren
-- como `postgres`, que es el dueño de los objetos: por eso los permisos
-- por defecto se aplican a los objetos que cree ese rol).
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO :"app_user";
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO :"app_user";
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO :"app_user";

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"app_user";
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO :"app_user";

-- El exporter NO recibe acceso a las tablas de la aplicación: con
-- `pg_monitor` alcanza para leer `pg_stat_*` y `pg_settings`, y así no
-- puede leer las filas de identidad (hashes de argon2).

-- El exporter lee vistas de estadísticas (pg_stat_*) de toda la base: con
-- `pg_monitor` alcanza, sin necesidad de superusuario.
GRANT pg_monitor TO :"exporter_user";

-- El rol de la aplicación no puede crear bases, roles ni extensiones.
ALTER ROLE :"app_user" NOSUPERUSER NOCREATEDB NOCREATEROLE;
ALTER ROLE :"exporter_user" NOSUPERUSER NOCREATEDB NOCREATEROLE;
