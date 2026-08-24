# Portal Template Guide

`index.html` is the server-rendered launch and session-inventory page. It receives only `_catalog_view` output plus sanitized session records and an optional bounded error message.

Keep the single `mode` form field aligned with `portal.launch_form` and `LaunchRequest`. Do not add repository, revision, environment, MCP, Skill, endpoint URL, environment variable, token, host path, or Docker fields to the user form. Use semantic controls, labels, table headers, `aria-live` for dynamic summaries, and a functional no-JavaScript path.

When adding another page, document its route, input data, API dependencies, and authorization assumptions in `docs/frontend.md`, then add TestClient coverage.
