#!/usr/bin/env bash
# Wrapper: the checker imports the backend's own configuration validation, so it
# must run inside the backend environment (pydantic-settings lives there).
#
# Usage: make check-prod-compose [ROOT=/path/to/repo]
set -euo pipefail

cd "$(dirname "$0")/.."
cd backend
exec uv run python ../scripts/check_compose_configuracion.py "$@"
