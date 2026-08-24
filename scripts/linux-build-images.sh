#!/usr/bin/env bash
set -Eeuo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

if [[ "$(uname -s)" != "Linux" ]]; then
  echo "error: image builds must run inside Linux or WSL2" >&2
  exit 1
fi

exec "$project_root/.venv/bin/python" -m dsh_code_locator.image_cli build "$@"
