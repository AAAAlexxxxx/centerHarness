"""Container entrypoint for the DeepSeek Harness Web runtime."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def required_environment(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"{name} is required")
    return value


def main() -> None:
    """Seed the immutable Profile into ephemeral DSH_HOME and exec Harness."""
    if not sys.platform.startswith("linux"):
        raise SystemExit("the Harness runtime is supported only inside Linux containers")
    workspace = Path(os.environ.get("WORKSPACE", "/workspace"))
    if not workspace.is_dir():
        raise SystemExit(f"Workspace does not exist: {workspace}")

    model_base_url = required_environment("MODEL_BASE_URL")
    model_api_key = required_environment("MODEL_API_KEY")
    model_name = os.environ.setdefault("MODEL_NAME", "deepseek-v4-flash")
    harness_port = os.environ.setdefault("HARNESS_PORT", "3080")
    dsh_home = Path(os.environ.setdefault("DSH_HOME", "/home/node/.dsh"))

    os.environ.update(
        {
            "DEEPSEEK_BASE_URL": model_base_url,
            "DEEPSEEK_API_KEY": model_api_key,
            "DSH_PERMISSION_MODE": "read-only",
            "DSH_TELEMETRY_DISABLED": "1",
            "MODEL_NAME": model_name,
        }
    )

    source = Path("/opt/dsh/profile")
    target = dsh_home / "profiles" / "code-locator"
    target.mkdir(parents=True, exist_ok=True)
    for name in ("package.json", "pnpm-workspace.yaml", "cordis.patch.yml"):
        shutil.copy2(source / name, target / name)

    os.chdir(workspace)
    patch = os.environ.get("HARNESS_PATCH", "").strip()
    if patch and not Path(patch).is_file():
        raise SystemExit(f"HARNESS_PATCH does not exist: {patch}")
    arguments = [
        "dsh",
        "--profile",
        "code-locator",
    ]
    if patch:
        arguments.extend(["--patch", patch])
    arguments.extend(["--port", harness_port, "--no-open"])
    trusted_hosts = [item.strip() for item in os.environ.get("HARNESS_TRUSTED_HOSTS", "").split(",") if item.strip()]
    for trusted_host in trusted_hosts:
        arguments.extend(["--trusted-host", trusted_host])
    os.execvp(arguments[0], arguments)


if __name__ == "__main__":
    try:
        main()
    except OSError as error:
        print(f"Failed to start DeepSeek Harness: {error}", file=sys.stderr)
        raise SystemExit(70) from error
