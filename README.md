# Finance AI demo: code and handoff

3 December 2026

This repository holds everything needed to build the demo: the code, the product requirements, and the brief for the implementation session. It has one branch, `main`.

| Where | What it is |
|---|---|
| `PRD.md` | The product requirements: what the product is, who uses it, what it must do in the demo and after, and what it must never do |
| `handoff/` | The brief for the implementation session: how the demo is built. Six files. **The session starts with `handoff/START-HERE.md`** |
| `reference/` | Two background documents and a copy of the workstation rules |
| everything else | The code. `START_STUDIO.md` says how the Studio is started |

## The state of the code

- `main` is the starting commit `7cf631a` plus seven security commits, already applied, plus one commit that adds these documents.
- The starting commit is the last one with a recorded clean test run (1,249 passed, on macOS). After the security commits some tests are expected to fail; fixing that is the session's first task.
- The seven commits each had one conflict, in a log file the starting commit does not have. It was resolved the same way each time, by leaving that file out.

## Before starting the session

1. On the machine that will do the work, install Python 3.12, uv, Node 22 or later, git, and a browser the interface checks can drive. The first package install needs network access.
2. Put `reference/AGENTS.md` in place as `~/.codex/AGENTS.md` if the same working rules should apply there.
3. Open the session at the root of this repository and tell it to read `handoff/START-HERE.md`.

## What is not here, on purpose

- The other branches and the full history of the original repository.
- The earlier plans. They describe a different build and would mislead.
- Any credential or `.env` file.

## Status

- The brief and the requirements were each reviewed by independent readers and corrected. A final reader then read both together and found fifteen corrections, which were applied on 3 December 2026. They have not been re-read since, and the move to one branch came after that.
- The tests have not been run since the security commits were applied, so the brief's list of what breaks afterwards comes from reading the code.
- The owner confirmed the two changes to protected code on 3 December 2026.
- The two background documents in `reference/` are unedited copies and mention files that are not included. The brief says to build nothing from them.
- Deployment needs inputs the brief lists and does not have: the sandbox subscription and resource group, a sign-in registration, and the tools to build a container.
