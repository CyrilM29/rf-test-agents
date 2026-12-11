"""The permission hook refuses to read the variable that holds the workstation's secret values, and to list the environment.

FLIGHT_RECORDER_SECRETS lists the values that the capture masks: an agent that
searched the environment for secret NAMES read it (2026-12-11, in ODOOFX) and
the values reached the transcript. The owner decided the same day that the hook
refuses it, under every policy. Horizon: a shell command or an rf-mcp step that
names the variable or lists the environment in bulk; a program printing its own
environment, or a single other named variable, is not seen (written in the hook).
"""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("permissions_for_environment", ROOT / "scripts" / "hook_agent_permissions.py")
permissions = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(permissions)

RF_MCP = permissions.AUTONOMOUS_MCP_PREFIXES[0] + "execute_step"


def verdict(tool, arguments, **kwargs):
    return permissions.decision({"tool_name": tool, "tool_input": arguments}, environ={}, **kwargs) \
        .get("hookSpecificOutput", {})


@pytest.mark.parametrize("command", [
    "printenv FLIGHT_RECORDER_SECRETS",
    'echo "$flight_recorder_secrets"',
    "powershell -NoProfile -Command \"[Environment]::GetEnvironmentVariable('FLIGHT_RECORDER_SECRETS','User')\"",
    "Get-ChildItem Env:FLIGHT_RECORDER_SECRETS",
    "grep -rn FLIGHT_RECORDER_SECRETS tools/",
])
def test_a_command_naming_the_holder_variable_is_denied(command):
    output = verdict("Bash", {"command": command})
    assert output["permissionDecision"] == "deny"
    assert "FLIGHT_RECORDER_SECRETS" in output["permissionDecisionReason"]


@pytest.mark.parametrize("command", [
    "printenv", "env", "env | sort", "env | grep -i secret", "set", "set | grep SECRET", "export -p", "declare -x",
    "declare -p", "typeset -x", "cd tools && env", "python -V; printenv",
    "Get-ChildItem Env:", "Get-ChildItem Env: | Where-Object Name -match 'KEY'", "gci env:", "dir env:", "ls Env:\\*",
    "Get-ChildItem Env:APP_*", "Get-Item env:*",
    "[Environment]::GetEnvironmentVariables()", "[System.Environment]::GetEnvironmentVariables('User')",
    "Get-ItemProperty HKCU:\\Environment", "reg query HKCU\\Environment", "reg query HKEY_CURRENT_USER\\Environment",
    "(Get-ItemProperty -Path 'HKCU:\\\\Environment')",
])
@pytest.mark.parametrize("tool", ["Bash", "PowerShell"])
def test_a_command_listing_the_whole_environment_is_denied(tool, command):
    output = verdict(tool, {"command": command})
    assert output["permissionDecision"] == "deny"
    assert "whole environment" in output["permissionDecisionReason"]


@pytest.mark.parametrize("command", [
    "env FOO=1 python scripts/check_spec_sync.py",
    "Set-Location tests",
    "set -e",
    "export FOO=bar",
    "printenv HOME",
    "ls $env:TEMP",
    "Get-ChildItem Env:APP_API_KEY",
    "robot -v \"API_KEY: Secret:$APP_API_KEY\" tests/robot/ui/web/login.robot",
    "powershell -NoProfile -Command \"[Environment]::GetEnvironmentVariable('APP_API_KEY','User')\"",
    "git log --oneline -3",
    "Get-ChildItem tests -Recurse",
    "ls environment_notes",
])
def test_ordinary_commands_and_a_single_named_variable_go_through(command):
    assert verdict("Bash", {"command": command}, policy="autonomous").get("permissionDecision") != "deny"


@pytest.mark.parametrize("arguments", [
    {"keyword": "Get Environment Variable", "arguments": ["FLIGHT_RECORDER_SECRETS"]},
    {"keyword": "Log Environment Variables", "arguments": []},
    {"keyword": "Get Environment Variables", "arguments": []},
    {"keyword": "Set Variable", "arguments": ["%{FLIGHT_RECORDER_SECRETS}"]},
])
def test_an_rf_mcp_step_reading_the_holder_or_the_environment_is_denied(arguments):
    assert verdict(RF_MCP, arguments, policy="autonomous")["permissionDecision"] == "deny"


def test_an_rf_mcp_step_reading_a_secret_by_its_name_goes_through():
    arguments = {"keyword": "Log In", "arguments": ["http://127.0.0.1:8000", "admin", "%{APP_API_KEY}"]}
    assert verdict(RF_MCP, arguments, policy="autonomous").get("permissionDecision") != "deny"


@pytest.mark.parametrize("tool, arguments", [
    ("Grep", {"pattern": "FLIGHT_RECORDER_SECRETS", "path": "tools"}),
    ("Read", {"file_path": "tools/capture/scrubbing.py"}),
    ("Write", {"file_path": "memory/note.md", "content": "FLIGHT_RECORDER_SECRETS holds values, never read it."}),
    ("Agent", {"description": "brief", "prompt": "Never read FLIGHT_RECORDER_SECRETS."}),
])
def test_naming_the_variable_outside_a_shell_or_rf_mcp_is_not_a_read(tool, arguments):
    assert verdict(tool, arguments, policy="autonomous").get("permissionDecision") != "deny"


@pytest.mark.parametrize("policy", ["confirm", "autonomous"])
def test_the_refusal_holds_under_every_policy_and_read_only(policy):
    assert verdict("Bash", {"command": "printenv"}, policy=policy)["permissionDecision"] == "deny"
    assert verdict("Bash", {"command": "printenv"}, read_only=True)["permissionDecision"] == "deny"


def test_the_refusal_never_carries_the_command_or_a_value():
    reason = verdict("Bash", {"command": "echo $FLIGHT_RECORDER_SECRETS=abcdef0123456789"})["permissionDecisionReason"]
    assert "abcdef0123456789" not in reason


@pytest.mark.parametrize("name", ["APP_SECRETS", "APP_TOKENS", "FLIGHT_RECORDER_SECRETS", "APP_API_KEY", "APP_PASSWORD"])
def test_a_plural_secret_name_is_a_secret_name_too(name):
    assert permissions.SECRET_NAME.search(name)


@pytest.mark.parametrize("name", ["APP_SECRETARY", "APP_TOKENIZER", "PATH"])
def test_an_ordinary_name_is_not(name):
    assert not permissions.SECRET_NAME.search(name)
