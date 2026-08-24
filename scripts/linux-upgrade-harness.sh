#!/usr/bin/env bash
set -Eeuo pipefail

if [[ $# -ne 3 ]]; then
  echo "usage: $0 <upstream-tag-or-commit> <runtime-image> <platform-image>" >&2
  exit 2
fi

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

upstream_ref="$1"
runtime_image="$2"
platform_image="$3"

bash scripts/linux-doctor.sh
.venv/bin/python -m dsh_code_locator.image_cli update-harness --ref "$upstream_ref"
bash scripts/linux-validate.sh
bash scripts/linux-build-images.sh \
  --runtime-image "$runtime_image" \
  --platform-image "$platform_image"

echo "Candidate images built. Smoke-test them before adding --push or changing production configuration."
