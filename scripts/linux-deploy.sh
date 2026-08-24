#!/usr/bin/env bash
set -Eeuo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

platform_config="${PLATFORM_CONFIG_PATH:-config/platform.json}"
if [[ ! -f "$platform_config" ]]; then
  echo "error: platform catalog is missing: $platform_config" >&2
  exit 1
fi

bash scripts/linux-doctor.sh
runtime_image="$(.venv/bin/python -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["runtime"]["image"])' "$platform_config")"
platform_image="${PLATFORM_IMAGE:-company/dsh-code-locator-platform:v0.3.0}"
docker image inspect "$runtime_image" >/dev/null
docker image inspect "$platform_image" >/dev/null
docker compose -f docker-compose.platform.yml up -d --no-build
docker compose -f docker-compose.platform.yml ps
