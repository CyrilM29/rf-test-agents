# CLAUDE.md

Default to concise responses: lead with the conclusion, dense bullet points, no preamble or filler, except for critical security, ambiguity needing clarification, or learning contexts.

## Agent contract v1 (2026-09-06)

Five roles include independent read-only `rf-verifier` (`/rf-verify`). The
method in `.claude/agent-contract.md` is authoritative over historical advice
about healer skips, spec edits or unbounded replay. Verticals copy the common
scripts/contract without a runtime dependency and add their own domain checks.
Healer outcomes: `repaired_verified`, `application_defect`, `blocked`,
`needs_human`, `not_verified`; procedural budget 2 candidates / 20 calls / 900s.
One PreToolUse hook in `.claude/settings.json` serves Claude Code and Copilot:
readers retain host permissions, all other calls ask (`RF_AGENT_READ_ONLY=1`
denies; the workstation owner may switch a local `autonomous` policy with
`/autonomie on|off` or `python scripts/agent_policy.py on|off|status`, file
`.claude/agent-policy.local.json`, git-ignored: routine calls then keep host
permissions and only important phases ask; only a human switches it:
`/autonomie` is not model-invocable, and any change to an approval rule, the
policy file, host settings, hook or policy script, asks under every policy).
Qualify host loading before
trusting enforcement. `agent_contract.py`
checks handoff hashes and supplied verdict facts; `agent_journal.py` records
recovery milestones, never automatically replays. Since 2026-09-26
`agent_handover.py` keeps each mission's handover trail beside that journal
(one immutable `results/agent_runs/<mission>/handover/NNNN.json` per entry,
writable with Write alone), so another agent of the family can resume after a
restart, timeout or crash: `resume` merges the journal verdicts and resuming
still means new sessions, target proof and re-perception, never replay
(contract § Handover trail). Since 2026-09-29 every agent definition carries
`version: X.Y.Z`, the release version of the repository that ships it (here
the `VERSION` file, 1.0.0; a vertical uses its library's version): the
generator refuses a missing, malformed or divergent one and writes it into
every generated banner, a unit test pins it to the version source, and a
schema 2 handoff names its `producer` (agent and version), schema 1 sidecars
staying valid. At each release, align everything that carries the version
before tagging (contract § Agent versions). Offline component tests and
the negative case catalogue are not measured LLM performance. Regenerate the
canonical agents into four legacy chatmodes and `.github/agents/rf-verifier.agent.md`.

Guidance for AI assistants working in this repo. Keep it accurate: update it
when structure or conventions change.

## Language / Langue

**Respond to the user in French** and write user-facing documents in French;
READMEs are bilingual (EN + `*.fr.md` with cross-link banners: preserve that
pattern). Do not translate code, identifiers, Robot Framework keyword names,
CLI commands, JSON, or proper nouns. This CLAUDE.md, the agent definitions and
git commit messages stay in English.

**Never use the em dash (« — ») anywhere in this repo**: docs, READMEs, `specs/`,
`memory/`, docstrings and code comments, emitted strings, agent definitions, CI
workflows and config. Replace it with a colon, a comma, parentheses, or by
splitting the sentence: French puts a space before the colon
(« terme : explication »), English does not (`term: explanation`). It is the #1
tell of AI-generated text, and it is **enforced mechanically** by
`scripts/check_no_em_dash.py` (CI, the `PostToolUse` hook and a unit test
scanning the real tree). Its `ALLOWED` map is the only escape hatch, and each
entry pins an exact count, so a second occurrence fails the guard.

## Observe, do not fix

When a test run fails (red test, accessibility violation, baseline or snapshot
drift, regression): report the finding (file, screen or page, rule, impact,
useful output) and stop there. Do not fix the application under test, and do
not fix the test itself either, without an explicit request.

- No convenience baseline update, no `--update-snapshots` to turn a suite green.
- Healer agents run only on request.
- When unsure whether to observe or fix: observe, then ask.
- Exception: a fix that was explicitly asked for, or the development work in
  progress on this repo, is delivered in full, as usual.

## Memory (three coexisting layers)

1. **Project memory (this repo, public-safe)**: `memory/` at the repo root,
   anonymized durable project facts (no personal data, no machine paths, no
   private URLs); index `memory/MEMORY.md`, rules in `memory/README.md`.
2. **Private cross-project base**: `E:\QA_GenAI\agent-memory\`, user
   profile/preferences, machine specifics, cross-project facts, research
   notes; contract in its `PROTOCOLE.md`. Never published.
3. **Claude Code auto-memory** (Claude only): internal pointers, no
   duplication of the other layers.

Read both indexes at session start. New fact: publishable + project-specific
→ layer 1; personal/machine/cross-project → layer 2. One fact per file,
update the index in the same operation, never secrets anywhere.

## What this is

**Universal Robot Framework test agents**: the plan → generate → heal cycle
(style Playwright Test Agents) driven on live applications through the
**rf-mcp** (RobotMCP) MCP server, generalized from the SAP-specific agents of
the SAPFX project (same author). No
application-specific plugin required: only rf-mcp's generic contracts
(`manage_session`, `execute_step`, `get_session_state` with ARIA snapshots,
`get_locator_guidance`, `build_test_suite`, `run_test_suite`).

Channels: web (Browser/Playwright or SeleniumLibrary), HTTP APIs
(RequestsLibrary), mobile (AppiumLibrary): anything rf-mcp can load.

## Layout

| Path | Role |
|------|------|
| `.claude/agents/` | **Canonical agent definitions**: `rf-planner.md` (test basis review first, since 2026-11-05: the request's business premise is confronted with the domain's practice and the plan opens with its verdict; then live exploration → spec), `rf-generator.md` (spec → suite, every step executed live before writing), `rf-healer.md` (repairs `resources/`, never tests), `rf-istqb.md` (offline ISTQB agent with two modes; **design**: planner specs + recorder outputs → test plan + test cases under `specs/istqb/`, normalized framework-neutral replay block per case; **review** (2026-10-01, `/rf-istqb revue <slug>`): audits a generated suite against its plan, sidecar and the verifier's verdict on seven axes (traceability, test design, assertion strength, maintainability, independence and safety, target and channel honesty, and since 2026-11-05 the validity of the plan's test basis) and writes a dated report with numbered findings and its own verdict (`approved`, `approved_with_recommendations`, `changes_requested`, `not_reviewable`, distinct from the verifier's) under `specs/istqb/revues/<slug>.revue.md`; the review is systematic, every generated suite goes through `/rf-verify` then this review; never invents, never edits `tests/robot/` or `resources/`; design mode ported from SAPFX's sap-istqb, review mode born in ODOOFX's reviewer and first written into the agent in SAPFX, back-ported here as the method owner). All four also query the **optional `qa-brain` MCP RAG** (shared QA memory: keywords, specs, docs, lessons written after real incidents) BEFORE their judgement calls, each with its own list of decisions; three guardrails in every definition: live observation decides (a passage is never a perception, a verified step or a proof of repair), the source is cited when a passage guided a choice, and it is NEVER blocking (server absent or in error = one line in the report, the normal workflow continues). Adding the tools to the subagent's `tools:` front matter is part of it, otherwise the instruction has no effect. |
| `.claude/commands/` | Slash commands `/rf-plan`, `/rf-generate`, `/rf-generate-all` (batch, sequential), `/rf-heal`. |
| `.claude/settings.json` | Project hooks: after every Write/Edit of specs/tests/resources/variables, `scripts/hook_guards.py` runs both guards (conventions violations block; spec-sync drift is reported non-blocking). |
| `.mcp.json` | rf-mcp server declaration (`robotmcp --transport stdio --without-frontend`); the console script survives rf-mcp 0.35 unchanged: see « rf-mcp compatibility notes ». |
| `.vscode/mcp.json` | The same rf-mcp declaration in VS Code's MCP format, so the generated chat modes work under GitHub Copilot. The server key MUST stay `rf-mcp`: the chat modes reference tools as `rf-mcp/<tool>`. |
| `specs/` | Business test plans (Markdown, French): **the source of truth**. See its README for the contract. `specs/istqb/` holds the ISTQB test plans + test cases written by rf-istqb (test-design documentation, outside `check_spec_sync.py`'s scope), and `specs/istqb/revues/` its dated review reports of generated suites. |
| `resources/common.resource` | Cross-page business keywords + global Setup/Teardown wrappers. |
| `resources/page_objects/` | ONE `.resource` per page/screen/API domain: locator variables on top, business keywords below. The layer the generator writes and the healer patches. |
| `resources/*.py`, `resources/js/` | In a vertical that needs them (none here, RF_GenAI has both): Python helper libraries imported by the page objects and JavaScript probes they read. They belong to the automation layer: the generator inventories them before writing, puts new Python there rather than inline in a suite, and the healer repairs a defect there as a defect of the project. |
| `variables/` | `env_<env>.yaml` (environment data), `locators.py` (selectors shared across page objects). Never credentials, `Secret:` typed CLI variables only. |
| `tests/robot/` | Generated suites, ventilated: `api/`, `ui/web/`, `ui/mobile/`, `cross/`. |
| `scripts/check_spec_sync.py` | Provenance guard: each generated suite embeds its spec's sha256 (+ generation date); a spec changed without regeneration fails the guard, as does a spec carrying the `> **Statut : PÉRIMÉE (…)**` marker, which the healer proposes and only an authorized planner applies. `--stamp` after each (re)generation. |
| `scripts/check_conventions.py` | Mechanical guard for conventions #1/#2: raw locators in test bodies, `Sleep` anywhere. Generator gate, hook, and CI. |
| `scripts/check_guidance_sync.py` | Consistency guard for convention #8: the numbered conventions must stay carried by every agent definition (the three live agents share them with CLAUDE.md by design; the offline rf-istqb applies them to the documents it writes). Ported from SAPFX. |
| `scripts/regen_agent_definitions.py` | Generates `.github/chatmodes/*.chatmode.md` (VS Code / Copilot dialect) from `.claude/agents/rf-*.md`; `--check` guards drift in CI. Ported from SAPFX. |
| `docs/heal-journal.md` | Drift memory: one entry per heal session (class, before → after, evidence). The planner reads it before writing locator notes. |
| `docs/validation-live.md` | Runbook for the first live end-to-end validation of the cycle. |
| `tests/unit/` | pytest tests of the guard scripts (`python -m pytest tests/unit -q`). |
| `.github/workflows/ci.yml` | CI: unit tests + both guards (no robot dry run, channel libraries are not installed in CI). |
| `results/` | Robot outputs (gitignored): always `--outputdir` here. |
| `.gitattributes` | LF in the repository AND in the working copy (2026-10-22). A handoff sidecar pins the sha256 of its evidence on their bytes, so a CRLF checkout breaks a sidecar signed in LF (ODOOFX first, then RF_GenAI): every vertical that keeps sidecars pins LF the same way (contract § Handoff). |

## Commands

```bash
pip install -r requirements.txt                 # uncomment the channel libraries you need
robot --dryrun --outputdir results/dry tests/robot/    # keyword/import resolution, no target system
robot --outputdir results -v "APP_PASSWORD: Secret:..." tests/robot/ui/web/<suite>.robot
#                             ^ the SPACE after the name's colon is REQUIRED by RF's
#                               -v type syntax; without it the value stays the literal
#                               string "Secret:..." and Fill Secret rejects it
python scripts/check_spec_sync.py               # spec ↔ suite provenance guard (+ stale-spec markers)
python scripts/check_spec_sync.py --stamp tests/robot/ui/web/<s>.robot specs/<p>.md
python scripts/check_conventions.py             # conventions #1/#2 guard (raw locators, Sleep)
python scripts/check_guidance_sync.py           # conventions still carried by the agent definitions (#8)
python scripts/regen_agent_definitions.py       # (re)write the VS Code chat modes; --check in CI
python -m pytest tests/unit -q                  # unit tests of the guard scripts
python scripts/agent_handover.py resume <mission>   # read an interrupted mission's trail (0 resume, 1 nothing, 2 stop, 3 reconcile)
```

## rf-mcp compatibility notes

- Validated against the **0.31.x** contract and re-validated on **0.35.0**
  (2026-07-24, then exercised live end-to-end on 2026-07-25): the generic tool
  contracts the agents rely on (`manage_session`, `execute_step`,
  `get_session_state`, `build_test_suite`…) are unchanged; the 0.32/0.33 series
  were never published.
- The PyPI distribution is **`rf-mcp`** (importable package `robotmcp`; there
  is no `robotmcp` distribution on PyPI). The `robotmcp` console script that
  `.mcp.json` launches still exists in 0.35 (now alongside an `rf-mcp` alias,
  plus onboarding subcommands `init`/`doctor`/… handled before the server).
- **Desktop classification trap (rf-mcp ≥ 0.34)**: re-measured live on 0.35.0
  (2026-07-25), and the trap is **`analyze_scenario`, not `manage_session
  init`**: `analyze_scenario` classifies from the scenario TEXT, so native-
  desktop tokens ("desktop", "win32", an `.exe` name…) yield
  `detected_session_type: desktop_testing` **even with `context="web"`
  explicitly passed**, no web library is loaded (`libraries_loaded:
  ["BuiltIn"]`, `PlatynUI.BareMetal` first in the search order) and
  `get_session_state` serves a desktop stub (placeholder `page_source`,
  `aria_snapshot: null`) instead of the DOM/ARIA snapshot, the agents'
  perception channel. The classification is **sticky**: importing `Browser`
  afterwards and opening the right URL restores `is_browser_session: true` but
  NOT perception; only a new session does. `manage_session init` classified
  nothing from its `scenario` text (`session_type` stayed `unknown`): which is
  why the agents' ritual opens sessions with `init` + explicit `libraries=[...]`
  and deliberately diverges from the server's own instructions ("call
  analyze_scenario ONCE to start… NEVER call manage_session(action='init')").
  The three agent definitions carry the warning in their session ritual
  (convention #8).
- Since 0.34 the server's agent-instructions template defaults to `lean`
  (`ROBOTMCP_INSTRUCTIONS_TEMPLATE=standard` restores the verbose one).

## Conventions (do not break)

1. **Tests contain no raw locators**: CSS/XPath/ids live in
   `resources/page_objects/` or `variables/locators.py`; tests speak business
   language.
2. **Never `time.sleep`/`Sleep`**: real synchronization only.
3. **Robust assertions**: stable ids, ARIA role + accessible name, HTTP
   status, JSON field names, counts; never localized display text when a
   stable anchor exists.
4. **Never fabricate locators**: everything committed was observed/probed
   live through rf-mcp.
5. **The spec is the source of truth**, never hand-edit a generated suite to
   catch up with its spec; regenerate (or consciously re-stamp).
6. **Credentials never in files**, `Secret:` typed command-line variables.
7. Agent definitions in `.claude/agents/` are the canonical source; other
   assistant formats are **generated**, never forked:
   `python scripts/regen_agent_definitions.py` writes
   `.github/chatmodes/*.chatmode.md`, and `--check` fails CI when a chat mode
   drifts from its source (edit the agent, then regenerate in the same commit).
8. **Ground rules are quadruplicated by design**: conventions and the rf-mcp
   session ritual appear in the three agent files AND here. Any change must be
   mirrored in all four in the same commit (each agent carries a sync note).
9. **Spec lifecycle markers** close the feedback loops: on a genuine
   functional change the healer returns `needs_human` and PROPOSES the marker
   `> **Statut : PÉRIMÉE (date)**, …`, which only an authorized planner applies
   (contract § Roles and verdicts; it blocks `check_spec_sync.py` until the
   planner re-explores and removes it); the
   generator records reality/spec divergences under
   `## Écarts constatés à la génération` before re-stamping; every heal
   session appends to `docs/heal-journal.md`.

## This repo is the reference for agentic testing

**Read this before designing or changing any test agent, here or elsewhere.**

This repo is the reference whenever the subject is:

- agentic testing in general;
- agents plus MCP for Robot Framework;
- the reasoning mindset of test agents, that is the four agents
  `rf-planner`, `rf-generator`, `rf-healer` and `rf-istqb`: what each one is
  for, what it must refuse to do, and how they hand work to one another.

The method is defined here and updated here first. The verticals (SAPFX for
SAP, rf-ivalua for Ivalua, and any future one) APPLY that method with their
own capabilities; they do not fork it. A methodology improvement found while
working on a vertical is back-ported here, then propagated to the others, so
the four agents keep the same reasoning across every vertical.

Practical consequence for an assistant working in another repo: when a
question touches the workflow, the ground rules or the division of labour
between test agents, look here for the answer instead of improvising a local
one. What belongs to a vertical is its CAPABILITIES, not its method.

## Spec-Test-Driven Development (STDD): the mindset

The five agents, the guards and the layout above serve one mindset, named
**Spec-Test-Driven Development** (STDD) on 2026-09-23 and shared by every
vertical built on these agents (SAPFX for SAP, ODOOFX for Odoo, rf-ivalua for
Ivalua). Three links in a chain, each one driving the next:

1. **Spec first, in human language.** In STDD the spec is a broad, overall
   vision expressed as instructions in human language, structured or not: a
   business goal in a few sentences, a user story, a BDD scenario (Gherkin),
   an ISTQB test case, an existing suite to take over. It is what launches
   the planner, which confronts it with the live system (perceive → act →
   perceive) and writes its observed version under `specs/`, never from an
   assumption: dated, reviewed by a human, carrying a lifecycle status
   (current, `PÉRIMÉE`, blocked). That observed version is the source of
   truth for the rest of the chain.
2. **Test derived from the spec.** The generator produces the suite from the
   plan, every step executed live before it is written; the suite embeds the
   sha256 of its plan and `check_spec_sync.py` fails when a plan changed
   without regeneration. A generated suite is never hand-edited to catch up
   with its plan: it is regenerated (convention #5).
3. **Development derived from the test.** What the test needs and no keyword
   provides yet is added to the right layer (`resources/` here, the library
   `src/` in a vertical), never inlined as a workaround in a test. The healer
   repairs `resources/`, never the test; a changed business flow goes back to
   the spec (`PÉRIMÉE` marker) and through exploration again (convention #9).

**Read against TDD (framing of 2026-09-25, from the user).** STDD keeps the
logic of TDD and moves it one brick earlier. TDD is red, green, refactor: the
test comes first, it fails, then the code makes it pass. In STDD the first
brick is the spec, and a spec is *green by default, in theory*: it is written,
believed and never run, so nothing can make it fail. STDD puts that brick to
the test on the real system: the planner's confrontation is its red phase
(the assumptions the system refutes), the observed spec is its green phase,
and only then come the test and the code. A spec nobody has confronted is
green the way an unrun test is green: by default, not by proof. Say it as
« the same logic, one brick earlier », never as STDD against TDD.

What sets STDD apart: the spec is written in human language, never in code,
and in any form (BDD is one of them, a standard test file is another); the
version that counts is observed on the real system, not assumed, and
mechanically guarded; and it drives the automation code as well, not only the
tests. Never present STDD as opposed to BDD. The feedback loops (« Écarts
constatés à la génération », heal journal, independent verifier review, ISTQB
documents) are what keep the chain honest. The notion is described publicly on the AI
Cabra website (method section on the home page, FAQ and glossary entries).

## Relationship to SAPFX

SAP-specific capabilities (SAP GUI perception, UI5 engines, healing telemetry,
`sapfx-mcp` overlay) stay in SAPFX. The agent methodology (workflow, ground
rules, layout, the four agents' respective mindsets) is owned by this repo,
per the section above: the two agent sets are kept conceptually aligned but
have no code dependency.

## Status / next steps

- [x] Project bootstrap (2026-07-23): agents + commands + layout + provenance
      guard + bilingual READMEs, generalized from SAPFX.
- [x] Agentic-system hardening (2026-07-24): feedback loops (PÉRIMÉE marker,
      « Écarts constatés » section, heal journal), mechanical guards
      (`check_conventions.py`, post-edit hook, CI), dated provenance stamp,
      unit tests for both guards, `/rf-generate-all`, `.mcp.json` launch fix
      (`robotmcp` console script).
- [x] **First live validation (2026-07-24)**: full cycle run end-to-end against
      https://www.saucedemo.com through rf-mcp, `/rf-plan` (live exploration →
      `specs/saucedemo-connexion-panier.md`), `/rf-generate` (3 tests, 3 gates
      green, live run 3/3 PASS), simulated locator drift → suite red (1/3) →
      `/rf-heal` (diagnosed unaided, one-line resource fix, back to 3/3 PASS,
      first `docs/heal-journal.md` entry). Results and findings in
      `docs/validation-live.md`.
- [x] **Bidirectional port with SAPFX (2026-07-24)**: pushed the feedback
      loops and `check_conventions.py` to SAPFX (branch
      `port-agent-feedback-loops`); pulled back its two better answers:
      `regen_agent_definitions.py` (VS Code chat modes generated from the
      canonical agents, closing the item below) and `check_guidance_sync.py`
      (convention #8 enforced by a guard rather than by a prose note). The
      guard immediately caught a real gap: only `rf-generator.md` carried
      convention #6, so the healer had no `Secret:` syntax to reproduce a
      failure with.
- [x] **Live re-validation on rf-mcp 0.35.0 (2026-07-25)**: MCP session ritual,
      ARIA perception, live suite run (`3/3 PASS`) and a full `/rf-heal` cycle
      on a simulated drift (red `2/3` → diagnosed unaided → `3/3 PASS`, journal
      entry). Two corrections came out of it: the desktop-classification trap
      was documented against the wrong entry point (it is `analyze_scenario`,
      not `manage_session init`, and it is sticky), and this environment's
      `PYTHONIOENCODING=utf-8:surrogateescape` crashes Robot's console writer
      under PowerShell: run `robot` from Bash, or set `PYTHONIOENCODING=utf-8`.
      Details in `docs/validation-live.md`.
- [x] Turnkey GitHub Copilot experience (2026-08-06): `.vscode/mcp.json`
      declares rf-mcp in VS Code's format (server key `rf-mcp`, matching the
      `rf-mcp/<tool>` references in the generated chat modes); Copilot setup
      documented in both READMEs' Quickstart.
- [x] **Handover trail (2026-09-26)**: the family rule « agents record their
      findings and progress as they go so another agent can resume » is
      implemented here first as an extension of the contract's Recovery
      section, not beside it. `scripts/agent_handover.py`: one immutable JSON
      file per entry (an agent without a shell writes the next number with
      Write; nothing ever rewrites a past entry), a secret screen, a strict
      sequence (gap, tampering, stray file, leftover lock: stop), agreement
      with the handoff sidecar, and a `resume` that merges the journal
      verdicts, so a `sent` write still forces read-only reconciliation.
      49 unit tests, counter-proof played (neutering the screen and the exit
      code fails 9 of them); two negative eval cases. Propagated to SAPFX,
      RF_GenAI, ODOOFX and Playwright_GenAI the same day.
- [x] **Family alignment from the SAPFX keyword-usage analysis (2026-10-22)**:
      the healer inspects results with RobotCode when it is installed, the
      Robot result API otherwise; only an authorized planner applies the
      `PÉRIMÉE` marker, the healer proposes it; the permission hook treats
      the keyword search tools of rf-mcp and of an overlay as reads, in the
      three naming dialects; business keyword names follow the language the
      project's resources layer already uses (locators and code identifiers
      stay English); the generator inventories the Python helper libraries
      of `resources/` and puts new Python there, the healer's repair surface
      includes them; Browser's `Fill Secret` takes only `%ENV_VAR`; evidence
      hashes are taken on the bytes and the repository pins LF
      (`.gitattributes`). Propagated to SAPFX, ODOOFX and RF_GenAI the same
      day; Playwright_GenAI not yet.
