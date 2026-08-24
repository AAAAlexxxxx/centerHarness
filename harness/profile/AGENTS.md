# Runtime Profile Guide

## Files

- `cordis.patch.yml`: overrides upstream Harness host composition and inserts the built-in Python code-search MCP.
- `package.json` and `pnpm-workspace.yaml`: make this directory a valid Harness profile bundle.

## Invariants

- Web binds inside the container; Docker controls host publication.
- Model, port, preset, and remote endpoints come from environment variables.
- Sandbox is read-only, approval policy is `never`, and only the read-only permission preset is available.
- The built-in MCP command is a fixed Python argv, not user input.
- Per-session remote MCP servers belong in the generated patch, not this static file.

After changes, dump the composed profile using the pinned built CLI. Confirm shell/edit tools remain absent and inspect the final Web host, permission, preset, and MCP rows.
