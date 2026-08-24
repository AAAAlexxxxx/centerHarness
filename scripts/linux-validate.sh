#!/usr/bin/env bash
set -Eeuo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

build_images=false
if [[ "${1:-}" == "--build-images" ]]; then
  build_images=true
elif [[ $# -ne 0 ]]; then
  echo "usage: $0 [--build-images]" >&2
  exit 2
fi

bash scripts/linux-doctor.sh
.venv/bin/python -m pytest -q
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m compileall -q src tests
.venv/bin/python -m pip check
.venv/bin/python -c "from dsh_code_locator.platform_config import load_catalog; load_catalog('config/platform.example.json')"

actual_revision="$(git -c safe.directory="$project_root/vendor/deepseek-harness" -C vendor/deepseek-harness rev-parse HEAD)"
pinned_revision="$(tr -d '[:space:]' < vendor/deepseek-harness.commit)"
if [[ "$actual_revision" != "$pinned_revision" ]]; then
  echo "error: vendored Harness HEAD does not match deepseek-harness.commit" >&2
  exit 1
fi

if [[ "$build_images" == true ]]; then
  bash scripts/linux-build-images.sh
fi

echo "Linux validation passed."
