"""A secret travels by name, never by value (practice from ODOOFX-238, 2026-11-19).

The permission hook refuses a tool call that carries the value of a secret of
the environment, under every policy: a name a vertical declares, or any
variable whose name says a secret. The values below are made up for the test.
"""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "hook_agent_permissions.py"
SPEC = importlib.util.spec_from_file_location("permissions_for_secrets", SCRIPT)
permissions = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(permissions)

KEY = "0f1e2d3c4b5a69788796a5b4c3d2e1f00f1e2d3c"
ENVIRON = {"APP_API_KEY": KEY, "APP_PASSWORD": "admin", "PATH": "C:/Program Files/Something/With/A/Long/Path"}


def verdict(tool, arguments, environ=ENVIRON, **kwargs):
    return permissions.decision({"tool_name": tool, "tool_input": arguments}, environ=environ, **kwargs) \
        .get("hookSpecificOutput", {})


@pytest.mark.parametrize("tool, arguments", [
    ("Agent", {"description": "generate", "prompt": f"Log in with {KEY}"}),
    ("mcp__rf-mcp__execute_step", {"keyword": "Fill Secret", "arguments": ["id=password", KEY]}),
    ("mcp__rf-mcp__manage_session", {"action": "set_variables", "variables": {"PASSWORD": KEY}}),
    ("Bash", {"command": f'robot -v "APP_PASSWORD: Secret:{KEY}" tests/robot'}),
    ("Write", {"file_path": "specs/plan.md", "content": f"key: {KEY}"}),
    ("Grep", {"pattern": KEY, "path": "results"}),
    ("apply_patch", f"*** Begin Patch\n*** Add File: notes.md\n+{KEY}\n*** End Patch"),
])
@pytest.mark.parametrize("policy", ["confirm", "autonomous"])
def test_a_call_carrying_a_secret_value_is_denied_under_every_policy(tool, arguments, policy):
    output = verdict(tool, arguments, policy=policy)
    assert output.get("permissionDecision") == "deny"
    assert "%{APP_API_KEY}" in output["permissionDecisionReason"]
    assert KEY not in output["permissionDecisionReason"]


def test_a_read_carrying_a_secret_is_denied_even_under_read_only():
    assert verdict("Read", {"file_path": f"results/{KEY}.json"}, read_only=True)["permissionDecision"] == "deny"


@pytest.mark.parametrize("tool, arguments", [
    ("mcp__rf-mcp__execute_step", {"keyword": "Fill Secret", "arguments": ["id=password", "%APP_API_KEY"]}),
    ("mcp__rf-mcp__execute_step", {"keyword": "Log In", "arguments": ["%{APP_API_KEY}"]}),
    ("Agent", {"description": "generate", "prompt": "The key is in %{APP_API_KEY}, never ask for it."}),
    ("Bash", {"command": "dir C:/Program Files/Something/With/A/Long/Path"}),
])
def test_a_secret_passed_by_name_goes_through(tool, arguments):
    assert verdict(tool, arguments, policy="autonomous").get("permissionDecision") != "deny"


def test_a_short_secret_is_not_guarded_since_it_matches_ordinary_values():
    """A lab password equal to its login would refuse every login."""
    assert permissions.carried_secret({"login": "admin"}, ENVIRON) is None


def test_a_declared_name_is_guarded_whatever_its_name():
    original = permissions.SECRET_ENVIRONMENT_VARIABLES
    permissions.SECRET_ENVIRONMENT_VARIABLES = ("LAB_KEY_VALUE",)
    try:
        assert permissions.carried_secret({"prompt": KEY}, {"LAB_KEY_VALUE": KEY}) == "LAB_KEY_VALUE"
    finally:
        permissions.SECRET_ENVIRONMENT_VARIABLES = original


def test_the_hook_denies_end_to_end_with_the_reason_on_stderr():
    payload = {"tool_name": "Agent", "tool_input": {"prompt": f"use {KEY}"}}
    environ = {key: value for key, value in os.environ.items() if not permissions.SECRET_NAME.search(key)}
    environ.update(ENVIRON)
    run = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(payload), text=True,
                         capture_output=True, env=environ, check=False)
    assert run.returncode == 2
    assert "APP_API_KEY" in run.stderr and KEY not in run.stderr + run.stdout


def test_the_guard_reads_a_user_level_secret_the_host_does_not_carry(monkeypatch):
    """Windows gives a new user variable only to the processes started after it: a host started before the
    owner set it hands an environment without it, and the guard would be inert."""
    monkeypatch.setattr(permissions, "user_secret_variables", lambda: {"LAB_API_KEY": KEY})
    assert permissions.host_environment({"PATH": "x"})["LAB_API_KEY"] == KEY
    assert permissions.host_environment({"LAB_API_KEY": "the host's own value"})["LAB_API_KEY"] == \
        "the host's own value"
    assert permissions.host_environment({"LAB_API_KEY": ""})["LAB_API_KEY"] == KEY


def test_the_user_level_reading_keeps_only_secret_names(monkeypatch):
    if permissions.sys.platform != "win32":
        assert permissions.user_secret_variables() == {}
        return
    names = set(permissions.user_secret_variables())
    assert all(name in permissions.SECRET_ENVIRONMENT_VARIABLES or permissions.SECRET_NAME.search(name)
               for name in names)
    monkeypatch.setattr(permissions.sys, "platform", "linux")
    assert permissions.user_secret_variables() == {}
