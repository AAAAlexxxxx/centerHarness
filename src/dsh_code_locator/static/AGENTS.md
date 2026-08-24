# Portal Static Assets Guide

## Ownership

- `portal.css`: product palette, layout, responsive behavior, table/status styles, and accessible interaction states.
- `portal.js`: progressive enhancement for the selected Mode summary and duplicate-submit prevention.

## Rules

- Keep this layer dependency-free unless a future requirement clearly justifies a front-end build system.
- The browser must expose only Mode selection. The Python server resolves the full Bundle and rejects extra API fields.
- Build DOM with safe APIs and use template-provided constrained IDs. Never render secrets, env-file paths, or raw HTML from API values.
- Preserve no-JavaScript form usability and keyboard/touch behavior.
- New asset extensions must be added to `pyproject.toml` package data.
- Prefer CSS variables and existing components; test desktop and narrow layouts after visual changes.
