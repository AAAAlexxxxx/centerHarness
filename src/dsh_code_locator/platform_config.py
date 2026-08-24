"""Validated administrator-owned catalog for the Harness launch portal."""

from __future__ import annotations

import ipaddress
import json
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

CATALOG_ID = re.compile(r"^[a-z][a-z0-9-]{0,63}$")
SERVER_NAME = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
ENV_NAME = re.compile(r"^[A-Z_][A-Z0-9_]*$")
DOCKER_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
PUBLIC_HOST = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]{0,252}$")


class CatalogError(ValueError):
    """Raised when administrator configuration is incomplete or unsafe."""


@dataclass(frozen=True)
class RepositoryConfig:
    id: str
    display_name: str
    mirror_path: Path
    default_revision: str


@dataclass(frozen=True)
class McpServerConfig:
    id: str
    display_name: str
    server_name: str
    url_env: str
    header_env: dict[str, str]


@dataclass(frozen=True)
class SkillConfig:
    id: str
    display_name: str
    bundled: bool
    path: Path | None


@dataclass(frozen=True)
class EnvironmentConfig:
    id: str
    display_name: str
    description: str
    env_file: Path
    docker_networks: tuple[str, ...]
    mcp_servers: tuple[str, ...]
    skills: tuple[str, ...]


@dataclass(frozen=True)
class ModeConfig:
    id: str
    display_name: str
    description: str
    agent_preset: str
    read_only: bool
    repository: str
    revision: str
    environment: str
    mcp_servers: tuple[str, ...]
    skills: tuple[str, ...]


@dataclass(frozen=True)
class RuntimeConfig:
    image: str
    workspace_root: Path
    session_state_root: Path
    host_bind: str
    public_host: str
    container_port: int
    memory_limit: str
    cpu_limit: str


@dataclass(frozen=True)
class PlatformCatalog:
    repositories: dict[str, RepositoryConfig]
    modes: dict[str, ModeConfig]
    environments: dict[str, EnvironmentConfig]
    mcp_servers: dict[str, McpServerConfig]
    skills: dict[str, SkillConfig]
    runtime: RuntimeConfig

    def resolve_mode_bundle(
        self, mode_id: str
    ) -> tuple[ModeConfig, RepositoryConfig, EnvironmentConfig, tuple[McpServerConfig, ...], tuple[SkillConfig, ...]]:
        """Resolve one administrator-owned mode into its complete launch bundle."""
        mode = _lookup(self.modes, mode_id, "mode")
        repository = _lookup(self.repositories, mode.repository, "repository")
        environment = _lookup(self.environments, mode.environment, "environment")
        return (
            mode,
            repository,
            environment,
            tuple(self.mcp_servers[item] for item in mode.mcp_servers),
            tuple(self.skills[item] for item in mode.skills),
        )


def _lookup(values: dict[str, Any], key: str, label: str) -> Any:
    try:
        return values[key]
    except KeyError as error:
        raise CatalogError(f"unknown {label}: {key}") from error


def _required_string(value: dict[str, Any], key: str, owner: str) -> str:
    result = value.get(key)
    if not isinstance(result, str) or not result.strip():
        raise CatalogError(f"{owner}.{key} must be a non-empty string")
    return result.strip()


def _id(value: dict[str, Any], owner: str) -> str:
    result = _required_string(value, "id", owner)
    if not CATALOG_ID.fullmatch(result):
        raise CatalogError(f"{owner}.id must match {CATALOG_ID.pattern}")
    return result


def _absolute_path(value: dict[str, Any], key: str, owner: str) -> Path:
    raw = _required_string(value, key, owner)
    result = Path(raw)
    if not (result.is_absolute() or PurePosixPath(raw).is_absolute()):
        raise CatalogError(f"{owner}.{key} must be an absolute host path")
    return result


def _revision(value: dict[str, Any], key: str, owner: str) -> str:
    result = _required_string(value, key, owner)
    if result.startswith("-") or len(result) > 256 or any(character.isspace() for character in result):
        raise CatalogError(f"{owner}.{key} must be a safe Git revision")
    return result


def _string_list(value: dict[str, Any], key: str, owner: str) -> tuple[str, ...]:
    result = value.get(key, [])
    if not isinstance(result, list) or any(not isinstance(item, str) or not item for item in result):
        raise CatalogError(f"{owner}.{key} must be a string list")
    if len(set(result)) != len(result):
        raise CatalogError(f"{owner}.{key} contains duplicates")
    return tuple(result)


def _objects(document: dict[str, Any], key: str) -> list[dict[str, Any]]:
    result = document.get(key, [])
    if not isinstance(result, list) or any(not isinstance(item, dict) for item in result):
        raise CatalogError(f"{key} must be an object list")
    return result


def _unique(items: list[Any], label: str) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for item in items:
        if item.id in result:
            raise CatalogError(f"duplicate {label}: {item.id}")
        result[item.id] = item
    return result


def load_catalog(path: str | Path) -> PlatformCatalog:
    """Load and validate a JSON catalog without resolving its secret values."""
    catalog_path = Path(path)
    try:
        document = json.loads(catalog_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise CatalogError(f"cannot load platform catalog {catalog_path}: {error}") from error
    if not isinstance(document, dict):
        raise CatalogError("platform catalog root must be an object")

    repositories = _unique(
        [
            RepositoryConfig(
                id=_id(item, f"repositories[{index}]"),
                display_name=_required_string(item, "display_name", f"repositories[{index}]"),
                mirror_path=_absolute_path(item, "mirror_path", f"repositories[{index}]"),
                default_revision=_revision(item, "default_revision", f"repositories[{index}]"),
            )
            for index, item in enumerate(_objects(document, "repositories"))
        ],
        "repository",
    )
    mcp_servers: dict[str, McpServerConfig] = {}
    for index, item in enumerate(_objects(document, "mcp_servers")):
        owner = f"mcp_servers[{index}]"
        item_id = _id(item, owner)
        server_name = _required_string(item, "server_name", owner)
        url_env = _required_string(item, "url_env", owner)
        headers = item.get("header_env", {})
        if not SERVER_NAME.fullmatch(server_name):
            raise CatalogError(f"{owner}.server_name must match {SERVER_NAME.pattern}")
        if not ENV_NAME.fullmatch(url_env):
            raise CatalogError(f"{owner}.url_env must be an environment variable name")
        if not isinstance(headers, dict) or any(
            not isinstance(key, str) or not key or not isinstance(value, str) or not ENV_NAME.fullmatch(value)
            for key, value in headers.items()
        ):
            raise CatalogError(f"{owner}.header_env must map header names to environment variable names")
        if item_id in mcp_servers:
            raise CatalogError(f"duplicate MCP server: {item_id}")
        mcp_servers[item_id] = McpServerConfig(
            id=item_id,
            display_name=_required_string(item, "display_name", owner),
            server_name=server_name,
            url_env=url_env,
            header_env=dict(headers),
        )
    skill_items: list[SkillConfig] = []
    for index, item in enumerate(_objects(document, "skills")):
        owner = f"skills[{index}]"
        bundled = bool(item.get("bundled", False))
        if bundled and "path" in item:
            raise CatalogError(f"{owner}.path is not allowed for an image-bundled skill")
        path = None if bundled else _absolute_path(item, "path", owner)
        skill_items.append(
            SkillConfig(
                id=_id(item, owner),
                display_name=_required_string(item, "display_name", owner),
                bundled=bundled,
                path=path,
            )
        )
    skills = _unique(skill_items, "skill")
    environments = _unique(
        [
            EnvironmentConfig(
                id=_id(item, f"environments[{index}]"),
                display_name=_required_string(item, "display_name", f"environments[{index}]"),
                description=str(item.get("description", "")),
                env_file=_absolute_path(item, "env_file", f"environments[{index}]"),
                docker_networks=_string_list(item, "docker_networks", f"environments[{index}]"),
                mcp_servers=_string_list(item, "mcp_servers", f"environments[{index}]"),
                skills=_string_list(item, "skills", f"environments[{index}]"),
            )
            for index, item in enumerate(_objects(document, "environments"))
        ],
        "environment",
    )
    modes = _unique(
        [
            ModeConfig(
                id=_id(item, f"modes[{index}]"),
                display_name=_required_string(item, "display_name", f"modes[{index}]"),
                description=str(item.get("description", "")),
                agent_preset=_required_string(item, "agent_preset", f"modes[{index}]"),
                read_only=bool(item.get("read_only", True)),
                repository=_required_string(item, "repository", f"modes[{index}]"),
                revision=_revision(item, "revision", f"modes[{index}]"),
                environment=_required_string(item, "environment", f"modes[{index}]"),
                mcp_servers=_string_list(item, "mcp_servers", f"modes[{index}]"),
                skills=_string_list(item, "skills", f"modes[{index}]"),
            )
            for index, item in enumerate(_objects(document, "modes"))
        ],
        "mode",
    )
    if not repositories or not environments or not modes:
        raise CatalogError("catalog requires at least one repository, environment, and mode")

    for environment in environments.values():
        for network in environment.docker_networks:
            if not DOCKER_NAME.fullmatch(network):
                raise CatalogError(f"environment {environment.id} has an invalid Docker network")
        missing_mcp = set(environment.mcp_servers).difference(mcp_servers)
        missing_skills = set(environment.skills).difference(skills)
        if missing_mcp or missing_skills:
            raise CatalogError(f"environment {environment.id} references unknown capabilities")
    for mode in modes.values():
        if not mode.read_only:
            raise CatalogError(f"mode {mode.id} is writable; this deployment only supports read-only modes")
        if mode.repository not in repositories or mode.environment not in environments:
            raise CatalogError(f"mode {mode.id} references an unknown repository or environment")
        if set(mode.mcp_servers).difference(mcp_servers) or set(mode.skills).difference(skills):
            raise CatalogError(f"mode {mode.id} references unknown capabilities")
        environment = environments[mode.environment]
        if set(mode.mcp_servers).difference(environment.mcp_servers) or set(mode.skills).difference(environment.skills):
            raise CatalogError(f"mode {mode.id} requests capabilities not allowed by environment {environment.id}")

    runtime_value = document.get("runtime")
    if not isinstance(runtime_value, dict):
        raise CatalogError("runtime must be an object")
    image = _required_string(runtime_value, "image", "runtime")
    if image.startswith("-") or any(character.isspace() for character in image):
        raise CatalogError("runtime.image is invalid")
    host_bind = _required_string(runtime_value, "host_bind", "runtime")
    try:
        parsed_bind = ipaddress.ip_address(host_bind)
    except ValueError as error:
        raise CatalogError("runtime.host_bind must be an IP address") from error
    if parsed_bind.version != 4:
        raise CatalogError("runtime.host_bind currently supports IPv4 only")
    public_host = _required_string(runtime_value, "public_host", "runtime")
    if not PUBLIC_HOST.fullmatch(public_host):
        raise CatalogError("runtime.public_host must be an IPv4 address or DNS hostname without a port")
    container_port = int(runtime_value.get("container_port", 3080))
    if not 1 <= container_port <= 65535:
        raise CatalogError("runtime.container_port must be between 1 and 65535")
    runtime = RuntimeConfig(
        image=image,
        workspace_root=_absolute_path(runtime_value, "workspace_root", "runtime"),
        session_state_root=_absolute_path(runtime_value, "session_state_root", "runtime"),
        host_bind=host_bind,
        public_host=public_host,
        container_port=container_port,
        memory_limit=str(runtime_value.get("memory_limit", "2g")),
        cpu_limit=str(runtime_value.get("cpu_limit", "2.0")),
    )
    return PlatformCatalog(repositories, modes, environments, mcp_servers, skills, runtime)
