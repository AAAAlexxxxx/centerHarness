#!/usr/bin/env bash
set -Eeuo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

if [[ "$(uname -s)" != "Linux" ]]; then
  echo "error: bootstrap must run inside Linux or WSL2" >&2
  exit 1
fi

for command in python3 git docker; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "error: install $command before bootstrapping" >&2
    exit 1
  fi
done

data_root="${DATA_ROOT:-/data}"
if ! mkdir -p \
  "$data_root/git-mirrors" \
  "$data_root/workspaces" \
  "$data_root/dsh-sessions" \
  "$data_root/dsh-environments" 2>/dev/null; then
  echo "error: cannot create $data_root" >&2
  echo "create it as an administrator, or export DATA_ROOT to a writable Linux path" >&2
  exit 1
fi

if [[ ! -f config/platform.json ]]; then
  cp config/platform.example.json config/platform.json
fi
if [[ ! -f "$data_root/dsh-environments/integration.env" ]]; then
  cp config/environments/integration.env.example "$data_root/dsh-environments/integration.env"
fi
chmod 0600 "$data_root/dsh-environments/integration.env"

python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[test]"

if ! docker network inspect company-integration >/dev/null 2>&1; then
  docker network create company-integration >/dev/null
fi

cat <<EOF
Bootstrap complete.

Next:
  1. Edit: $data_root/dsh-environments/integration.env
  2. Create mirror: git clone --mirror <repository-url> $data_root/git-mirrors/payment.git
  3. Review: $project_root/config/platform.json
  4. Persist DATA_ROOT=$data_root in .env when it is not /data
  5. Run: bash scripts/linux-validate.sh
EOF
