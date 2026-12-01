#!/bin/sh
set -eu

python manage.py migrate --noinput
python manage.py setup_supervisor_checkpoints
python manage.py collectstatic --noinput

exec uvicorn config.asgi:application --host 0.0.0.0 --port 8000 \
    --workers "${UVICORN_WORKERS:-${GUNICORN_WORKERS:-2}}" \
    --ws websockets-sansio --ws-max-size 8192 --no-access-log --log-level warning
