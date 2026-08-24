from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from dsh_code_locator.platform_config import CatalogError, load_catalog
from dsh_code_locator.platform_orchestrator import LaunchRequest, PlatformOrchestrator
from dsh_code_locator.portal import create_app
from dsh_code_locator.runtime_patch import render_runtime_patch
from dsh_code_locator.session_store import SessionRecord, SessionStore


def catalog_document(root: Path) -> dict[str, object]:
    return {
        "repositories": [
            {
                "id": "payment",
                "display_name": "Payment",
                "mirror_path": str(root / "mirrors" / "payment.git"),
                "default_revision": "main",
            }
        ],
        "modes": [
            {
                "id": "view",
                "display_name": "View",
                "agent_preset": "code-locator",
                "read_only": True,
                "repository": "payment",
                "revision": "main",
                "environment": "integration",
                "mcp_servers": ["database"],
                "skills": ["architecture"],
            }
        ],
        "environments": [
            {
                "id": "integration",
                "display_name": "Integration",
                "env_file": str(root / "environments" / "integration.env"),
                "docker_networks": ["integration-network"],
                "mcp_servers": ["database"],
                "skills": ["architecture"],
            }
        ],
        "mcp_servers": [
            {
                "id": "database",
                "display_name": "Database",
                "server_name": "database",
                "url_env": "DATABASE_MCP_URL",
                "header_env": {"Authorization": "DATABASE_MCP_AUTHORIZATION"},
            }
        ],
        "skills": [
            {
                "id": "architecture",
                "display_name": "Architecture",
                "bundled": True,
            }
        ],
        "runtime": {
            "image": "company/runtime:test",
            "workspace_root": str(root / "workspaces"),
            "session_state_root": str(root / "sessions"),
            "host_bind": "127.0.0.1",
            "public_host": "localhost",
            "container_port": 3080,
        },
    }


def write_catalog(root: Path, document: dict[str, object] | None = None) -> Path:
    path = root / "platform.json"
    path.write_text(json.dumps(document or catalog_document(root)), encoding="utf-8")
    return path


def completed(arguments: list[str], stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(arguments, 0, stdout=stdout, stderr="")


class PlatformTests(unittest.TestCase):
    def test_catalog_accepts_linux_deployment_paths(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            document = catalog_document(root)
            repositories = document["repositories"]
            environments = document["environments"]
            runtime = document["runtime"]
            assert isinstance(repositories, list)
            assert isinstance(environments, list)
            assert isinstance(runtime, dict)
            repositories[0]["mirror_path"] = "/data/git-mirrors/service.git"
            environments[0]["env_file"] = "/data/environments/view.env"
            runtime["workspace_root"] = "/data/workspaces"
            runtime["session_state_root"] = "/data/sessions"

            catalog = load_catalog(write_catalog(root, document))

            self.assertEqual("/data/workspaces", str(catalog.runtime.workspace_root).replace("\\", "/"))

    def test_catalog_allowlists_and_secret_free_patch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = load_catalog(write_catalog(root))
            mode, repository, environment, servers, skills = catalog.resolve_mode_bundle("view")
            self.assertEqual("payment", repository.id)
            self.assertEqual("main", mode.revision)
            self.assertEqual("integration", environment.id)
            self.assertEqual(["database"], [item.id for item in servers])
            self.assertEqual(["architecture"], [item.id for item in skills])
            self.assertTrue(skills[0].bundled)
            patch_text = render_runtime_patch(servers)
            self.assertIn("process.env.DATABASE_MCP_URL", patch_text)
            self.assertIn("process.env.DATABASE_MCP_AUTHORIZATION", patch_text)
            self.assertNotIn("Bearer secret", patch_text)
            with self.assertRaises(CatalogError):
                catalog.resolve_mode_bundle("unapproved")

    def test_orchestrator_uses_admin_environment_and_network(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.mkdir()
            subprocess.run(["git", "init", "-q", "-b", "main", str(source)], check=True)
            subprocess.run(["git", "-C", str(source), "config", "user.email", "test@example.com"], check=True)
            subprocess.run(["git", "-C", str(source), "config", "user.name", "Test"], check=True)
            (source / "app.py").write_text("print('ok')\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(source), "add", "app.py"], check=True)
            subprocess.run(["git", "-C", str(source), "commit", "-q", "-m", "initial"], check=True)
            mirror = root / "mirrors" / "payment.git"
            mirror.parent.mkdir()
            subprocess.run(["git", "clone", "-q", "--mirror", str(source), str(mirror)], check=True)
            environment_file = root / "environments" / "integration.env"
            environment_file.parent.mkdir()
            environment_file.write_text(
                "MODEL_API_KEY=secret-model-key\nDATABASE_MCP_AUTHORIZATION=Bearer secret\n",
                encoding="utf-8",
            )
            catalog = load_catalog(write_catalog(root))
            store = SessionStore(root / "platform.sqlite3")
            calls: list[list[str]] = []
            inspect_count = 0

            def runner(arguments: object, capture: bool = False) -> subprocess.CompletedProcess[str]:
                nonlocal inspect_count
                argv = list(arguments)  # type: ignore[arg-type]
                calls.append(argv)
                if argv[:3] == ["docker", "container", "inspect"]:
                    raise subprocess.CalledProcessError(1, argv)
                if argv[:3] == ["docker", "inspect", "--format"]:
                    inspect_count += 1
                    return completed(argv, "running healthy\n")
                if argv[:2] == ["docker", "port"]:
                    return completed(argv, "127.0.0.1:40123\n")
                return completed(argv)

            orchestrator = PlatformOrchestrator(catalog, store, runner=runner, sleeper=lambda _: None)
            with patch("dsh_code_locator.platform_orchestrator.shutil.which", return_value="docker"):
                record = orchestrator.launch(
                    LaunchRequest(
                        mode="view",
                        session_id="session-test",
                    )
                )
            self.assertEqual("running", record.status)
            self.assertEqual("http://localhost:40123", record.url)
            create_call = next(call for call in calls if call[:2] == ["docker", "create"])
            self.assertIn(str(environment_file), create_call)
            self.assertIn("integration-network", create_call)
            self.assertNotIn("/opt/session-skills/architecture", " ".join(create_call))
            self.assertNotIn("secret-model-key", " ".join(create_call))
            generated_patch = root / "sessions" / "session-test" / "cordis.generated.patch.yml"
            self.assertIn("process.env.DATABASE_MCP_URL", generated_patch.read_text(encoding="utf-8"))
            self.assertEqual(1, inspect_count)
            store.close()

    def test_portal_renders_catalog_and_session_api(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = load_catalog(write_catalog(root))
            store = SessionStore(root / "platform.sqlite3")

            class FakeOrchestrator:
                def __init__(self) -> None:
                    self.catalog = catalog
                    self.store = store

                def launch(self, request: LaunchRequest) -> SessionRecord:
                    mode, repository, environment, servers, skills = catalog.resolve_mode_bundle(request.mode)
                    record = SessionRecord(
                        id="view-test",
                        repository=repository.id,
                        revision=mode.revision,
                        resolved_commit="abc123",
                        mode=request.mode,
                        environment=environment.id,
                        status="running",
                        container="dsh-view-test",
                        url="http://localhost:40001",
                        workspace="/data/workspaces/view-test",
                        mcp_servers=tuple(item.id for item in servers),
                        skills=tuple(item.id for item in skills),
                        created_at="2026-08-23T00:00:00+00:00",
                        error="",
                    )
                    store.insert(record)
                    return record

                def stop(self, session_id: str, *, remove_workspace: bool = False) -> SessionRecord:
                    store.update(session_id, status="stopped", url="")
                    return store.get(session_id)  # type: ignore[return-value]

            client = TestClient(create_app(orchestrator=FakeOrchestrator()))  # type: ignore[arg-type]
            response = client.get("/")
            self.assertEqual(200, response.status_code)
            self.assertIn("Harness Launchpad", response.text)
            self.assertIn('name="mode"', response.text)
            for forbidden_field in ('name="repository"', 'name="revision"', 'name="environment"', 'name="mcp_servers"', 'name="skills"'):
                self.assertNotIn(forbidden_field, response.text)
            self.assertIn("/static/portal.js", response.text)
            script = client.get("/static/portal.js")
            self.assertEqual(200, script.status_code)
            self.assertIn("updateModeSummary", script.text)
            launched = client.post(
                "/api/sessions",
                json={
                    "mode": "view",
                },
            )
            self.assertEqual(201, launched.status_code)
            self.assertEqual("http://localhost:40001", launched.json()["url"])
            self.assertEqual(["modes"], sorted(client.get("/api/catalog").json()))
            rejected_override = client.post("/api/sessions", json={"mode": "view", "repository": "other"})
            self.assertEqual(422, rejected_override.status_code)
            self.assertEqual(1, len(client.get("/api/sessions").json()))
            store.close()


if __name__ == "__main__":
    unittest.main()
