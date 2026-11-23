#!/usr/bin/env bash
# Run the full Django suite on an isolated SQLite DB with a throwaway Redis.
# Never touches existing databases, volumes or the running preview services.
#
#   scripts/run_local_tests.sh [python-bin] [extra manage.py test args...]
#
# Needs: a Python with requirements-dev.txt installed, and docker (redis:7-alpine).
# Without docker, set ACCOUNT_RECOVERY_REDIS_URL to a disposable Redis yourself.
# Note: tests marked skipUnlessDBFeature('has_select_for_update') (row-lock /
# concurrency checks) are skipped on SQLite; use config.test_mysql_settings for them.
set -euo pipefail
cd "$(dirname "$0")/.."
py="${1:-python3}"; shift || true
port="${SNP_TEST_REDIS_PORT:-16379}"
name="snp-test-redis-$$"
started=0
if [[ -z "${ACCOUNT_RECOVERY_REDIS_URL:-}" ]]; then
  docker run -d --rm --name "$name" -p "127.0.0.1:${port}:6379" redis:7-alpine >/dev/null
  started=1
  trap '[[ $started == 1 ]] && docker stop "$name" >/dev/null || true' EXIT
  export ACCOUNT_RECOVERY_REDIS_URL="redis://127.0.0.1:${port}/15"
  sleep 2
fi
export DJANGO_SETTINGS_MODULE=config.test_settings
"$py" manage.py check
"$py" manage.py makemigrations --check --dry-run
"$py" manage.py test --noinput "$@"
