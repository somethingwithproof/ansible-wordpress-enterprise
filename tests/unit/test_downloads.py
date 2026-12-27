# SPDX-FileCopyrightText: 2026 Thomas Vincent <thomasvincent@gmail.com>
# SPDX-License-Identifier: MIT
"""Downloads must survive a brief server error and never install a stale archive."""

from __future__ import annotations

import pathlib
import re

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


def test_custom_archive_is_installed_from_its_own_directory() -> None:
    entries = yaml.safe_load((ROOT / "tasks" / "custom_extensions.yml").read_text())
    tasks = {task["name"]: task for task in _tasks(entries)}
    download = tasks["Download custom archives"]
    install = tasks["Install custom archives via WP-CLI"]
    saved = download["ansible.builtin.get_url"]["dest"]
    directory = tasks["Create a download directory for custom items"]["register"]
    cleanup = entries[0]["always"][0]["ansible.builtin.file"]

    assert f" install {saved} " in install["ansible.builtin.command"]["cmd"].replace("\n", " ") + " "
    assert saved.startswith("{{ " + directory + ".path }}/")
    assert cleanup == {"path": "{{ " + directory + ".path }}", "state": "absent"}
    assert install["when"] == download["when"]


@pytest.mark.parametrize("kind", ["plugin", "theme"])
def test_normal_run_installs_custom_lists(kind: str) -> None:
    entries = yaml.safe_load((ROOT / "tasks" / "main.yml").read_text())
    task = next(t for t in entries if t["name"] == f"Phase 6 | Install custom {kind}s")

    assert task["ansible.builtin.include_tasks"]["file"] == "custom_extensions.yml"
    assert task["vars"]["wordpress_extension_kind"] == kind
    assert task["vars"]["wordpress_extensions"] == "{{ wordpress_custom_" + kind + "s }}"


@pytest.mark.parametrize("kind", ["plugin", "theme"])
def test_tagged_runs_validate_custom_lists(kind: str) -> None:
    entries = yaml.safe_load((ROOT / "tasks" / "validate.yml").read_text())
    task = next(t for t in entries if t["name"] == f"Validate custom {kind}s configuration")

    assert task["tags"] == ["always"]


@pytest.mark.parametrize("kind", ["plugin", "theme"])
def test_custom_sources_must_use_https(kind: str) -> None:
    entries = yaml.safe_load((ROOT / "tasks" / "validate.yml").read_text())
    task = next(t for t in entries if t["name"] == f"Validate custom {kind}s configuration")
    rule = next(r for r in task["ansible.builtin.assert"]["that"] if "item.source" in r)
    pattern = re.search(r"match\('(.+)'\)", rule)[1]

    assert re.match(pattern, "https://example.com/demo.zip")
    assert not re.match(pattern, "http://example.com/demo.zip")


def test_tagged_runs_reject_two_active_custom_themes() -> None:
    entries = yaml.safe_load((ROOT / "tasks" / "validate.yml").read_text())
    task = next(t for t in entries if t["name"] == "Validate that at most one custom theme is active")

    assert task["tags"] == ["always"]
