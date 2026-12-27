# SPDX-FileCopyrightText: 2026 Thomas Vincent <thomasvincent@gmail.com>
# SPDX-License-Identifier: MIT
"""Downloads must survive a brief server error and be installed from where they were saved."""

from __future__ import annotations

import pathlib

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULES = ("get_url", "apt_key", "rpm_key")
SALTS = "Generate WordPress salts if not defined"


def _tasks(entries: list[dict]):
    for task in entries or []:
        yield task
        for section in ("block", "rescue", "always"):
            yield from _tasks(task.get(section, []))


def _all_tasks():
    for path in sorted((ROOT / "tasks").glob("*.yml")):
        for task in _tasks(yaml.safe_load(path.read_text())):
            yield path.name, task


def _downloads():
    for name, task in _all_tasks():
        for module in MODULES:
            arguments = task.get(f"ansible.builtin.{module}")
            if (
                arguments
                and arguments.get("state") != "absent"
                and task.get("failed_when") is not False
            ):
                yield pytest.param(task, id=f"{name}: {task['name']}")
        if task.get("name") == SALTS:
            yield pytest.param(task, id=f"{name}: {SALTS}")


@pytest.mark.parametrize("task", _downloads())
def test_required_download_is_retried(task: dict) -> None:
    assert task["until"] == f"{task['register']} is succeeded"
    assert task["retries"] >= 3
    assert task["delay"] > 0


@pytest.mark.parametrize("kind", ["plugin", "theme"])
def test_custom_archive_is_installed_from_its_download_path(kind: str) -> None:
    path = ROOT / "tasks" / f"{kind}s.yml"
    tasks = {task["name"]: task for task in _tasks(yaml.safe_load(path.read_text()))}
    saved = tasks[f"Download custom {kind} archives"]["ansible.builtin.get_url"]["dest"]
    command = tasks[f"Install custom {kind}s via WP-CLI"]["ansible.builtin.command"]["cmd"]
    removed = tasks[f"Clean up downloaded {kind} archives"]["ansible.builtin.file"]["path"]

    assert f"{kind} install {saved} " in " ".join(command.split()) + " "
    assert removed == saved
