> 🇫🇷 Version française : [README.fr.md](README.fr.md)

# rf-test-agents

**Universal test agents for Robot Framework (plan → generate → heal) driven
by a live application through the [rf-mcp](https://github.com/manykarim/rf-mcp)
(RobotMCP) server.**

Technology-agnostic: the agents work with whatever Robot Framework library
rf-mcp can load: web (Browser/Playwright, SeleniumLibrary), HTTP APIs
(RequestsLibrary), mobile (AppiumLibrary), databases… They transpose the
Playwright Test Agents idea (planner / generator / healer) to the Robot
Framework ecosystem, generalized from the SAP-specific agents of the SAPFX
project (same author). License: Apache-2.0.

```mermaid
flowchart TB
    APP(["Live application: web · API · mobile"])
    MCP{{"rf-mcp · perceive → act → perceive"}}

    subgraph CYCLE ["plan → generate → heal"]
    direction LR
        PLAN["<b>rf-planner</b><br/>/rf-plan"]
        SPEC["specs/<br/><b>business plan</b><br/>source of truth"]
        GEN["<b>rf-generator</b><br/>/rf-generate"]
        CODE["tests/robot/ + resources/<br/>suites · page objects"]
        HEAL["<b>rf-healer</b><br/>/rf-heal"]

        PLAN ==>|"explores<br/>and observes"| SPEC
        SPEC ==>|"every step<br/>replayed live"| GEN
        GEN ==> CODE
        CODE ==>|"suite goes red"| HEAL
        HEAL ==>|"patches<br/>resources/"| CODE
        GEN -.->|"recorded divergences"| SPEC
        HEAL -.->|"stale spec<br/>heal journal"| PLAN
    end

    APP <--> MCP
    MCP -.-> CYCLE

    classDef agent fill:#4f46e5,stroke:#3730a3,color:#ffffff
    classDef artefact fill:#e0e7ff,stroke:#6366f1,color:#1e1b4b
    classDef live fill:#059669,stroke:#047857,color:#ffffff
    class PLAN,GEN,HEAL agent
    class SPEC,CODE artefact
    class APP,MCP live
    style CYCLE fill:transparent,stroke:#94a3b8,stroke-dasharray:5 5
```

Solid arrows are the cycle; dotted arrows are the feedback loops that keep the
plan honest: the generator records where reality diverged from the plan, the
healer proposes replanning when the business flow itself changed, and every
repair lands in the heal journal the planner reads next time.

## The five agents

| Agent | Command | What it does |
|-------|---------|--------------|
| **rf-verifier** | `/rf-verify` | Independent read-only review of the original invariant, changes and replay evidence. No editing, shell, test execution or delegation. |
| **rf-planner** | `/rf-plan` | Explores the live application through rf-mcp (perceive → act → perceive, ARIA snapshots, real API responses) and writes a business-readable test plan under `specs/`. Every fact in the plan was observed live, never assumed. |
| **rf-generator** | `/rf-generate` | Turns one `specs/` plan into a runnable `.robot` suite. Its defining discipline: **no step lands in a file before it was executed live** through rf-mcp. Missing business keywords are added to the resource layer (page objects), never inlined in tests. |
| **rf-healer** | `/rf-heal` | Repairs a failing suite by fixing the **automation layer** (`resources/`), never by weakening what the test proves. Locator drift, timing, data drift and genuine functional changes each get their own treatment; genuine flow changes go back to the planner. |
| **rf-istqb** | `/rf-istqb` | Offline ISTQB agent (no rf-mcp session), two modes. **Design**: turns planner specs and recorder outputs (rf-web-recorder exports and drafts) into an **ISTQB test plan + test cases** document under `specs/istqb/` (ISO 29119-3 sections, one test case per scenario, and a normalized framework-neutral `replay` YAML block per case: human-readable AND replayable by an AI with any test framework). What no source supports stays marked « à compléter ». **Review** (`/rf-istqb revue <slug>`): audits a generated suite against its plan (traceability, test design, assertion strength, maintainability, independence) and writes a dated report with a verdict under `specs/istqb/revues/`; systematic for every generated suite, after `rf-verifier`. It never edits `tests/robot/` or `resources/`. Design mode ported from the SAPFX `sap-istqb` agent. |

## Mission contract v1 (2026-09-06)

Read [.claude/agent-contract.md](.claude/agent-contract.md): explicit permission,
hashed handoff, five healer outcomes, procedural budgets (2 candidates / 20
calls / 900 seconds), conservative recovery journal and compact evidence links.
No skips, weaker assertions or baseline replacement to obtain green. Independent
review is not itself a live replay. Negative cases in `tests/agent_eval/` have
offline oracle tests, not measured model performance.

Claude Code uses `/rf-verify`; Copilot selects `rf-verifier` after reload.
The verifier uses the generated `.github/agents/rf-verifier.agent.md`; the
four existing chatmodes remain in place. One PreToolUse hook in
`.claude/settings.json` serves both hosts. Readers preserve base permissions;
other calls require confirmation (`RF_AGENT_READ_ONLY=1` denies). Restart and
qualify host loading with a harmless read and denied edit before sensitive use.
On a development workstation the owner may switch a local `autonomous` policy
with `/autonomie on|off` (Claude Code or Copilot Chat) or
`python scripts/agent_policy.py on|off|status` (file
`.claude/agent-policy.local.json`, git-ignored): routine calls keep base host
permissions and only important phases ask (commit, push, tag, deletion,
installs, publication, unknown tools).
Tests validate the configured script, not the host UI. Budgets and journal
operation remain procedural; this is not an exactly-once runner or a server
authorization service. Journal only non-idempotent writes/repair mutations;
agents without shell request an authorized executing owner, never broader tools.

## Batch generation

`/rf-generate-all` chains the generator over every eligible spec (sequentially
shared page objects and one live session don't parallelize).

The cycle is closed by mechanical guards and explicit feedback loops:

- **Provenance**: each generated suite embeds the content hash (+ date) of
  its source spec; `python scripts/check_spec_sync.py` fails whenever a spec
  changed without regeneration: **the plan is the source of truth**.
- **Conventions**: `python scripts/check_conventions.py` mechanically rejects
  raw locators in test bodies and any `Sleep` (generator gate, post-edit hook
  in `.claude/settings.json`, CI).
- **Feedback loops**: on a functional change the healer returns
  `needs_human` and proposes the marker `> **Statut : PÉRIMÉE (date)**`, which
  only the planner applies (it blocks the guard until the planner
  re-explores); the generator records reality/spec divergences in the spec
  (« Écarts constatés à la génération ») before re-stamping; every repair is
  logged in `docs/heal-journal.md`, the drift memory the planner reads before
  writing locator notes.
- **Fiche memory**: when the optional `memoire` MCP server is mounted (dated
  fiches: lessons, decisions, traps and working rules), the agents call
  `rappeler` when an error looks already met or before a judgement call, and
  `ouvrir` to read the fiche they keep. A fiche is a dated observation: the
  live application decides, and an absent server never blocks.
- **Shared QA memory**: when the optional `qa-brain` MCP server is mounted (a
  RAG over the team's QA memory: keywords, specs, docs, lessons written after
  real incidents), the four agents query it (`qa_search`, `qa_ask`,
  `qa_grep`, `qa_open`, `qa_status`) before their judgement calls: which anchor
  holds, which layer a keyword belongs to, which class a failure falls into,
  which risk a test case carries. `qa_grep` (qa-brain 0.2.0, 2026-10-21)
  answers by a fact whether a keyword exists and with which signature, `qa_open`
  reads the document around a cited passage. It never replaces observation: the live application decides, a
  retrieved passage is a lead that gets cited, and an absent server is one line
  in the report, never a blocker.

## Spec-Test-Driven Development (STDD)

The cycle above serves one mindset, **Spec-Test-Driven Development**, shared
by every vertical built on these agents (SAPFX for SAP, ODOOFX for Odoo):

1. **Spec first, in human language.** The spec is a broad, overall vision
   expressed as instructions in human language, structured or not: a
   business goal, a user story, a BDD scenario, an existing test case or
   suite. The planner confronts it with the real system and writes its
   observed version under `specs/`, never from an assumption; that version
   is the source of truth, reviewed by a human, with a lifecycle status.
2. **Test derived from the spec.** The suite is generated from the plan, every
   step executed live before it is written, and sealed with the plan's sha256:
   a plan changed without regeneration fails the guard. Nobody hand-edits a
   generated suite to catch up with its plan; it is regenerated.
3. **Development derived from the test.** What the test needs and no keyword
   provides yet is added to the right layer (`resources/` here, the library in
   a vertical), never inlined as a workaround. The healer repairs `resources/`,
   never the test; a changed business flow goes back to the spec.

**Read against TDD.** STDD keeps the logic of TDD and moves it one brick
earlier. TDD is red, green, refactor: the test comes first, it fails, then the
code makes it pass. In STDD the first brick is the spec, and a spec is *green
by default, in theory*: it is written, believed and never run, so nothing can
make it fail. STDD puts it to the test on the real system: red where the
system refutes it, green once observed, and only then come the test and the
code.

What sets STDD apart: the spec is written in human language, never in code,
and in any form (BDD is one of them, a standard test file is another); the
version that counts is observed on the live system, not assumed, and
mechanically guarded; and it drives the automation code as well, not only
the tests.

## Non-negotiable conventions (what the agents enforce)

1. **Tests contain no raw locators.** CSS/XPath/element ids live in
   `resources/page_objects/*.resource` (one page object per page/screen/API
   domain) or `variables/locators.py`; tests speak business language.
2. **Never `Sleep` to wait.** Real synchronization only (`Wait For Elements
   State`, `Wait Until Element Is Visible`, `Wait Until Keyword Succeeds`).
3. **Robust assertions.** Stable ids, ARIA role + accessible name,
   `data-testid`, HTTP status codes, JSON field names, counts, never a
   localized display text when a stable anchor exists.
4. **Never fabricate locators.** Every locator was observed/probed live before
   being committed.
5. **Credentials never land in a file.** RF 7.4+ typed `Secret:` command-line
   variables, masked even at TRACE.

## Layout

```text
.claude/agents/        rf-planner / rf-generator / rf-healer / rf-istqb (canonical definitions)
.claude/commands/      /rf-plan  /rf-generate  /rf-generate-all  /rf-heal
.claude/settings.json  post-edit hook running both guards
.mcp.json              rf-mcp server declaration (Claude Code, project scope)
.vscode/mcp.json       same rf-mcp server, VS Code format (GitHub Copilot)
.github/chatmodes/     the agents as VS Code / Copilot chat modes (generated, never edit)
specs/                 business test plans (source of truth)
resources/             common.resource + page_objects/: the layer agents write & heal
variables/             env_<env>.yaml, shared locators.py (never credentials)
tests/robot/           generated suites: api/ · ui/web/ · ui/mobile/ · cross/
tests/unit/            pytest tests of the guard scripts
scripts/               check_spec_sync.py · check_conventions.py · hook_guards.py
docs/                  heal-journal.md (drift memory) · validation-live.md (runbook)
.github/workflows/     CI: unit tests + both guards
results/               robot outputs (gitignored)
```

## Quickstart

```bash
python -m venv .venv && .venv\Scripts\activate     # Windows
pip install -r requirements.txt                     # uncomment your channel's library first
rfbrowser init                                      # only if you enabled robotframework-browser
```

Open the folder in Claude Code (or any MCP-capable agent host): `.mcp.json`
declares the rf-mcp server. Then:

```
/rf-plan     the login flow of https://myapp.example.com
/rf-generate specs/login-flow.md
/rf-heal     tests/robot/ui/web/login_flow.robot
```

With **GitHub Copilot in VS Code**, no extra setup: `.vscode/mcp.json`
declares the same rf-mcp server (start it from the MCP servers view on first
use), and the agents are available as chat modes. Pick `rf-planner`,
`rf-generator`, `rf-healer` or `rf-istqb` in the chat mode picker instead of
the slash commands. The chat modes are generated from `.claude/agents/` by
`scripts/regen_agent_definitions.py`: edit the agent, then regenerate.
Each agent carries a `version:` field, the repository's release version (the
`VERSION` file here); the generator refuses a missing or divergent one and
writes it into every generated chat mode, so a release that forgets an agent
fails the check.

## Relationship to SAPFX

The SAP-specific incarnation of these agents (SAP GUI perception keywords,
UI5 locator engines, healing telemetry) lives in the SAPFX project and stays
there. This project is the **universal core**: rf-mcp's generic contracts only
(`manage_session`, `execute_step`, `get_session_state`, `get_locator_guidance`,
`run_test_suite`…), no application-specific plugin required.

## Contributing

Issues and pull requests are welcome, written with or without AI assistance:
[AI_POLICY.md](AI_POLICY.md) says what every contribution needs (understood,
checked by a run, the local checks green) and what a reviewer looks at first.
