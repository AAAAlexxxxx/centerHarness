#!/usr/bin/env bash
set -Eeuo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

if [[ "$(uname -s)" != "Linux" ]]; then
  echo "error: run this command inside Linux or WSL2" >&2
  exit 1
fi

for command in python3 git docker; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "error: required command is missing: $command" >&2
    exit 1
  fi
done

python3 -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11+ is required"'
docker version >/dev/null
docker compose version >/dev/null
docker info >/dev/null

if [[ ! -S /var/run/docker.sock ]]; then
  echo "warning: /var/run/docker.sock is not a Unix socket; verify the active Docker context" >&2
fi

python_bin="$project_root/.venv/bin/python"
if [[ ! -x "$python_bin" ]]; then
  echo "error: .venv is missing; run: bash scripts/linux-bootstrap.sh" >&2
  exit 1
fi

"$python_bin" -m dsh_code_locator.image_cli doctor
docker compose -f docker-compose.platform.yml config --quiet
echo "Linux/WSL2, Docker, Compose, Python, source pin, and Compose config are ready."
