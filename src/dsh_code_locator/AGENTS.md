# Python Package Guide

## Module ownership

- `portal.py`: FastAPI HTML/API boundary and safe catalog projection.
- `platform_config.py`: parse and validate administrator catalog.
- `platform_orchestrator.py`: session lifecycle, Docker argv, network attachment, health wait, and cleanup.
- `session_store.py`: thread-safe SQLite session inventory; no secrets.
- `session_cli.py`: Git workspace lifecycle and compatibility CLI.
- `runtime_patch.py`: secret-free remote MCP Cordis generation.
- `entrypoint.py`: seed Harness profile and exec the built CLI.
- `image_cli.py`: Docker build/push checks and pinned upstream Harness update workflow.
- `locator.py`: workspace-contained read-only code/Git operations.
- `mcp_server.py`: MCP protocol adapter over `locator.py`.
- `templates/` and `static/`: server-rendered Web portal.

## Dependency direction

`portal → orchestrator → config/session_store/session_cli/runtime_patch`. The MCP path is `mcp_server → locator`. `entrypoint` should stay a small process launcher. Avoid importing FastAPI into lifecycle or locator modules.

## Security and implementation rules

- Runtime/service CLI entrypoints must reject native non-Linux execution; tests may instantiate pure Python components on another host, but Linux/WSL2 behavior is authoritative.
- Use subprocess argv arrays with `shell=False`; validate user-controlled revisions and IDs before Git/Docker calls.
- Resolve and contain every user-supplied workspace path.
- Public launch input is only a Mode ID. Docker options, repository/revision, images, networks, mounts, MCP/Skills, and environment files come only from the resolved Mode Bundle and validated catalog objects.
- Never log or persist env-file contents. Generated patches use `process.env.NAME` references.
- Blocking Git/Docker work is dispatched with `asyncio.to_thread` from async routes.
- Preserve injectable runners/stores so lifecycle logic remains unit-testable without Docker.
- Convert expected user/config errors to bounded HTTP errors; do not expose tracebacks.

Behavior changes require tests under `tests`. Changes to public API payloads or catalog fields require documentation updates.
