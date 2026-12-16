#!/bin/sh
set -e

echo "[django] Esperando a PostgreSQL en ${POSTGRES_HOST:-db}:${POSTGRES_PORT:-5432}..."
until pg_isready -h "${POSTGRES_HOST:-db}" -p "${POSTGRES_PORT:-5432}" -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" -q; do
  sleep 1
done

mkdir -p /app/media

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "[django] Aplicando migraciones en esquema core..."
  python manage.py migrate --noinput
fi

exec "$@"