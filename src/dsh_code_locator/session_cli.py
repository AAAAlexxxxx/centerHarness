"""Python Workspace and Docker Session lifecycle manager."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Sequence

NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SESSION_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def run(arguments: Sequence[str], *, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(arguments),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=capture,
        check=True,
    )


def validate_repository(value: str) -> str:
    if not NAME_PATTERN.fullmatch(value):
        raise ValueError("invalid repository name")
    return value


def validate_session(value: str) -> str:
    if not SESSION_PATTERN.fullmatch(value):
        raise ValueError("invalid session id")
    return value


def validate_revision(value: str) -> str:
    if not value or value.startswith("-") or len(value) > 256 or any(character.isspace() for character in value):
        raise ValueError("invalid revision")
    return value


def roots() -> tuple[Path, Path]:
    data_root = Path(os.environ.get("DATA_ROOT", "/data"))
    mirrors_root = Path(os.environ.get("MIRRORS_ROOT", str(data_root / "git-mirrors")))
    workspaces_root = Path(os.environ.get("WORKSPACES_ROOT", str(data_root / "workspaces")))
    return mirrors_root, workspaces_root


def create_workspace(repository: str, revision: str, session_id: str) -> Path:
    repository = validate_repository(repository)
    revision = validate_revision(revision)
    session_id = validate_session(session_id)
    mirrors_root, workspaces_root = roots()
    mirror = mirrors_root / f"{repository}.git"
    workspace = workspaces_root / session_id
    workspace, _ = create_workspace_from_mirror(mirror, revision, workspace, session_id)
    return workspace


def create_workspace_from_mirror(
    mirror: Path,
    revision: str,
    workspace: Path,
    session_id: str,
) -> tuple[Path, str]:
    """Update one mirror and create a self-contained detached workspace."""
    revision = validate_revision(revision)
    session_id = validate_session(session_id)
    if not mirror.is_dir():
        raise FileNotFoundError(f"Mirror not found: {mirror}")
    if workspace.exists():
        raise FileExistsError(f"Workspace already exists: {workspace}")

    workspaces_root = workspace.parent
    workspaces_root.mkdir(parents=True, exist_ok=True)
    # Mirrors commonly belong to a host UID that differs from the container's
    # root UID. Trust only this catalog-selected mirror for each Git command.
    mirror_safety = ["-c", f"safe.directory={mirror.resolve()}"]
    run(["git", *mirror_safety, f"--git-dir={mirror}", "remote", "update", "--prune"])
    temporary = Path(tempfile.mkdtemp(prefix=f".{session_id}.creating.", dir=workspaces_root))
    checkout = temporary / "repository"
    try:
        run(
            [
                "git",
                *mirror_safety,
                "clone",
                "--reference-if-able",
                str(mirror),
                "--dissociate",
                "--no-checkout",
                str(mirror),
                str(checkout),
            ]
        )
        resolved = ""
        for candidate in (revision, f"origin/{revision}"):
            result = subprocess.run(
                ["git", "-C", str(checkout), "rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}"],
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                check=False,
            )
            if result.returncode == 0:
                resolved = result.stdout.strip()
                break
        if not resolved:
            raise ValueError(f"Revision not found: {revision}")
        run(["git", "-C", str(checkout), "checkout", "--detach", resolved])
        shutil.move(str(checkout), str(workspace))
        return workspace, resolved
    finally:
        shutil.rmtree(temporary, ignore_errors=True)


def docker_available() -> None:
    if shutil.which("docker") is None:
        raise RuntimeError("docker is required")
    result = subprocess.run(["docker", "info"], capture_output=True, check=False)
    if result.returncode != 0:
        raise RuntimeError("Docker daemon is unavailable")


def container_exists(container: str) -> bool:
    result = subprocess.run(["docker", "container", "inspect", container], capture_output=True, check=False)
    return result.returncode == 0


def remove_workspace(session_id: str) -> Path:
    session_id = validate_session(session_id)
    docker_available()
    _, workspaces_root = roots()
    workspace = workspaces_root / session_id
    container = f"dsh-{session_id}"
    if container_exists(container):
        raise RuntimeError(f"Container still exists: {container} (stop it first)")
    if not workspace.is_dir():
        raise FileNotFoundError(f"Workspace not found: {workspace}")
    resolved_root = workspaces_root.resolve(strict=True)
    resolved_workspace = workspace.resolve(strict=True)
    if resolved_workspace.parent != resolved_root:
        raise RuntimeError("refusing unsafe workspace path")
    shutil.rmtree(resolved_workspace)
    return resolved_workspace


def run_session(session_id: str) -> str:
    session_id = validate_session(session_id)
    docker_available()
    _, workspaces_root = roots()
    workspace = workspaces_root / session_id
    if not workspace.is_dir():
        raise FileNotFoundError(f"Workspace not found: {workspace}")

    image = os.environ.get("RUNTIME_IMAGE", "company/dsh-code-locator:v0.3.0")
    container = f"dsh-{session_id}"
    if container_exists(container):
        raise FileExistsError(f"Container already exists: {container}")
    container_port = os.environ.get("HARNESS_PORT", "3080")
    host_bind = os.environ.get("HOST_BIND", "127.0.0.1")
    public_host = os.environ.get("PUBLIC_HOST", host_bind)
    env_file = Path(os.environ.get("ENV_FILE", ".env"))

    environment_arguments: list[str] = []
    if env_file.is_file():
        environment_arguments.extend(["--env-file", str(env_file)])
    else:
        for name, fallback in (("MODEL_BASE_URL", None), ("MODEL_API_KEY", None), ("MODEL_NAME", "deepseek-v4-flash"), ("MEMORY_MCP_URL", "")):
            value = os.environ.get(name, fallback)
            if value is None or (name in {"MODEL_BASE_URL", "MODEL_API_KEY"} and not value):
                raise ValueError(f"{name} is required when ENV_FILE is absent")
            environment_arguments.extend(["-e", f"{name}={value}"])

    arguments = [
        "docker",
        "run",
        "-d",
        "--name",
        container,
        "--hostname",
        container,
        *environment_arguments,
        "-e",
        f"SESSION_ID={session_id}",
        "-e",
        "WORKSPACE=/workspace",
        "-e",
        f"HARNESS_PORT={container_port}",
        "-e",
        f"HARNESS_TRUSTED_HOSTS={public_host}",
        "--mount",
        f"type=bind,src={workspace.resolve()},dst=/workspace,readonly",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=64m",
        "--tmpfs",
        "/home/node/.dsh:rw,noexec,nosuid,nodev,size=512m,uid=1000,gid=1000",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--pids-limit",
        "256",
        "--memory",
        os.environ.get("HARNESS_MEMORY_LIMIT", "2g"),
        "--cpus",
        os.environ.get("HARNESS_CPU_LIMIT", "2.0"),
        "-p",
        f"{host_bind}::{container_port}",
        image,
    ]

    started = False
    try:
        run(arguments)
        started = True
        for _ in range(90):
            state = run(
                ["docker", "inspect", "--format", "{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}", container],
                capture=True,
            ).stdout.strip()
            if state == "running healthy":
                break
            if state.startswith(("exited", "dead")):
                raise RuntimeError(f"Container stopped during startup: {state}")
            time.sleep(1)
        else:
            raise TimeoutError("Harness health check did not become healthy within 90 seconds")

        port_output = run(["docker", "port", container, f"{container_port}/tcp"], capture=True).stdout.splitlines()
        if not port_output:
            raise RuntimeError("Docker did not publish a Harness port")
        host_port = port_output[0].rsplit(":", 1)[-1]
        return f"http://{public_host}:{host_port}"
    except Exception:
        if started:
            subprocess.run(["docker", "logs", container], check=False)
            subprocess.run(["docker", "rm", "-f", container], capture_output=True, check=False)
        raise


def stop_session(session_id: str) -> str:
    session_id = validate_session(session_id)
    docker_available()
    container = f"dsh-{session_id}"
    if not container_exists(container):
        raise FileNotFoundError(f"Container not found: {container}")
    run(["docker", "stop", "--time", "20", container])
    run(["docker", "rm", container])
    return container


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="dsh-code-locator", description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-workspace")
    create.add_argument("repository")
    create.add_argument("revision")
    create.add_argument("session_id")
    remove = commands.add_parser("remove-workspace")
    remove.add_argument("session_id")
    start = commands.add_parser("run-session")
    start.add_argument("session_id")
    stop = commands.add_parser("stop-session")
    stop.add_argument("session_id")
    return root


def main(arguments: Sequence[str] | None = None) -> None:
    if not sys.platform.startswith("linux"):
        raise SystemExit("session lifecycle commands are supported only inside Linux or WSL2")
    options = parser().parse_args(arguments)
    try:
        if options.command == "create-workspace":
            print(create_workspace(options.repository, options.revision, options.session_id))
        elif options.command == "remove-workspace":
            print(f"Removed workspace: {remove_workspace(options.session_id)}")
        elif options.command == "run-session":
            print("Session started:")
            print(run_session(options.session_id))
        elif options.command == "stop-session":
            print(f"Stopped and removed container: {stop_session(options.session_id)}")
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
