# Test Suite Guide

## Coverage responsibilities

- `test_locator.py`: path containment, search/symbol behavior, Git evidence, and injection rejection.
- `test_mcp_server.py`: real MCP in-memory handshake, tool listing, and tool invocation.
- `test_session_cli.py`: real local Git mirror to detached self-contained workspace.
- `test_platform.py`: catalog allowlists, secret-free patches, Docker argv/network orchestration, SQLite-backed portal/API, templates, and static assets.
- `test_image_cli.py`: pinned-revision image build/push command construction.
- `test_linux_contract.py`: Linux-only CLI guards and LF repository policy.

## Rules for future agents

- Tests must run without Docker, external networks, production repositories, or real secrets.
- Use temporary directories and tiny local Git repositories.
- Inject fake Docker runners; assert argv and absence of secret values rather than mocking the entire orchestrator.
- Add a regression test for every security-boundary fix.
- Keep unit tests deterministic, but treat Linux/WSL2 behavior and POSIX deployment paths as authoritative.
- Run both `pytest` and `unittest discover` because maintainers may use either.
