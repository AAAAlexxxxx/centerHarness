from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DOCUMENTED_DIRECTORIES = (
    ".",
    "config",
    "config/environments",
    "data",
    "docs",
    "harness",
    "harness/agent-presets",
    "harness/agent-presets/code-locator",
    "harness/profile",
    "scripts",
    "skills",
    "skills/service-architecture",
    "src",
    "src/dsh_code_locator",
    "src/dsh_code_locator/static",
    "src/dsh_code_locator/templates",
    "tests",
    "vendor",
    "vendor/deepseek-harness",
)


def test_every_owned_source_directory_has_agent_instructions() -> None:
    missing = [relative for relative in DOCUMENTED_DIRECTORIES if not (PROJECT_ROOT / relative / "AGENTS.md").is_file()]
    assert not missing, f"missing AGENTS.md: {missing}"


def test_frontend_development_documentation_names_all_layers() -> None:
    text = (PROJECT_ROOT / "docs" / "frontend.md").read_text(encoding="utf-8")
    for expected in ("index.html", "portal.css", "portal.js", "portal.py", "platform_config.py"):
        assert expected in text


def test_image_lifecycle_documents_build_upgrade_and_rollback() -> None:
    text = (PROJECT_ROOT / "docs" / "image-lifecycle.md").read_text(encoding="utf-8")
    for expected in ("scripts/linux-build-images.sh", "update-harness", "docker pull", "回滚"):
        assert expected in text


def test_linux_operator_scripts_are_documented_and_fail_fast() -> None:
    scripts = (
        "linux-bootstrap.sh",
        "linux-build-images.sh",
        "linux-deploy.sh",
        "linux-doctor.sh",
        "linux-upgrade-harness.sh",
        "linux-validate.sh",
    )
    for name in scripts:
        text = (PROJECT_ROOT / "scripts" / name).read_text(encoding="utf-8")
        assert text.startswith("#!/usr/bin/env bash\n")
        assert "set -Eeuo pipefail" in text
        assert "\r" not in text

    guide = (PROJECT_ROOT / "docs" / "linux-deployment.md").read_text(encoding="utf-8")
    for name in scripts:
        assert name in guide
