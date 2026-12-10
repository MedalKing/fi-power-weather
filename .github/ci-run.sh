#!/usr/bin/env bash
# Run one CI command in a throwaway Python container on the self-hosted runner (ci-runner-01).
# The runner image has no Python, so each job starts python:3.12, installs the locked
# dependencies and the package, and runs the command. The pip cache lives in a Docker volume
# on the host, so repeat runs install from cache.
# Usage (from a workflow step): .github/ci-run.sh pytest -q
set -euo pipefail

: "${GITHUB_WORKSPACE:?run this from a GitHub Actions job}"

exec docker run --rm \
  -v "$GITHUB_WORKSPACE:$GITHUB_WORKSPACE" -w "$GITHUB_WORKSPACE" \
  -v fi-power-weather-ci-cache:/cache \
  -e PIP_CACHE_DIR=/cache/pip -e PYTHONDONTWRITEBYTECODE=1 -e PIP_DISABLE_PIP_VERSION_CHECK=1 \
  -e PIP_ROOT_USER_ACTION=ignore \
  python:3.12-trixie \
  sh -c 'pip install --quiet -r requirements.lock && pip install --quiet --no-deps -e . && exec "$@"' sh "$@"
