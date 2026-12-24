#!/usr/bin/env bash
# Runs tests/db against a throwaway Postgres + PostgREST in Docker. Never touches the real project.
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-$([ -x venv/bin/python ] && echo venv/bin/python || echo python)}"
ID="raahat-test-$$"
export TEST_JWT_SECRET="local-tests-only-not-a-real-secret-0123456789"
cleanup() { docker rm -f "$ID-api" "$ID-db" >/dev/null 2>&1 || true; docker network rm "$ID" >/dev/null 2>&1 || true; }
trap cleanup EXIT

docker network create "$ID" >/dev/null
docker run -d --name "$ID-db" --network "$ID" -p 127.0.0.1::5432 --tmpfs /var/lib/postgresql/data \
  -e POSTGRES_PASSWORD=postgres -e PGPASSWORD=postgres postgres:17-alpine -c fsync=off >/dev/null
for _ in $(seq 60); do
  docker exec "$ID-db" pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1 && break
  sleep 0.5
done
cat tests/db/supabase_stub.sql supabase/migrations/*.sql |
  docker exec -i "$ID-db" psql -q -h 127.0.0.1 -U postgres -v ON_ERROR_STOP=1 >/dev/null
docker run -d --name "$ID-api" --network "$ID" -p 127.0.0.1::3000 \
  -e PGRST_DB_URI="postgres://authenticator:postgres@$ID-db:5432/postgres" -e PGRST_DB_SCHEMAS=public \
  -e PGRST_DB_ANON_ROLE=anon -e PGRST_JWT_SECRET="$TEST_JWT_SECRET" postgrest/postgrest:v12.2.3 >/dev/null

export TEST_DATABASE_URL="postgres://postgres:postgres@$(docker port "$ID-db" 5432/tcp | head -1)/postgres"
export TEST_POSTGREST_URL="http://$(docker port "$ID-api" 3000/tcp | head -1)"
"$PYTHON" -m pytest -q tests/db "$@"
