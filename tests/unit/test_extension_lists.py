# SPDX-FileCopyrightText: 2026 Thomas Vincent <thomasvincent@gmail.com>
# SPDX-License-Identifier: MIT
"""Plugin and theme lists run through the role's own validation and install tasks."""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
VALIDATION = {
    "Validate plugins configuration",
    "Validate themes configuration",
    "Validate custom plugins configuration",
    "Validate custom themes configuration",
    "Validate that at most one custom theme is active",
}
INSTALLATION = {"Install and activate essential plugins", "Install and activate themes"}
CUSTOM = {"name": "demo", "source": "https://example.com/demo.zip", "activate": True}


def role_tasks(file: str, names: set[str]) -> list[dict]:
    entries = yaml.safe_load((ROOT / "tasks" / file).read_text())
    tasks = [task for task in entries if task["name"] in names]
    assert {task["name"] for task in tasks} == names
    for task in tasks:
        task.pop("become", None)
        task.pop("become_user", None)
    return tasks


def run_role(tmp_path: pathlib.Path, **lists: list[dict]) -> tuple[subprocess.CompletedProcess, list[str]]:
    """Run the tasks and return the result with the WP-CLI commands they issued."""
    log = tmp_path / "wp.log"
    log.touch()
    wp = tmp_path / "wp"
    wp.write_text(f'#!/bin/sh\necho "$*" >> "{log}"\n')
    wp.chmod(0o755)
    playbook = tmp_path / "playbook.yml"
    variables = {
        "ansible_python_interpreter": sys.executable,
        "wordpress_wpcli_bin": str(wp),
        "wordpress_install_dir": "/site",
        "wordpress_install_wpcli": True,
        "wordpress_system_user": "unused",
        "wordpress_plugins": [],
        "wordpress_themes": [],
        **lists,
    }
    tasks = role_tasks("validate.yml", VALIDATION) + role_tasks("wordpress_configure.yml", INSTALLATION)
    playbook.write_text(
        yaml.safe_dump([{"hosts": "localhost", "gather_facts": False, "vars": variables, "tasks": tasks}])
    )
    environment = {key: value for key, value in os.environ.items() if not key.startswith("ANSIBLE_")}
    environment.update(
        ANSIBLE_CONFIG=str(ROOT / "tests/fixtures/ansible.cfg"),
        ANSIBLE_LOCAL_TEMP=str(tmp_path / "ansible-tmp"),
        ANSIBLE_NOCOLOR="1",
    )
    result = subprocess.run(
        [sys.executable, "-m", "ansible.cli.playbook", "-i", "localhost,", "-c", "local", str(playbook)],
        capture_output=True,
        text=True,
        timeout=90,
        env=environment,
    )
    return result, log.read_text().splitlines()


@pytest.mark.parametrize("kind", ["plugin", "theme"])
def test_standard_entry_without_state_is_installed(tmp_path: pathlib.Path, kind: str) -> None:
    result, commands = run_role(tmp_path, **{f"wordpress_{kind}s": [{"name": "demo"}]})

    assert result.returncode == 0, result.stdout + result.stderr
    assert len(commands) == 1
    assert commands[0].startswith(f"{kind} install demo ")


@pytest.mark.parametrize("kind", ["plugin", "theme"])
def test_absent_standard_entry_is_not_installed(tmp_path: pathlib.Path, kind: str) -> None:
    result, commands = run_role(tmp_path, **{f"wordpress_{kind}s": [{"name": "demo", "state": "absent"}]})

    assert result.returncode == 0, result.stdout + result.stderr
    assert commands == []


@pytest.mark.parametrize("kind", ["plugin", "theme"])
@pytest.mark.parametrize(
    ("standard", "accepted"),
    [({}, False), ({"state": "present"}, False), ({"state": "absent"}, True)],
    ids=["no-state", "present", "absent"],
)
def test_custom_name_conflicts_with_an_installed_standard_entry(
    tmp_path: pathlib.Path, kind: str, standard: dict, accepted: bool
) -> None:
    lists = {f"wordpress_{kind}s": [{"name": "demo", **standard}], f"wordpress_custom_{kind}s": [CUSTOM]}
    result, commands = run_role(tmp_path, **lists)

    assert (result.returncode == 0) is accepted, result.stdout + result.stderr
    assert (f"Invalid custom {kind} demo" in result.stdout) is not accepted
    assert commands == []


@pytest.mark.parametrize(
    ("other", "accepted"),
    [
        ({"activate": True}, False),
        ({"activate": True, "state": "present"}, False),
        ({"activate": True, "state": "absent"}, True),
        ({"activate": False}, True),
        ({}, True),
    ],
)
def test_only_one_custom_theme_can_be_active(tmp_path: pathlib.Path, other: dict, accepted: bool) -> None:
    second = {"name": "other", "source": "https://example.com/other.zip", **other}
    result, _ = run_role(tmp_path, wordpress_custom_themes=[CUSTOM, second])

    assert (result.returncode == 0) is accepted, result.stdout + result.stderr
    assert ("only one present item" in result.stdout) is not accepted


@pytest.mark.parametrize(
    ("custom", "standard_is_activated"),
    [
        ([], True),
        ([CUSTOM], False),
        ([{**CUSTOM, "state": "absent"}], True),
        ([CUSTOM, {"name": "demo", "state": "absent"}], False),
        ([{**CUSTOM, "activate": False}], True),
    ],
    ids=["none", "active", "absent", "active-and-absent-same-name", "inactive"],
)
def test_active_custom_theme_replaces_the_standard_one(
    tmp_path: pathlib.Path, custom: list[dict], standard_is_activated: bool
) -> None:
    standard = [{"name": "standard", "state": "present", "activate": True}]
    result, commands = run_role(tmp_path, wordpress_themes=standard, wordpress_custom_themes=custom)

    assert result.returncode == 0, result.stdout + result.stderr
    assert len(commands) == 1
    assert ("--activate" in commands[0]) is standard_is_activated
