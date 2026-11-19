"""Two facts of rf-mcp the agent method relies on (measured on rf-mcp 0.36, 2026-11-19, in ODOOFX).

1. ``%{NAME}`` written as is in a step argument is resolved by Robot Framework
   and never echoed in rf-mcp's answer: a secret travels by name.
2. One rf-mcp server process runs every session in ONE Robot Framework
   context: the test and global variables a session leaves are still there
   for the next one, and no ``manage_session`` action removes them, so a
   mission starts on a freshly started server.

The real rf-mcp runs in a separate process (its Robot Framework context is
global to the process and must not leak into the other tests), and writes its
answer to a file, since rf-mcp keeps stdout for the MCP protocol. No browser,
no application. The value is made up.
"""
import json
import os
import subprocess
import sys

import pytest

pytest.importorskip("robotmcp", reason="rf-mcp is not installed")

VALUE = "made-up-secret-value-0123456789"

PROBE = r'''
import asyncio, json, os, sys
import robotmcp.server as srv
from robot.running.context import EXECUTION_CONTEXTS

def names():
    return sorted(EXECUTION_CONTEXTS.current.variables.as_dict())

async def step(sid, keyword, *args):
    return await srv.execute_step(keyword=keyword, arguments=list(args), session_id=sid, use_context=True,
                                  raise_on_failure=False)

async def main():
    out = {}
    await srv.manage_session(action="init", session_id="first", libraries=["BuiltIn"])
    await step("first", "Log", "first step")
    fresh = names()
    resolved = await step("first", "Get Length", "%{RF_PROBE_SECRET}")
    out["resolved"] = str(resolved.get("output"))
    out["echoed"] = os.environ["RF_PROBE_SECRET"] in json.dumps(resolved, default=str)
    await step("first", "Set Test Variable", "${PROBE_TEST_LEFT}", "x")
    await step("first", "Set Global Variable", "${PROBE_GLOBAL_LEFT}", "x")
    await srv.manage_session(action="init", session_id="second", libraries=["BuiltIn"])
    await step("second", "Log", "first step of the next mission")
    out["inherited"] = sorted(set(names()) - set(fresh))
    with open(sys.argv[1], "w", encoding="utf-8") as handle:
        json.dump(out, handle)

asyncio.run(main())
'''


def test_a_secret_by_name_is_not_echoed_and_variables_outlive_their_session(tmp_path):
    answer = tmp_path / "probe.json"
    environ = dict(os.environ)
    # The workstation's rf-mcp capture records every tool call: keep the probe's in the test's folder.
    environ.update({"RF_PROBE_SECRET": VALUE, "PYTHONIOENCODING": "utf-8",
                    "FLIGHT_RECORDER_DIR": str(tmp_path / "capture")})
    run = subprocess.run([sys.executable, "-c", PROBE, str(answer)], capture_output=True, text=True,
                         env=environ, timeout=300, check=False)
    assert answer.exists(), run.stderr[-2000:]
    probe = json.loads(answer.read_text(encoding="utf-8"))
    assert probe["resolved"] == str(len(VALUE)) and probe["echoed"] is False
    assert probe["inherited"] == ["${PROBE_GLOBAL_LEFT}", "${PROBE_TEST_LEFT}"]
