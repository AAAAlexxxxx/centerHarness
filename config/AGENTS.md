# Configuration Catalog Guide

## Purpose

This directory contains administrator-owned examples for the platform capability catalog. `platform.example.json` is copied to the ignored `platform.json` in a deployment.

## Catalog model

- `repositories`: approved bare Git mirrors and default revisions.
- `modes`: user-visible IDs plus the fixed repository, revision, environment, MCP, Skill, and Harness preset Bundle.
- `environments`: env-file path, Docker networks, and environment allowlists.
- `mcp_servers`: display metadata plus names of environment variables that hold URL/header values.
- `skills`: image-bundled Skills by default, or explicitly approved external host directories containing `SKILL.md`.
- `runtime`: image, workspace/state roots, published host, port, and resource limits.

Each Mode's capabilities must be a subset of its fixed Environment. The user selects only the Mode ID; the server resolves every other value from administrator configuration.

## Rules for future agents

- Never place actual keys, tokens, passwords, internal certificates, or production endpoints in committed examples.
- Use stable lowercase kebab-case IDs. Renaming an ID is a migration because SQLite session inventory may retain it.
- Deployment paths use absolute POSIX syntax as seen inside the Linux control-plane container. Compose always mounts the selected Linux host data root at container path `/data`.
- Network names must already exist and must be administrator approved.
- Add parser and allowlist tests in `tests/test_platform.py` for new fields.
- Keep `README.md`, `docs/platform-architecture.md`, and the Web catalog projection in sync when extending this schema.

## Validation

Load the example through `dsh_code_locator.platform_config.load_catalog`; a JSON parse alone is not sufficient because cross-references and security constraints are validated in Python.
