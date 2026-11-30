"""An agent without a shell does not get one back through rf-mcp (from a vertical, 2026-11-30).

On 2026-11-27 a planner agent whose definition has no shell ran `git show` through a Python `Evaluate`
in rf-mcp; the server stayed blocked 1800 s, twice. The permission hook now denies, under every policy,
an rf-mcp call that would start a process: a process keyword, the Process library, or process code in
a step. A net of patterns, not a proof: a file rf-mcp imports (resource, variables) is not read.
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
SPEC = importlib.util.spec_from_file_location("permissions_for_processes", SCRIPT)
permissions = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(permissions)

STEP = "mcp__rf-mcp__execute_step"
NO_SECRET = {"PATH": "C:/Windows"}


def output(tool, arguments, **kwargs):
    kwargs.setdefault("environ", NO_SECRET)
    return permissions.decision({"tool_name": tool, "tool_input": arguments}, **kwargs) \
        .get("hookSpecificOutput", {})


LAUNCHES = [
    # The shape measured on 2026-11-27, then its neighbours.
    (STEP, {"keyword": "Evaluate", "arguments": ["__import__('subprocess').run(['git', 'show', 'HEAD:specs/a.md'])"]}),
    (STEP, {"keyword": "Evaluate", "mode": "evaluate", "expression": "subprocess.check_output(['git', 'log'])"}),
    (STEP, {"keyword": "Evaluate", "arguments": ["sp.run('dir')", "modules=subprocess"]}),
    (STEP, {"keyword": "Evaluate", "arguments": ["os.system('git status')"]}),
    (STEP, {"keyword": "Evaluate", "arguments": ["__import__('os').popen('dir').read()"]}),
    (STEP, {"keyword": "Evaluate", "arguments": ["os.startfile('notes.txt')"]}),
    (STEP, {"keyword": "Evaluate", "arguments": ["pty.spawn('sh')"]}),
    (STEP, {"keyword": "Log", "arguments": ["${{ asyncio.create_subprocess_exec('cmd') }}"]}),
    (STEP, {"keyword": "Run Process", "arguments": ["git", "show"]}),
    (STEP, {"keyword": "Process.Start Process", "arguments": ["cmd"]}),
    (STEP, {"keyword": "OperatingSystem.Run", "arguments": ["dir"]}),
    (STEP, {"keyword": "run_and_return_rc", "arguments": ["dir"]}),
    (STEP, {"keyword": "Run Keyword", "arguments": ["run process", "cmd"]}),
    (STEP, {"keyword": "Evaluate", "arguments": ["BuiltIn().run_keyword('Run Process', 'cmd')"]}),
    (STEP, {"keyword": "Log", "arguments": ["git"]}),
    ("mcp__rf-mcp__execute_batch", {"session_id": "s", "steps": [
        {"keyword": "Log", "arguments": ["fine"]}, {"keyword": "Run Process", "arguments": ["cmd"]}]}),
    ("mcp__rf-mcp__execute_flow", {"session_id": "s", "structure": "if", "condition": "True",
                                        "then_steps": [{"keyword": "Evaluate", "arguments": ["os.system('x')"]}]}),
    ("mcp__rf-mcp__execute_flow", {"session_id": "s", "structure": "if",
                                        "condition": "__import__('subprocess').call('x') == 0"}),
    ("mcp__rf-mcp__resume_batch", {"batch_id": "b", "fix_steps": [{"keyword": "Start Process", "arguments": ["x"]}]}),
    ("mcp__rf-mcp__manage_session", {"action": "import_library", "session_id": "s", "library_name": "Process"}),
    ("mcp__rf-mcp__manage_session", {"action": "init", "session_id": "s", "libraries": ["Browser", "Process"]}),
    ("mcp__rf-mcp__manage_session", {"action": "set_suite_setup", "session_id": "s", "keyword": "Run Process"}),
    ("mcp__rf-mcp__manage_session", {"action": "start_test", "session_id": "s", "test_name": "t",
                                          "test_setup": {"keyword": "OperatingSystem.Run", "arguments": ["x"]}}),
    # The three host dialects of the same server.
    ("rf-mcp/execute_step", {"keyword": "Run Process", "arguments": ["git"]}),
    ("mcp_rf-mcp_execute_step", {"keyword": "Run Process", "arguments": ["git"]}),
    ("mcp_robot_framewo_execute_step", {"keyword": "Run Process", "arguments": ["git"]}),
]


@pytest.mark.parametrize("tool, arguments", LAUNCHES)
@pytest.mark.parametrize("policy", ["confirm", "autonomous"])
def test_an_rf_mcp_call_that_starts_a_process_is_denied_under_every_policy(tool, arguments, policy):
    result = output(tool, arguments, policy=policy)
    assert result.get("permissionDecision") == "deny"
    assert "would start a process" in result["permissionDecisionReason"]


@pytest.mark.parametrize("tool, arguments", LAUNCHES[:3])
def test_the_denial_holds_under_read_only_and_names_a_category_never_the_call(tool, arguments):
    result = output(tool, arguments, read_only=True)
    assert result["permissionDecision"] == "deny"
    assert "would start a process" in result["permissionDecisionReason"]
    assert "HEAD:specs" not in result["permissionDecisionReason"]
    assert "check_output" not in result["permissionDecisionReason"]


@pytest.mark.parametrize("tool, arguments", [
    (STEP, {"keyword": "Evaluate", "arguments": ["len('abc') == 3"]}),
    (STEP, {"keyword": "Fill Text", "arguments": [
        "role=textbox[name=/^Description/]",
        "Unable to run process after the OS. System reboot; see the GitHub page, a legit digit"]}),
    (STEP, {"keyword": "Log", "arguments": ["The agent said: unable to run it. Start process later"]}),
    (STEP, {"keyword": "New Page", "arguments": ["%{APP_URL}/now/sow/home"]}),
    (STEP, {"keyword": "Run Keyword And Return Status", "arguments": ["Get Title"]}),
    ("mcp__rf-mcp__manage_session", {"action": "import_library", "session_id": "s", "library_name": "Browser"}),
    ("mcp__rf-mcp__manage_session", {"action": "import_library", "session_id": "s",
                                          "library_name": "OperatingSystem"}),
    ("mcp__rf-mcp__run_test_suite", {"suite_file_path": "tests/robot/cross/a.robot"}),
])
def test_ordinary_rf_mcp_steps_are_left_to_the_policy(tool, arguments):
    assert output(tool, arguments, policy="autonomous").get("permissionDecision") is None


@pytest.mark.parametrize("tool", ["mcp__rf-mcp__find_keywords", "mcp__rf-mcp__get_keyword_info"])
def test_reading_the_documentation_of_a_process_keyword_stays_a_read(tool):
    assert output(tool, {"query": "Run Process", "keyword_name": "Run Process"}, read_only=True) == {}


@pytest.mark.parametrize("tool, arguments", [
    ("Bash", {"command": "git status"}),
    ("Agent", {"description": "plan", "prompt": "Never call subprocess through rf-mcp."}),
    ("mcp__qa-brain__qa_search", {"query": "subprocess os.system Run Process"}),
])
def test_the_guard_reads_only_rf_mcp_calls(tool, arguments):
    assert output(tool, arguments, policy="autonomous").get("permissionDecision") != "deny"


@pytest.mark.parametrize("name, expected", [
    ("Run Process", "runprocess"), ("Process.Run Process", "runprocess"), ("run_and_return_rc", "runandreturnrc"),
    ("OperatingSystem.Run", "run"), ("robot.libraries.Process", "process"),
    ("unable to run it. Start process", "unabletorunit.startprocess"),
])
def test_names_are_normalised_as_robot_framework_resolves_them(name, expected):
    assert permissions._robot_name(name) == expected


def test_the_hook_denies_end_to_end_with_the_reason_on_stderr():
    payload = {"tool_name": STEP, "tool_input": {"keyword": "Evaluate",
                                                 "arguments": ["__import__('subprocess').run(['git', 'show'])"]}}
    environ = {key: value for key, value in os.environ.items() if key != "RF_AGENT_POLICY"}
    environ["RF_AGENT_POLICY"] = "autonomous"
    run = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(payload), text=True,
                         capture_output=True, env=environ, check=False)
    assert run.returncode == 2
    assert "would start a process" in run.stderr
    assert json.loads(run.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
