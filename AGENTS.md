# DeepSeek Harness Workspace Platform — Agent Guide

## Mission

This repository is a self-hosted internal platform, not a standalone MCP server. A user selects only a read-only Mode. The administrator-owned Mode Bundle fixes repository revision, environment, MCP servers, and Skills; the Python control plane creates a workspace and starts one isolated DeepSeek Harness Web runtime.

## Read before changing code

1. Read `README.md` for deployment and operator workflow.
2. Read `docs/platform-architecture.md` for trust boundaries and lifecycle.
3. Read the nearest child `AGENTS.md`; deeper instructions override this file for that subtree.
4. When changing vendored Harness integration, also read `vendor/AGENTS.md` and the upstream `vendor/deepseek-harness/AGENTS.md`.

## Architectural invariants

- Linux and WSL2 Linux are the only supported execution environments. Project commands, paths, file modes, Docker socket handling, and deployment documentation must use Linux semantics.
- Custom platform code stays in Python 3.11+ unless a browser-only interaction requires JavaScript.
- The portal and public launch API may submit only a Mode ID. Never accept repository revisions, images, commands, mounts, networks, environment variables, MCP URLs, Skills, or secret values from users.
- View runtimes remain read-only at every layer: Harness preset, tool composition, Docker mounts, container hardening, network policy, and downstream database credentials.
- Database access terminates at an administrator-owned read-only MCP Gateway. Never add a generic SQL shell or raw production credential.
- Generated Cordis patches contain environment-variable references only, never secret values.
- The runtime never receives the Docker socket. Only the trusted control plane may use it.
- Keep `vendor/deepseek-harness.commit`, the vendored checkout, Docker labels, and documentation version claims aligned.

## Standard workflow

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[test]"
.venv/bin/python -m pytest -q
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m compileall -q src tests
.venv/bin/python -m pip check
```

For Harness source changes, additionally run from `vendor/deepseek-harness`:

```text
corepack pnpm install --frozen-lockfile
corepack pnpm run build:official
```

For Docker changes, run `bash scripts/linux-validate.sh --build-images` inside Linux/WSL2. Report an unavailable Docker CLI/daemon rather than claiming an image build passed.

## Repository hygiene

- Use `apply_patch` for source edits.
- Do not edit `.venv`, `.npm-cache`, `.pytest_cache`, `__pycache__`, `*.egg-info`, generated `data/`, upstream `node_modules`, `lib`, or `dist` output.
- Preserve the nested upstream Git repository under `vendor/deepseek-harness`.
- Add or update tests with behavior changes. Update the nearest `AGENTS.md` when a directory's responsibility or extension contract changes.
- Keep human-facing setup in `README.md`; keep agent constraints and extension instructions in `AGENTS.md`.

## Definition of done

A change is complete only when the relevant tests pass, the portal/API contract remains documented, secrets are absent from generated artifacts and logs, and deployment instructions still match the actual files.
