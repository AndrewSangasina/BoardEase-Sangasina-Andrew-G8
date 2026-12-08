#!/usr/bin/env bash
# PD4: Render build script (install, collectstatic, migrate, seed)
# Render build script (exit on first error)
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input

# Render's free plan has no shell, so demo data is created during the build.
# The command is idempotent (safe to run on every deploy).
if [ "${SEED_DEMO:-False}" = "True" ]; then
  python manage.py seed_demo
fi
