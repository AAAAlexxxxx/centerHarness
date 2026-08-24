# Vendored Dependency Guide

`deepseek-harness` is a full nested checkout of the official upstream repository. Its exact expected commit is stored in sibling file `deepseek-harness.commit` at the project root.

Do not casually edit vendored source. Prefer company overlays under `harness/` and Python integration under `src/`. If an upstream patch is unavoidable:

1. Read and follow the upstream `deepseek-harness/AGENTS.md` and every deeper applicable instruction.
2. Make the smallest source change and add upstream-style tests/documentation.
3. Run `pnpm install --frozen-lockfile` and `pnpm run build:official`.
4. Record why the fork is required and how to retire it in root documentation.
5. Keep the nested Git status intentional and never delete its `.git` metadata.

Never edit generated `node_modules`, `lib`, or `dist` output. Docker rebuilds them from the reviewed source commit.
