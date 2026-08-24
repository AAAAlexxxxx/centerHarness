"""Create isolated workspaces and Harness containers from approved catalog entries."""

from __future__ import annotations

import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable, Sequence
from uuid import uuid4

from .platform_config import PlatformCatalog, SkillConfig
from .runtime_patch import render_runtime_patch
from .session_cli import create_workspace_from_mirror, validate_revision, validate_session
from .session_store import SessionRecord, SessionStore


@dataclass(frozen=True)
class LaunchRequest:
    mode: str
    session_id: str | None = None


Runner = Callable[[Sequence[str], bool], subprocess.CompletedProcess[str]]


def command_runner(arguments: Sequence[str], capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(arguments),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=capture,
        check=True,
    )


class PlatformOrchestrator:
    """Single-node control plane whose users select only catalog-owned identifiers."""

    def __init__(
        self,
        catalog: PlatformCatalog,
        store: SessionStore,
        *,
        runner: Runner = command_runner,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.catalog = catalog
        self.store = store
        self.runner = runner
        self.sleeper = sleeper
        self._repository_locks = {repository_id: threading.Lock() for repository_id in catalog.repositories}

    def _run(self, arguments: Sequence[str], *, capture: bool = False) -> subprocess.CompletedProcess[str]:
        return self.runner(arguments, capture)

    def _container_exists(self, container: str) -> bool:
        try:
            self._run(["docker", "container", "inspect", container], capture=True)
            return True
        except subprocess.CalledProcessError:
            return False

    def _require_host_inputs(self, environment_id: str, skills: tuple[SkillConfig, ...]) -> None:
        if shutil.which("docker") is None:
            raise RuntimeError("docker is required on the control-plane host")
        environment = self.catalog.environments[environment_id]
        if not environment.env_file.is_file():
            raise FileNotFoundError(f"environment env file not found: {environment.env_file}")
        for skill in skills:
            if skill.bundled:
                continue
            skill_path = skill.path
            if skill_path is None or not (skill_path / "SKILL.md").is_file():
                raise FileNotFoundError(f"skill directory has no SKILL.md: {skill_path}")

    def launch(self, request: LaunchRequest) -> SessionRecord:
        """Create a workspace, materialize its patch, and start one Harness container."""
        mode, repository, environment, mcp_servers, skills = self.catalog.resolve_mode_bundle(request.mode)
        validate_revision(mode.revision)
        session_id = validate_session(request.session_id or f"view-{uuid4().hex[:12]}")
        self._require_host_inputs(environment.id, skills)

        runtime = self.catalog.runtime
        workspace = runtime.workspace_root / session_id
        state = runtime.session_state_root / session_id
        container = f"dsh-{session_id}"
        if self.store.get(session_id) is not None:
            raise FileExistsError(f"session already exists: {session_id}")
        if self._container_exists(container):
            raise FileExistsError(f"container already exists: {container}")

        record = SessionRecord(
            id=session_id,
            repository=repository.id,
            revision=mode.revision,
            resolved_commit="",
            mode=mode.id,
            environment=environment.id,
            status="preparing",
            container=container,
            url="",
            workspace=str(workspace),
            mcp_servers=tuple(server.id for server in mcp_servers),
            skills=tuple(skill.id for skill in skills),
            created_at=datetime.now(UTC).isoformat(),
            error="",
        )
        self.store.insert(record)
        container_created = False
        try:
            with self._repository_locks[repository.id]:
                workspace, commit = create_workspace_from_mirror(
                    repository.mirror_path,
                    mode.revision,
                    workspace,
                    session_id,
                )
            state.mkdir(parents=True, exist_ok=False)
            patch_path = state / "cordis.generated.patch.yml"
            patch_path.write_text(render_runtime_patch(mcp_servers), encoding="utf-8")
            self.store.update(session_id, resolved_commit=commit, status="starting")

            docker_arguments = [
                "docker",
                "create",
                "--name",
                container,
                "--hostname",
                container,
                "--env-file",
                str(environment.env_file),
                "-e",
                f"SESSION_ID={session_id}",
                "-e",
                "WORKSPACE=/workspace",
                "-e",
                f"HARNESS_PORT={runtime.container_port}",
                "-e",
                "HARNESS_PATCH=/opt/session/cordis.generated.patch.yml",
                "-e",
                f"HARNESS_TRUSTED_HOSTS={runtime.public_host}",
                "-e",
                f"AGENT_PRESET={mode.agent_preset}",
                "-e",
                "DSH_PERMISSION_MODE=read-only",
                "--mount",
                f"type=bind,src={workspace.resolve()},dst=/workspace,readonly",
                "--mount",
                f"type=bind,src={patch_path.resolve()},dst=/opt/session/cordis.generated.patch.yml,readonly",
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
                runtime.memory_limit,
                "--cpus",
                runtime.cpu_limit,
                "-p",
                f"{runtime.host_bind}::{runtime.container_port}",
            ]
            if environment.docker_networks:
                docker_arguments.extend(["--network", environment.docker_networks[0]])
            else:
                # An omitted environment network means isolation, not Docker's
                # outbound-capable default bridge.
                docker_arguments.extend(["--network", "none"])
            for skill in skills:
                if skill.bundled:
                    continue
                if skill.path is None:
                    raise RuntimeError(f"external skill has no host path: {skill.id}")
                docker_arguments.extend(
                    [
                        "--mount",
                        f"type=bind,src={skill.path.resolve()},dst=/opt/session-skills/{skill.id},readonly",
                    ]
                )
            docker_arguments.append(runtime.image)
            self._run(docker_arguments)
            container_created = True
            for network in environment.docker_networks[1:]:
                self._run(["docker", "network", "connect", network, container])
            self._run(["docker", "start", container])
            for _ in range(90):
                status = self._run(
                    ["docker", "inspect", "--format", "{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}", container],
                    capture=True,
                ).stdout.strip()
                if status == "running healthy":
                    break
                if status.startswith(("exited", "dead")):
                    raise RuntimeError(f"Harness stopped during startup: {status}")
                self.sleeper(1)
            else:
                raise TimeoutError("Harness did not become healthy within 90 seconds")
            port_lines = self._run(
                ["docker", "port", container, f"{runtime.container_port}/tcp"],
                capture=True,
            ).stdout.splitlines()
            if not port_lines:
                raise RuntimeError("Docker did not publish a Harness port")
            port = port_lines[0].rsplit(":", 1)[-1]
            url = f"http://{runtime.public_host}:{port}"
            self.store.update(session_id, status="running", url=url)
            launched = self.store.get(session_id)
            if launched is None:
                raise RuntimeError("session inventory disappeared after launch")
            return launched
        except Exception as error:
            if container_created:
                subprocess.run(["docker", "rm", "-f", container], capture_output=True, check=False)
            self.store.update(session_id, status="failed", error=str(error)[:4000])
            raise

    def stop(self, session_id: str, *, remove_workspace: bool = False) -> SessionRecord:
        """Stop one owned container and optionally remove its generated workspace."""
        session_id = validate_session(session_id)
        record = self.store.get(session_id)
        if record is None:
            raise KeyError(session_id)
        if self._container_exists(record.container):
            self._run(["docker", "stop", "--time", "20", record.container])
            self._run(["docker", "rm", record.container])
        if remove_workspace:
            root = self.catalog.runtime.workspace_root.resolve(strict=True)
            workspace = Path(record.workspace).resolve(strict=True)
            if workspace.parent != root:
                raise RuntimeError("refusing unsafe workspace removal")
            shutil.rmtree(workspace)
            state = (self.catalog.runtime.session_state_root / session_id).resolve(strict=True)
            state_root = self.catalog.runtime.session_state_root.resolve(strict=True)
            if state.parent != state_root:
                raise RuntimeError("refusing unsafe state removal")
            shutil.rmtree(state)
        self.store.update(session_id, status="stopped", url="")
        stopped = self.store.get(session_id)
        if stopped is None:
            raise RuntimeError("session inventory disappeared after stop")
        return stopped
