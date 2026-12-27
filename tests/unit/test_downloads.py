# SPDX-FileCopyrightText: 2026 Thomas Vincent <thomasvincent@gmail.com>
# SPDX-License-Identifier: MIT
"""Downloads must survive a brief server error and never install a stale archive."""

from __future__ import annotations

import http.server
import os
import pathlib
import re
import subprocess
import sys
import threading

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


@pytest.mark.parametrize(
    ("failures", "options", "requests", "installed"),
    [(2, [], 3, True), (99, [], 6, False), (0, ["--check"], 1, False)],
)
def test_optional_completion_is_retried_but_never_stops_a_run(
    tmp_path: pathlib.Path, failures: int, options: list[str], requests: int, installed: bool
) -> None:
    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            seen.append(self.path)
            self.send_response(503 if len(seen) <= failures else 200)
            self.end_headers()
            self.wfile.write(b"completion")

        do_HEAD = do_GET

        def log_message(self, *args: object) -> None:
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    target = tmp_path / "wp-cli"
    entries = yaml.safe_load((ROOT / "tasks" / "wpcli.yml").read_text())
    tasks = [task for task in entries if "WP-CLI bash completion" in task["name"]]
    download = tasks[0]
    del download["become"]
    download["delay"] = 0
    download["ansible.builtin.get_url"] |= {"url": f"http://127.0.0.1:{server.server_port}/", "dest": str(target)}
    playbook = tmp_path / "playbook.yml"
    variables = {"ansible_python_interpreter": sys.executable}
    playbook.write_text(
        yaml.safe_dump([{"hosts": "localhost", "gather_facts": False, "vars": variables, "tasks": tasks}])
    )
    environment = {key: value for key, value in os.environ.items() if not key.startswith("ANSIBLE_")}
    environment |= {
        "ANSIBLE_CONFIG": str(ROOT / "tests/fixtures/ansible.cfg"),
        "ANSIBLE_LOCAL_TEMP": str(tmp_path / "ansible-tmp"),
        "no_proxy": "127.0.0.1",
    }
    try:
        result = subprocess.run(
            [sys.executable, "-m", "ansible.cli.playbook", "-i", "localhost,", "-c", "local", *options, str(playbook)],
            capture_output=True,
            text=True,
            timeout=90,
            env=environment,
        )
    finally:
        server.shutdown()
        server.server_close()

    assert result.returncode == 0, result.stdout + result.stderr
    assert len(seen) == requests
    assert target.exists() is installed
    assert ("could not be downloaded" in result.stdout) is (failures > 5)
