---
name: service-architecture
description: Use when locating service entry points, tracing calls across modules, or relating code to the team's runtime architecture.
---

# Service architecture analysis

Use the code-search MCP to establish every code claim. Start from public entry points, follow exact identifiers through interfaces and implementations, and read each decisive source range before concluding.

When an environment MCP is available, use it only for read-only context that cannot be established from the repository. Never infer authorization to modify data or operate a service.

Return file paths and line ranges for code evidence. Separate confirmed calls from framework wiring, reflection, generated code, or other heuristic links.
