"""Build, publish, and update the pinned DeepSeek Harness distribution."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Sequence


PROJECT_ROOT = Path(__file__).resolve().parents[2]
HARNESS_ROOT = PROJECT_ROOT / "vendor" / "deepseek-harness"
PIN_FILE = PROJECT_ROOT / "vendor" / "deepseek-harness.commit"


def harness_git(*arguments: str) -> list[str]:
    return ["git", "-c", f"safe.directory={HARNESS_ROOT}", *arguments]


def run(
    arguments: Sequence[str],
    *,
    cwd: Path = PROJECT_ROOT,
    capture: bool = False,
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(arguments),
        cwd=cwd,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=capture,
        check=True,
        timeout=timeout,
    )


def require_command(name: str) -> str:
    configured = os.environ.get(f"{name.upper()}_CLI", "").strip()
    command = configured or shutil.which(name)
    if command is None:
        raise RuntimeError(f"{name} is not available in PATH")
    return command


def require_linux() -> None:
    if not sys.platform.startswith("linux"):
        raise RuntimeError("image workflows are supported only inside Linux or WSL2")


def pinned_revision() -> str:
    revision = PIN_FILE.read_text(encoding="utf-8").strip()
    if len(revision) != 40 or any(character not in "0123456789abcdef" for character in revision.lower()):
        raise RuntimeError(f"invalid Harness revision pin: {PIN_FILE}")
    return revision


def doctor(_: argparse.Namespace) -> None:
    """Verify the local tools and Docker daemon used by image workflows."""
    require_linux()
    require_command("git")
    docker = require_command("docker")
    run([docker, "version"], timeout=30)
    run([docker, "compose", "version"], timeout=30)
    actual = run(harness_git("rev-parse", "HEAD"), cwd=HARNESS_ROOT, capture=True).stdout.strip()
    expected = pinned_revision()
    if actual != expected:
        raise RuntimeError(f"vendored Harness HEAD {actual} does not match pin {expected}")
    print(f"Docker and source pin are ready: {expected}")


def build_images(arguments: argparse.Namespace) -> None:
    """Build immutable runtime and control-plane images from this checkout."""
    require_linux()
    docker = require_command("docker")
    revision = pinned_revision()
    common = [docker, "build"]
    if arguments.pull:
        common.append("--pull")
    run(
        [
            *common,
            "--build-arg",
            f"DSH_SOURCE_REVISION={revision}",
            "--label",
            f"com.company.deepseek-harness.revision={revision}",
            "-t",
            arguments.runtime_image,
            "-f",
            "Dockerfile",
            ".",
        ]
    )
    run([*common, "-t", arguments.platform_image, "-f", "Dockerfile.platform", "."])
    if arguments.push:
        run([docker, "push", arguments.runtime_image])
        run([docker, "push", arguments.platform_image])
    print(f"Runtime image:  {arguments.runtime_image}")
    print(f"Platform image: {arguments.platform_image}")
    print(f"Harness commit: {revision}")


def update_harness(arguments: argparse.Namespace) -> None:
    """Move the nested upstream checkout to one reviewed tag/commit and validate it."""
    require_linux()
    require_command("git")
    dirty = run(
        harness_git("status", "--porcelain", "--untracked-files=no"),
        cwd=HARNESS_ROOT,
        capture=True,
    ).stdout.strip()
    if dirty:
        raise RuntimeError("vendored Harness has tracked changes; commit or revert them before updating")
    run(harness_git("fetch", "--tags", "origin"), cwd=HARNESS_ROOT)
    revision = run(
        harness_git("rev-parse", "--verify", f"{arguments.ref}^{{commit}}"),
        cwd=HARNESS_ROOT,
        capture=True,
    ).stdout.strip()
    run(harness_git("checkout", "--detach", revision), cwd=HARNESS_ROOT)
    if arguments.source_build:
        require_command("corepack")
        run(["corepack", "pnpm", "install", "--frozen-lockfile"], cwd=HARNESS_ROOT)
        run(["corepack", "pnpm", "run", "build:official"], cwd=HARNESS_ROOT)
    PIN_FILE.write_text(f"{revision}\n", encoding="utf-8")
    print(f"Harness pin updated to {revision}")
    print("Review upstream changes, run platform tests, then build a new immutable image tag.")


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="DeepSeek Harness image lifecycle")
    commands = result.add_subparsers(dest="command", required=True)
    doctor_parser = commands.add_parser("doctor", help="check Docker and the pinned source")
    doctor_parser.set_defaults(handler=doctor)

    build_parser = commands.add_parser("build", help="build runtime and platform images")
    build_parser.add_argument("--runtime-image", default="company/dsh-code-locator:v0.3.0")
    build_parser.add_argument("--platform-image", default="company/dsh-code-locator-platform:v0.3.0")
    build_parser.add_argument("--pull", action=argparse.BooleanOptionalAction, default=True)
    build_parser.add_argument("--push", action="store_true")
    build_parser.set_defaults(handler=build_images)

    update_parser = commands.add_parser("update-harness", help="update the pinned upstream tag or commit")
    update_parser.add_argument("--ref", required=True, help="reviewed upstream tag or commit")
    update_parser.add_argument(
        "--source-build",
        action="store_true",
        help="also run pnpm build:official on the Linux host; the Runtime image build always runs it",
    )
    update_parser.set_defaults(handler=update_harness)
    return result


def main() -> None:
    arguments = parser().parse_args()
    try:
        arguments.handler(arguments)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired, RuntimeError) as error:
        raise SystemExit(f"image workflow failed: {error}") from error


if __name__ == "__main__":
    main()
