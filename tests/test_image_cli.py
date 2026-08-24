from __future__ import annotations

import argparse
import subprocess
from unittest.mock import patch

import pytest

from dsh_code_locator import image_cli


def completed(arguments: list[str], stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(arguments, 0, stdout=stdout, stderr="")


def test_build_uses_pin_and_immutable_image_names() -> None:
    calls: list[list[str]] = []

    def fake_run(arguments: object, **_: object) -> subprocess.CompletedProcess[str]:
        argv = list(arguments)  # type: ignore[arg-type]
        calls.append(argv)
        return completed(argv)

    arguments = argparse.Namespace(
        runtime_image="registry/runtime:candidate",
        platform_image="registry/platform:candidate",
        pull=True,
        push=True,
    )
    revision = "b150a551b8d465e31e418e1b2eaf5e79bbb7d28e"
    with (
        patch.object(image_cli, "require_command", return_value="docker"),
        patch.object(image_cli, "require_linux"),
        patch.object(image_cli, "pinned_revision", return_value=revision),
        patch.object(image_cli, "run", side_effect=fake_run),
    ):
        image_cli.build_images(arguments)

    runtime_build = calls[0]
    assert f"DSH_SOURCE_REVISION={revision}" in runtime_build
    assert f"com.company.deepseek-harness.revision={revision}" in runtime_build
    assert ["docker", "push", "registry/runtime:candidate"] in calls
    assert ["docker", "push", "registry/platform:candidate"] in calls


def test_public_launch_parser_rejects_unknown_image_workflow_command() -> None:
    parser = image_cli.parser()
    arguments = parser.parse_args(["build", "--runtime-image", "runtime:test", "--platform-image", "platform:test"])
    assert arguments.runtime_image == "runtime:test"
    assert arguments.platform_image == "platform:test"


def test_image_workflow_rejects_non_linux_hosts() -> None:
    with patch.object(image_cli.sys, "platform", "win32"), pytest.raises(RuntimeError, match="Linux or WSL2"):
        image_cli.require_linux()


def test_harness_update_defaults_to_docker_builder_validation() -> None:
    arguments = image_cli.parser().parse_args(["update-harness", "--ref", "dsh-v1.2.3"])
    assert arguments.source_build is False
