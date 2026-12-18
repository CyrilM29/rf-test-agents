# AI-assisted contributions

This repository builds agents that plan, write and repair Robot Framework tests, and
much of it is written with AI coding assistants. Contributions made the same way are
welcome. They are judged by the rules the agents themselves follow
([agent contract](.claude/agent-contract.md)): a claim counts only with its evidence,
and a person stays accountable for every line.

## What every contribution needs, AI-assisted or not

- You understand the change, you have read every generated line, and you can explain
  it in review.
- The change does one thing: no unrelated refactoring, no filler (comments that restate
  the code, tests that only mirror the diff).
- The checks pass on your machine:

  ```bash
  python -m pytest tests/unit -q
  python scripts/check_conventions.py
  python scripts/check_spec_sync.py
  python scripts/check_guidance_sync.py
  python scripts/check_no_em_dash.py
  python scripts/regen_agent_definitions.py --check
  ```

- Generated files are regenerated, never edited by hand: the chat modes under
  `.github/chatmodes/` and `.github/agents/` come from `.claude/agents/` through
  `scripts/regen_agent_definitions.py`.

## Evidence before claims

- How an agent or a suite behaves is shown by a run against a real application, cited
  with its date, target and result. A dry run, a review by a model or a line of
  reasoning says what is plausible, not what is true.
- If you could not run it, write `not verified`. That is an acceptable answer; a claim
  without a run is not.
- A skipped test is reported as missing, never as passed.
- A change to an agent definition or to the contract says which past mission or review
  was replayed with it, or that none was.

## Agent definitions, hooks and permissions are security-relevant

Other people's agents load what this repository ships. Name in the pull request any
new tool in an agent's tool list, any change to a hook or a permission rule, and any
network call or process launch, so that a reviewer looks at it on purpose. Never
commit a credential, a token or a dump of an environment, not even inside a trail, a
log or a test fixture.

## Robot Framework tooling first

Use [robotcode](https://robotcode.io/) for what it already does (static analysis, test
discovery, runs, results) rather than parsing Robot files or `output.xml` yourself. A
script that works around a missing capability names the upstream issue.

## Saying which tool you used

We do not ask you to name the assistant or the model you used: the review looks at the
change and its evidence, whatever produced them. Mention it if it helps the reviewer.
The same rules apply to the maintainer's own changes.

## Licence and right to submit

- Contributions are accepted under the [Apache-2.0 licence](LICENSE). By submitting, you
  confirm that you may do so and that no tool or source you used imposes conflicting
  terms.
- Do not paste text whose licence does not allow it: closed previews, paid course
  material, third-party prompts or skills that carry no licence. An idea can be
  rewritten in your own words; the text cannot be copied. When a change builds on
  third-party material under an open licence, name the source and its licence.

## Low-context submissions

Fully automated, unverified or mass-produced issues and pull requests may be closed
with a pointer to this page. Resubmit with the context: what changed, why, and how you
checked it.

## Writing

English or French. No em dash: a guard refuses it. Say what the change does, in plain
words.
