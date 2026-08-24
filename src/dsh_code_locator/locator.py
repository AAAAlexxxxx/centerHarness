"""Read-only repository search and Git analysis primitives."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

DEFAULT_TIMEOUT_SECONDS = 30
MAX_COMMAND_OUTPUT = 8 * 1024 * 1024
MAX_READ_BYTES = 1024 * 1024
MAX_TOOL_TEXT = 120_000
IDENTIFIER = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*$")
REVISION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/@{}~^:+-]*$")


def _clamp(value: int | None, fallback: int, minimum: int, maximum: int) -> int:
    if value is None or isinstance(value, bool):
        return fallback
    return min(maximum, max(minimum, int(value)))


def _truncate(value: str, maximum: int = MAX_TOOL_TEXT) -> dict[str, Any]:
    if len(value) <= maximum:
        return {"text": value, "truncated": False}
    omitted = len(value) - maximum
    return {
        "text": f"{value[:maximum]}\n... output truncated ({omitted} characters omitted)",
        "truncated": True,
    }


def _normalize_rg_path(value: str) -> str:
    return value.replace("\\", "/").removeprefix("./")


def _run(
    command: str,
    arguments: list[str],
    *,
    cwd: Path,
    allowed_exit_codes: tuple[int, ...] = (),
    environment: dict[str, str] | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(
            [command, *arguments],
            cwd=cwd,
            env=environment,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError(f"{command} failed: {error}") from error
    if len(result.stdout) + len(result.stderr) > MAX_COMMAND_OUTPUT:
        raise RuntimeError(f"{command} output exceeded {MAX_COMMAND_OUTPUT} characters")
    if result.returncode != 0 and result.returncode not in allowed_exit_codes:
        detail = result.stderr.strip() or result.stdout.strip() or "no diagnostic output"
        raise RuntimeError(f"{command} failed (exit {result.returncode}): {detail}")
    return result


def _validate_revision(value: str, label: str = "revision") -> str:
    if not value or len(value) > 256 or value.startswith("-") or not REVISION.fullmatch(value):
        raise ValueError(f"{label} contains unsupported characters")
    return value


class CodeLocator:
    """A path-contained, read-only facade over ripgrep and Git."""

    def __init__(self, workspace: str | Path) -> None:
        root = Path(workspace)
        if not root.is_absolute():
            raise ValueError("WORKSPACE must be an absolute path")
        self.workspace = root.resolve(strict=True)
        if not self.workspace.is_dir():
            raise ValueError("WORKSPACE must be a directory")

    def resolve_path(self, user_path: str = ".", *, must_exist: bool = True) -> Path:
        if not isinstance(user_path, str) or "\0" in user_path:
            raise ValueError("path must be a string without NUL bytes")
        supplied = Path(user_path or ".")
        if supplied.is_absolute():
            raise ValueError("absolute paths are not allowed; paths are relative to /workspace")
        candidate = self.workspace.joinpath(supplied).resolve(strict=False)
        if candidate != self.workspace and self.workspace not in candidate.parents:
            raise ValueError("path or symlink target escapes the workspace")
        if must_exist:
            candidate = candidate.resolve(strict=True)
            if candidate != self.workspace and self.workspace not in candidate.parents:
                raise ValueError("path or symlink target escapes the workspace")
        return candidate

    def display_path(self, path: Path) -> str:
        relative = path.relative_to(self.workspace).as_posix()
        return relative or "."

    def read_file(
        self,
        path: str,
        start_line: int = 1,
        end_line: int | None = None,
    ) -> dict[str, Any]:
        target = self.resolve_path(path)
        if not target.is_file():
            raise ValueError("path is not a regular file")
        if target.stat().st_size > MAX_READ_BYTES:
            raise ValueError(f"file is larger than {MAX_READ_BYTES} bytes")
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        total = max(1, len(lines))
        start = _clamp(start_line, 1, 1, total)
        end = _clamp(end_line, min(total, start + 199), start, min(total, start + 999))
        content = "\n".join(f"{number}: {line}" for number, line in enumerate(lines[start - 1 : end], start))
        return {
            "file": self.display_path(target),
            "start_line": start,
            "end_line": end,
            "total_lines": len(lines),
            "content": content,
        }

    def list_directory(self, path: str = ".", max_results: int = 200) -> dict[str, Any]:
        target = self.resolve_path(path)
        if not target.is_dir():
            raise ValueError("path is not a directory")
        maximum = _clamp(max_results, 200, 1, 1000)
        children = sorted(target.iterdir(), key=lambda item: item.name.casefold())
        entries: list[dict[str, Any]] = []
        for child in children[:maximum]:
            info = child.lstat()
            kind = "symlink" if child.is_symlink() else "directory" if child.is_dir() else "file" if child.is_file() else "other"
            entry: dict[str, Any] = {
                "name": child.name,
                "path": self.display_path(child),
                "type": kind,
            }
            if kind == "file":
                entry["size"] = info.st_size
            entries.append(entry)
        return {"directory": self.display_path(target), "entries": entries, "truncated": len(children) > len(entries)}

    def find_file(
        self,
        name: str | None = None,
        glob: str | None = None,
        hidden: bool = False,
        max_results: int = 100,
    ) -> dict[str, Any]:
        maximum = _clamp(max_results, 100, 1, 1000)
        arguments = ["--files", "--color", "never"]
        if hidden:
            arguments.append("--hidden")
        if glob:
            arguments.extend(["--glob", glob])
        if name:
            arguments.extend(["--glob", f"*{name}*"])
        result = _run("rg", arguments, cwd=self.workspace, allowed_exit_codes=(1,))
        all_files = [_normalize_rg_path(line) for line in result.stdout.splitlines() if line]
        return {"files": all_files[:maximum], "truncated": len(all_files) > maximum}

    def grep_code(
        self,
        query: str,
        regex: bool = False,
        case_sensitive: bool = False,
        glob: str | None = None,
        context_lines: int = 2,
        max_results: int = 100,
        hidden: bool = False,
    ) -> dict[str, Any]:
        if not query or len(query) > 4000:
            raise ValueError("query must contain 1-4000 characters")
        maximum = _clamp(max_results, 100, 1, 500)
        arguments = ["--json", "--line-number", "--column", "--color", "never", "--max-filesize", "2M"]
        if not case_sensitive:
            arguments.append("--ignore-case")
        if not regex:
            arguments.append("--fixed-strings")
        if hidden:
            arguments.append("--hidden")
        if glob:
            arguments.extend(["--glob", glob])
        arguments.extend(["--", query, "."])
        result = _run("rg", arguments, cwd=self.workspace, allowed_exit_codes=(1,))

        matches: list[dict[str, Any]] = []
        for line in result.stdout.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("type") != "match":
                continue
            data = event["data"]
            submatches = data.get("submatches") or []
            code = str(data.get("lines", {}).get("text", "")).rstrip("\r\n")
            matches.append(
                {
                    "file": _normalize_rg_path(str(data.get("path", {}).get("text", ""))),
                    "line": int(data.get("line_number", 0)),
                    "column": int(submatches[0].get("start", 0)) + 1 if submatches else 1,
                    "code": code[:4000],
                    "code_truncated": len(code) > 4000,
                }
            )
            if len(matches) >= maximum:
                break

        context = _clamp(context_lines, 2, 0, 10)
        cache: dict[str, list[str]] = {}
        cache_bytes = 0
        for match in matches:
            if context == 0:
                continue
            file_name = match["file"]
            lines = cache.get(file_name)
            if lines is None:
                target = self.resolve_path(file_name)
                size = target.stat().st_size
                if size > 2 * 1024 * 1024 or cache_bytes + size > 16 * 1024 * 1024:
                    match["range"] = f"L{match['line']}"
                    match["context"] = match["code"]
                    continue
                lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
                cache[file_name] = lines
                cache_bytes += size
            start = max(1, match["line"] - context)
            end = min(len(lines), match["line"] + context)
            rendered = [f"{number}: {lines[number - 1][:4000]}" for number in range(start, end + 1)]
            match["range"] = f"L{start}-L{end}"
            match["context"] = "\n".join(rendered)
        return {"query": query, "matches": matches, "truncated": len(matches) >= maximum}

    def find_symbol(
        self,
        name: str,
        kind: str = "any",
        language: str = "auto",
        glob: str | None = None,
        context_lines: int = 2,
        max_results: int = 100,
    ) -> dict[str, Any]:
        if not IDENTIFIER.fullmatch(name):
            raise ValueError("name must be an identifier")
        escaped = re.escape(name)
        if kind == "class":
            query = rf"\b(?:class|record|enum|struct|trait)\s+{escaped}\b"
        elif kind == "interface":
            query = rf"\binterface\s+{escaped}\b"
        elif kind in {"method", "function"}:
            query = rf"\b{escaped}\s*\("
        elif kind == "any":
            query = rf"\b(?:class|interface|record|enum|struct|trait|type|def|fn|function)\s+{escaped}\b|\b{escaped}\s*\("
        else:
            raise ValueError("kind must be any, class, interface, method, or function")
        result = self.grep_code(
            query,
            regex=True,
            case_sensitive=True,
            glob="*.java" if language == "java" else glob,
            context_lines=context_lines,
            max_results=max_results,
        )
        return {"symbol": name, "kind": kind, "language": language, "candidates": result["matches"], "truncated": result["truncated"]}

    def find_method(self, name: str, **options: Any) -> dict[str, Any]:
        return self.find_symbol(name, kind="method", **options)

    def find_references(
        self,
        name: str,
        language: str = "auto",
        glob: str | None = None,
        context_lines: int = 2,
        max_results: int = 200,
    ) -> dict[str, Any]:
        if not IDENTIFIER.fullmatch(name):
            raise ValueError("name must be an identifier")
        result = self.grep_code(
            rf"\b{re.escape(name)}\b",
            regex=True,
            case_sensitive=True,
            glob="*.java" if language == "java" else glob,
            context_lines=context_lines,
            max_results=max_results,
        )
        return {"symbol": name, "references": result["matches"], "truncated": result["truncated"]}

    def find_implementations(
        self,
        name: str,
        language: str = "java",
        glob: str | None = None,
        context_lines: int = 3,
        max_results: int = 100,
    ) -> dict[str, Any]:
        if not IDENTIFIER.fullmatch(name):
            raise ValueError("name must be an identifier")
        query = rf"\b(?:class|record|enum)\s+[A-Za-z_$][A-Za-z0-9_$]*[^\n{{]*(?:implements|extends)[^\n{{]*\b{re.escape(name)}\b"
        result = self.grep_code(
            query,
            regex=True,
            case_sensitive=True,
            glob="*.java" if language == "java" else glob,
            context_lines=context_lines,
            max_results=max_results,
        )
        return {"symbol": name, "implementations": result["matches"], "truncated": result["truncated"]}

    def _run_git(self, arguments: list[str], *, allowed_exit_codes: tuple[int, ...] = ()) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        environment.update(
            {
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": "NUL" if os.name == "nt" else "/dev/null",
                "GIT_PAGER": "cat",
                "GIT_TERMINAL_PROMPT": "0",
                "GIT_OPTIONAL_LOCKS": "0",
                "GIT_LFS_SKIP_SMUDGE": "1",
            }
        )
        return _run("git", arguments, cwd=self.workspace, allowed_exit_codes=allowed_exit_codes, environment=environment)

    def _ensure_git_repository(self) -> None:
        result = self._run_git(["rev-parse", "--is-inside-work-tree"])
        if result.stdout.strip() != "true":
            raise ValueError("/workspace is not a Git worktree")

    def git_log(self, revision: str | None = None, path: str | None = None, max_count: int = 30) -> dict[str, Any]:
        self._ensure_git_repository()
        maximum = _clamp(max_count, 30, 1, 200)
        arguments = ["log", f"--max-count={maximum}", "--date=iso-strict", "--pretty=format:%H%x09%an%x09%ae%x09%ad%x09%s"]
        if revision:
            arguments.append(_validate_revision(revision))
        if path:
            arguments.extend(["--", self.display_path(self.resolve_path(path))])
        result = self._run_git(arguments)
        commits = []
        for line in result.stdout.splitlines():
            commit, author, email, date, subject = (line.split("\t", 4) + [""] * 5)[:5]
            commits.append({"commit": commit, "author": author, "email": email, "date": date, "subject": subject})
        return {"commits": commits}

    def git_show(self, revision: str = "HEAD", path: str | None = None) -> dict[str, Any]:
        self._ensure_git_repository()
        checked = _validate_revision(revision)
        arguments = ["show", "--no-ext-diff", "--no-textconv", "--date=iso-strict", "--format=fuller", "--stat", "--patch", checked]
        if path:
            arguments.extend(["--", self.display_path(self.resolve_path(path))])
        return {"revision": checked, **_truncate(self._run_git(arguments).stdout)}

    def git_diff(self, from_revision: str = "HEAD^", to_revision: str = "HEAD", path: str | None = None) -> dict[str, Any]:
        self._ensure_git_repository()
        source = _validate_revision(from_revision, "from_revision")
        target = _validate_revision(to_revision, "to_revision")
        arguments = ["diff", "--no-ext-diff", "--no-textconv", "--stat", "--patch", source, target]
        if path:
            arguments.extend(["--", self.display_path(self.resolve_path(path))])
        result = self._run_git(arguments, allowed_exit_codes=(1,))
        return {"from": source, "to": target, **_truncate(result.stdout)}

    def git_blame(
        self,
        path: str,
        start_line: int = 1,
        end_line: int | None = None,
        revision: str = "HEAD",
    ) -> dict[str, Any]:
        self._ensure_git_repository()
        target = self.resolve_path(path)
        start = _clamp(start_line, 1, 1, 1_000_000)
        end = _clamp(end_line, start, start, min(1_000_000, start + 499))
        checked = _validate_revision(revision)
        result = self._run_git(["blame", "--date=iso-strict", f"-L{start},{end}", checked, "--", self.display_path(target)])
        return {
            "file": self.display_path(target),
            "start_line": start,
            "end_line": end,
            "revision": checked,
            **_truncate(result.stdout),
        }
