#!/usr/bin/env bash
# Run one CI command in a throwaway python:3.12 container, so CI uses the same Python image
# wherever it runs. It installs the locked dependencies and the package, then runs the command.
# The pip cache is a Docker volume, which persists only on a machine that keeps its volumes.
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
