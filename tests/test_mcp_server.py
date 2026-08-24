from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from mcp import Client

from dsh_code_locator.mcp_server import get_locator, mcp


@unittest.skipUnless(shutil.which("git") and shutil.which("rg"), "git and rg are required")
class McpServerTests(unittest.IsolatedAsyncioTestCase):
    async def test_list_and_call_tools_through_mcp_protocol(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Example.java").write_text(
                "class Example {\n    void locateTarget() {}\n}\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "init", "-q", str(root)], check=True)

            previous_workspace = os.environ.get("WORKSPACE")
            os.environ["WORKSPACE"] = str(root)
            get_locator.cache_clear()
            try:
                async with Client(mcp) as client:
                    listed = await client.list_tools()
                    tool_names = {tool.name for tool in listed.tools}
                    self.assertIn("read_file", tool_names)
                    self.assertIn("find_method", tool_names)

                    result = await client.call_tool(
                        "read_file",
                        {"path": "Example.java", "start_line": 1, "end_line": 2},
                    )
                    self.assertFalse(result.is_error)
                    self.assertIsNotNone(result.structured_content, repr(result))
                    payload = result.structured_content.get("result", result.structured_content)
                    self.assertEqual("Example.java", payload["file"])
                    self.assertIn("2:     void locateTarget()", payload["content"])
            finally:
                get_locator.cache_clear()
                if previous_workspace is None:
                    os.environ.pop("WORKSPACE", None)
                else:
                    os.environ["WORKSPACE"] = previous_workspace


if __name__ == "__main__":
    unittest.main()
