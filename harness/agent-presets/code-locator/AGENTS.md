# Code Locator Preset Guide

This preset is the View-mode agent plane. `preset.yml` contains display metadata; `agent.cordis.yml` composes persona, compaction, ask-user, Skill loading, and Skill invocation.

Do not add Bash, arbitrary process execution, file editing, workflow execution, Web search, subagents, or generic database tools. Code and Git evidence should come through the fixed Python `code_search` MCP. Skills load only from `/opt/session-skills`; they are bundled into the immutable Runtime image by default, with optional catalog-approved read-only host mounts for exceptional hot-update cases.

Persona changes should preserve evidence requirements: cite paths and line numbers, identify heuristic symbol results, and never claim operational actions were performed. Test final preset composition with the pinned Harness CLI.
