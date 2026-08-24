"""Python MCP server exposing the read-only code locator tool catalog."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from mcp.server import MCPServer

from .locator import CodeLocator

mcp = MCPServer(
    "dsh-code-search",
    instructions=(
        "Read-only repository inspection tools. Paths are relative to /workspace. "
        "Cite files and line ranges, and verify heuristic symbol results by reading source."
    ),
)


@lru_cache(maxsize=1)
def get_locator() -> CodeLocator:
    return CodeLocator(os.environ.get("WORKSPACE", "/workspace"))


@mcp.tool()
def read_file(path: str, start_line: int = 1, end_line: int | None = None) -> dict[str, Any]:
    """Read a bounded UTF-8 file range under the workspace with numbered lines."""
    return get_locator().read_file(path, start_line, end_line)


@mcp.tool()
def list_directory(path: str = ".", max_results: int = 200) -> dict[str, Any]:
    """List one workspace directory without following paths outside it."""
    return get_locator().list_directory(path, max_results)


@mcp.tool()
def find_file(
    name: str | None = None,
    glob: str | None = None,
    hidden: bool = False,
    max_results: int = 100,
) -> dict[str, Any]:
    """Find repository files using ripgrep ignore rules and an optional glob."""
    return get_locator().find_file(name, glob, hidden, max_results)


@mcp.tool()
def grep_code(
    query: str,
    regex: bool = False,
    case_sensitive: bool = False,
    glob: str | None = None,
    context_lines: int = 2,
    max_results: int = 100,
    hidden: bool = False,
) -> dict[str, Any]:
    """Search repository text and return file, line, code, and nearby context."""
    return get_locator().grep_code(query, regex, case_sensitive, glob, context_lines, max_results, hidden)


@mcp.tool()
def search_text(
    query: str,
    regex: bool = False,
    case_sensitive: bool = False,
    glob: str | None = None,
    context_lines: int = 2,
    max_results: int = 100,
    hidden: bool = False,
) -> dict[str, Any]:
    """Alias of grep_code for literal or regular-expression repository search."""
    return get_locator().grep_code(query, regex, case_sensitive, glob, context_lines, max_results, hidden)


@mcp.tool()
def find_symbol(
    name: str,
    kind: str = "any",
    language: str = "auto",
    glob: str | None = None,
    context_lines: int = 2,
    max_results: int = 100,
) -> dict[str, Any]:
    """Find likely class, interface, method, function, or type declarations."""
    return get_locator().find_symbol(name, kind, language, glob, context_lines, max_results)


@mcp.tool()
def find_method(
    name: str,
    language: str = "auto",
    glob: str | None = None,
    context_lines: int = 2,
    max_results: int = 100,
) -> dict[str, Any]:
    """Find likely method declarations and call-shaped candidates."""
    return get_locator().find_method(
        name,
        language=language,
        glob=glob,
        context_lines=context_lines,
        max_results=max_results,
    )


@mcp.tool()
def find_references(
    name: str,
    language: str = "auto",
    glob: str | None = None,
    context_lines: int = 2,
    max_results: int = 200,
) -> dict[str, Any]:
    """Find exact textual identifier references with nearby context."""
    return get_locator().find_references(name, language, glob, context_lines, max_results)


@mcp.tool()
def find_implementations(
    name: str,
    language: str = "java",
    glob: str | None = None,
    context_lines: int = 3,
    max_results: int = 100,
) -> dict[str, Any]:
    """Find Java classes, records, or enums implementing or extending a type."""
    return get_locator().find_implementations(name, language, glob, context_lines, max_results)


@mcp.tool()
def git_log(revision: str | None = None, path: str | None = None, max_count: int = 30) -> dict[str, Any]:
    """Read commit history, optionally for one revision and/or workspace path."""
    return get_locator().git_log(revision, path, max_count)


@mcp.tool()
def git_show(revision: str = "HEAD", path: str | None = None) -> dict[str, Any]:
    """Show bounded commit metadata, diff statistics, and patch text."""
    return get_locator().git_show(revision, path)


@mcp.tool()
def git_diff(
    from_revision: str = "HEAD^",
    to_revision: str = "HEAD",
    path: str | None = None,
) -> dict[str, Any]:
    """Compare two Git revisions and return a bounded patch."""
    return get_locator().git_diff(from_revision, to_revision, path)


@mcp.tool()
def git_blame(
    path: str,
    start_line: int = 1,
    end_line: int | None = None,
    revision: str = "HEAD",
) -> dict[str, Any]:
    """Read line-level authorship and dates for a bounded file range."""
    return get_locator().git_blame(path, start_line, end_line, revision)


def main() -> None:
    """Run the MCP server on stdio."""
    get_locator()
    mcp.run()


if __name__ == "__main__":
    main()

