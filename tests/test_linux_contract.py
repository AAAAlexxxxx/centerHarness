from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from dsh_code_locator import entrypoint, portal, session_cli


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "module_main,module_sys",
    (
        (entrypoint.main, entrypoint.sys),
        (portal.main, portal.sys),
        (session_cli.main, session_cli.sys),
    ),
)
def test_service_entrypoints_reject_native_windows(module_main: object, module_sys: object) -> None:
    with patch.object(module_sys, "platform", "win32"), pytest.raises(SystemExit, match="Linux"):
        module_main()  # type: ignore[operator]


def test_repository_enforces_lf_for_linux_assets() -> None:
    attributes = (PROJECT_ROOT / ".gitattributes").read_text(encoding="utf-8")
    for expected in ("*.sh text eol=lf", "Dockerfile text eol=lf", "*.py text eol=lf"):
        assert expected in attributes
