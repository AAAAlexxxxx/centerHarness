from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dsh_code_locator.session_cli import create_workspace


class WorkspaceManagerTest(unittest.TestCase):
    def test_mirror_to_self_contained_workspace(self) -> None:
        with tempfile.TemporaryDirectory(prefix="dsh-workspace-") as temporary:
            root = Path(temporary)
            source = root / "source"
            source.mkdir()
            subprocess.run(["git", "init"], cwd=source, capture_output=True, check=True)
            subprocess.run(["git", "config", "user.name", "PoC Test"], cwd=source, check=True)
            subprocess.run(["git", "config", "user.email", "poc@example.invalid"], cwd=source, check=True)
            (source / "README.md").write_text("hello\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=source, check=True)
            subprocess.run(["git", "commit", "-m", "initial"], cwd=source, capture_output=True, check=True)
            mirrors = root / "data" / "git-mirrors"
            mirrors.mkdir(parents=True)
            subprocess.run(["git", "clone", "--mirror", str(source), str(mirrors / "demo.git")], capture_output=True, check=True)
            with patch.dict(os.environ, {"DATA_ROOT": str(root / "data")}, clear=False):
                workspace = create_workspace("demo", "HEAD", "session-test")
            subject = subprocess.run(
                ["git", "-C", str(workspace), "log", "-1", "--format=%s"],
                text=True,
                capture_output=True,
                check=True,
            ).stdout.strip()
            self.assertEqual(subject, "initial")
            self.assertTrue((workspace / ".git").is_dir())


if __name__ == "__main__":
    unittest.main()

