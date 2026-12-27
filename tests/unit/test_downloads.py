# SPDX-FileCopyrightText: 2026 Thomas Vincent <thomasvincent@gmail.com>
# SPDX-License-Identifier: MIT
"""Downloads must survive a brief server error and never install a stale archive."""

from __future__ import annotations

import pathlib

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
REMOTE_PACKAGES = ("https://", "{{ wordpress_remi_repo_url }}")


def _tasks(entries: list[dict]):
    for task in entries or []:
        yield task
        for section in ("block", "rescue", "always"):
            yield from _tasks(task.get(section, []))


def _is_download(task: dict) -> bool:
    if task.get("failed_when") is False:
        return False
    for module in ("get_url", "apt_key", "rpm_key"):
        arguments = task.get(f"ansible.builtin.{module}")
        if arguments:
            return arguments.get("state") != "absent"
    package = task.get("ansible.builtin.dnf", {}).get("name", "")
    return isinstance(package, str) and package.startswith(REMOTE_PACKAGES)


def _downloads():
    for path in sorted((ROOT / "tasks").glob("*.yml")):
        for task in _tasks(yaml.safe_load(path.read_text())):
            if _is_download(task):
                yield pytest.param(task, id=f"{path.name}: {task['name']}")


@pytest.mark.parametrize("task", list(_downloads()))
def test_required_download_is_retried(task: dict) -> None:
    assert task["until"] == f"{task['register']} is succeeded"
    assert task["retries"] >= 3
    assert task["delay"] > 0


@pytest.mark.parametrize("kind", ["plugin", "theme"])
def test_custom_archive_is_installed_from_its_own_directory(kind: str) -> None:
    path = ROOT / "tasks" / f"{kind}s.yml"
    entries = yaml.safe_load(path.read_text())
    tasks = {task["name"]: task for task in _tasks(entries)}
    block = next(task for task in entries if "always" in task)
    download = tasks[f"Download custom {kind} archives"]
    install = tasks[f"Install custom {kind}s via WP-CLI"]
    saved = download["ansible.builtin.get_url"]["dest"]
    directory = tasks[f"Create a download directory for custom {kind}s"]
    cleanup = block["always"][0]["ansible.builtin.file"]

    assert f"{kind} install {saved} " in install["ansible.builtin.command"]["cmd"].replace("\n", " ") + " "
    assert saved.startswith("{{ " + directory["register"] + ".path }}/")
    assert cleanup == {"path": "{{ " + directory["register"] + ".path }}", "state": "absent"}
    assert install["when"] == download["when"]
