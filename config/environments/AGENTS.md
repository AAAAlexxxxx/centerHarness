# Environment File Guide

## Purpose

Files here are templates for administrator-managed runtime environments. Copy an example outside the repository (normally `/data/dsh-environments/<name>.env`) and insert real values there.

## Expected values

- Model endpoint, model API key, and model name.
- Remote Streamable HTTP MCP endpoint variables named by the catalog.
- Authorization/header variables named by the catalog.

## Security rules

- Commit examples only; real `.env` files are ignored and should be mode `0600`.
- Do not expose env-file contents through the catalog API, portal, SQLite, generated patch, error messages, or tests.
- Prefer scoped, short-lived MCP credentials. A database MCP must use a database identity that is itself read-only.
- Adding a variable does not activate it. It must be referenced by an approved catalog MCP definition or the runtime entrypoint.
- Rotate deployment secrets outside this repository and restart affected sessions after rotation.
