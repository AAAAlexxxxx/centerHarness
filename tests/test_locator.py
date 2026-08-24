from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from dsh_code_locator.locator import CodeLocator


class LocatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="dsh-locator-")
        self.root = Path(self.temporary.name)
        source = self.root / "src"
        source.mkdir()
        (source / "PaymentService.java").write_text(
            "package demo;\npublic interface PaymentService {\n  void retryPayment(String id);\n}\n",
            encoding="utf-8",
        )
        (source / "DefaultPaymentService.java").write_text(
            "package demo;\npublic class DefaultPaymentService implements PaymentService {\n"
            "  public void retryPayment(String id) {\n    System.out.println(id);\n  }\n}\n",
            encoding="utf-8",
        )
        self.git("init")
        self.git("config", "user.name", "PoC Test")
        self.git("config", "user.email", "poc@example.invalid")
        self.git("add", ".")
        self.git("commit", "-m", "add payment service")
        self.locator = CodeLocator(self.root)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def git(self, *arguments: str) -> None:
        subprocess.run(["git", *arguments], cwd=self.root, capture_output=True, check=True)

    def test_read_search_symbols_and_git(self) -> None:
        read = self.locator.read_file("src/PaymentService.java", 1, 4)
        self.assertIn("PaymentService", read["content"])
        search = self.locator.grep_code("retryPayment", max_results=20, context_lines=1)
        self.assertGreaterEqual(len(search["matches"]), 2)
        implementations = self.locator.find_implementations("PaymentService")
        self.assertEqual(implementations["implementations"][0]["file"], "src/DefaultPaymentService.java")
        log = self.locator.git_log(max_count=1)
        self.assertEqual(log["commits"][0]["subject"], "add payment service")
        blame = self.locator.git_blame("src/PaymentService.java", 2, 2)
        self.assertIn("PoC Test", blame["text"])

    def test_rejects_path_and_revision_injection(self) -> None:
        with self.assertRaisesRegex(ValueError, "escapes the workspace"):
            self.locator.read_file("../outside.txt")
        with self.assertRaisesRegex(ValueError, "unsupported characters"):
            self.locator.git_show("--output=/tmp/pwned")


if __name__ == "__main__":
    unittest.main()

