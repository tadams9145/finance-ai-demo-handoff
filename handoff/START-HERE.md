# Demo build: start here

3 December 2026 · Handoff pack for a fresh implementation session

You are building a demo, not a product. Everything you need is in this repository: the code, `PRD.md`, `handoff/` (these six files) and `reference/` (two background documents and the workstation rules). Paths in this pack are relative to the repository root. Read `PRD.md` at the repository root first: it says what the product must do and why. Then read this file and the five others in `handoff/` in the order below; they say how the demo is built. Where the two differ on the demo, this pack wins. Together they are the whole brief. Where any other document disagrees with this pack, this pack wins.

## The goal in one paragraph

Build a working demo of a visual workflow builder and its Python SDK, on synthetic data, for one workflow: a pricing change-request review (called "ACR" in the code). It runs with a scripted model now and must keep a clean seam for an Azure-hosted model later. It is built and verified on this machine first, then deployed to an Azure sandbox. It does not need to be production ready. It does need to be honest: anything simulated is labelled as simulated.

## What the demo shows (seven steps)

1. A developer installs the Python SDK and runs the pricing review from a quickstart.
2. A Finance analyst builds the same review on the visual canvas from approved blocks; a forbidden step is refused.
3. The analyst writes example cases, sees them pass, and reads a plain-language summary of the workflow.
4. The analyst submits and cannot activate; a second person activates.
5. A request runs: the model proposes, rules check, a reviewer approves or returns.
6. The builder shows what each step did in that run.
7. An engineer imports an exported project into an empty folder and gets the approved result.

## Reading order

| # | File | What it gives you |
|---|---|---|
| 1 | `START-HERE.md` | This file |
| 2 | `RULES-AND-STOPS.md` | What you may and may not do, and when to stop and ask |
| 3 | `REPO-AND-ENV.md` | The starting commit, how to assemble the base, setup and test commands, what breaks first |
| 4 | `SCOPE-AND-STEPS.md` | Each demo step: what exists, what to build, and the check that proves it |
| 5 | `AZURE-AND-MODEL.md` | The deployment shape, sign-in, and the model seam |
| 6 | `DONE-AND-REPORT.md` | Work order, definition of done, the demo script, and the report to file |

## Decisions already made

- **Code base:** this repository, on its one branch, `main`. It is the starting commit `7cf631aa7acfe6b4600a54fbab0cc9c9308177a7` with seven security commits already applied on top (`REPO-AND-ENV.md`). There is no other branch and no remote you need.
- **Which pricing review:** the one that already runs in the Studio, `finance-acr-business-v1` (`studio_lab/finance.py:41`), copied under a new ID, `finance-acr-demo-v1`, with one AI summary node added. The original and its tests stay unchanged. Not the nine-step compiled review in `examples/m1-authoring/` and `qualification/m1/`; leave that harness alone.
- **One workflow definition:** the Studio's existing `Workflow` format is the single definition for the demo. The canvas, the SDK and the runtime already share it.
- **Who builds on the canvas:** a Finance analyst, not a delivery engineer.
- **Publish:** the analyst submits; a different person activates. This holds for synthetic releases too.
- **Model:** scripted now, behind an adapter chosen by configuration (`AZURE-AND-MODEL.md`).
- **Export:** a generated client project that calls the published workflow. It never runs the workflow by itself and never holds credentials.
- **Two changes to protected code are part of the plan:** the saved result leaves out AI text, and the demo's workflow may use the protected Finance operations (`PRD.md` section 15; `SCOPE-AND-STEPS.md`). Make these two and no others.
- **Names:** keep the `eva_*` package and module names in code for the demo. Do not rename packages. Change only what a viewer sees: use "Workflow Studio", not "EVA Studio", in the UI and console text. "EVA" is the name of the customer's own platform.

## Documents to ignore

Older plans for this program exist elsewhere and are deliberately not included. They describe a different pricing review, a different starting commit, a locked canvas and a delivery engineer as the builder. If you are shown one, this pack wins.

In the code, do not build from the roughly thirty `*_HANDOFF.md` files, or any instruction to "never call Azure". For this demo the Azure rules are the ones in `RULES-AND-STOPS.md`.

## Reference documents

| File | Use it for |
|---|---|
| `reference/SECURITY-FINDINGS.md` | Background only: findings of an earlier security review. It contains paths to files that are not in this package. Build nothing from it |
| `reference/BASELINE-TEST-RUN.md` | The record of a clean test run at the starting commit, on macOS. Its links point to files that are not in this package |
| `reference/AGENTS.md` | The workstation rules. They must be in force as `~/.codex/AGENTS.md` on the machine you work on |
| `START_STUDIO.md` | How the Studio is started and rebuilt |

## What is not known yet

The operator has not yet named the Azure subscription, resource group, region, or who creates the sign-in registration. Everything up to deployment can be built and verified without them. `RULES-AND-STOPS.md` says where to stop.

## How this pack was made

Two independent reviews of the repository chose the starting commit. A cold read of the existing plans found that none describes this demo. A read-only pass over the code at the starting commit supplied the paths, line numbers and commands. The seven security commits are already applied. No tests were run after that, so treat line numbers and the list of what breaks as a guide, and confirm each when you open the file.
