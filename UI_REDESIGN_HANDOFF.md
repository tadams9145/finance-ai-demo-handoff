# EVA Studio interface redesign

This is the preserved accepted baseline. The current source continues with the
[precision UI polish](APPLE_POLISH_HANDOFF.md), which has a separate build and
verification command. The acceptance results below describe the earlier checkpoint.

The visual reference is the user's second Stack AI screenshot: compact application
chrome, a large dotted workflow canvas, white panels, charcoal actions, subtle
borders, and small category/status accents. EVA retains its own branding and
synthetic workflow semantics.

## Scope

- Compact application navigation and workflow actions.
- Collapsible step library and configuration panel, with a focused canvas.
- Consistent workflow cards, status labels, forms and dialogs.
- Review queue and proposal details, run history, evidence and SDK workspace.
- Desktop editing and narrow-screen review, with keyboard alternatives.

React Flow, shadcn/Radix, Tailwind and Lucide remain the implementation foundation.
Fonts and assets stay local. Runtime permissions, published versions, human
approval, explicit retry, durable recovery and receipt lineage retain their
existing contracts. Saved state is shown only after a server acknowledgement.

## Isolated build and evidence

The redesign build is `provenance/ui-redesign/ui`. The previously accepted build
at `provenance/chrome-acceptance/ui`, historical pilot builds, SDK archives,
original financial fixture and existing databases are preserved. The user's demo
on port 8808 continues serving its existing build.

The redesigned source requires its own build manifest and acceptance command.
The historical command's default source fingerprints intentionally identify the
previous implementation; they must not be rewritten to pass the redesign.

```sh
cd /Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab
.venv/bin/python -B scripts/pilot_acceptance.py \
  --ui-directory provenance/ui-redesign/ui \
  --build-manifest provenance/ui-redesign/build-sha256.json \
  --check-redesign
```

Run acceptance in a permitted foreground terminal. It owns temporary data and
test processes on port 8810 and stops them afterward. It leaves port 8808 alone.
The agent session blocks loopback connections and listeners, so live execution
must not be represented as passed until the new report is reviewed.

## Open an interactive preview

After verification, a separate foreground terminal can serve a fresh synthetic
workspace on port 8812:

```sh
cd /Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab
eva_redesign_workspace=$(mktemp -d /tmp/eva-redesign-preview.XXXXXX)
.venv/bin/python -B -m studio_lab.server \
  --port 8812 \
  --database "$eva_redesign_workspace/workspace.sqlite" \
  --ui-directory provenance/ui-redesign/ui \
  --review-fixtures
```

Open http://127.0.0.1:8812. Keep the terminal open; Ctrl-C stops this preview.
Access codes printed there are synthetic, process-specific and must not be saved
in documentation or reports.

## Validation status

**Complete: the corrected redesign passed full live acceptance** in run
`20261111T222556Z-8a635248`. See its
[report](provenance/automated-acceptance/20261111T222556Z-8a635248/report.json)
and [evidence review](provenance/automated-acceptance/20261111T222556Z-8a635248/review.json).
All nine workflow/browser checks, six redesign checks and twelve axe scans passed
with zero detected accessibility violations. The installed Python service,
TypeScript service and Python supplier consumers passed over real HTTP.
All 39 recorded source/build/package fingerprints matched files at that checkpoint.

Four 390 × 844 viewport measurements stayed within the one-pixel rounding
tolerance: three had zero overflow, the mobile review view had one pixel.
No external page requests or uncaught page errors were recorded. Axe reported
incomplete rules on some views; the scan is not a complete accessibility certification.
Desktop and mobile screenshots were inspected. The browser's temporary workspace
was removed, port 8810 closed, and the user's original demo on 8808 remained PID
29626. All 184 protected files and the original/copied fixture snapshots match.

The failed runs below are retained as historical diagnostics, superseded by this
successful run. No further acceptance rerun is required for the current build.

The second run (`20261111T222236Z-62f33517`) stopped earlier on an immediate
keyboard-focus assertion after ArrowRight. The failure screenshot shows Contract
correctly focused and selected; Radix's roving-focus implementation schedules that
focus via `setTimeout`. The runner now waits up to five seconds for the actual
focus target, preserving the assertion without racing the scheduled transition.
SDK HTTP acceptance and cleanup passed again. That run did not reach the prior
contrast failure or the remaining review checks; complete acceptance was pending
at that point.

The first live redesign run (`20261111T221558Z-a01251ae`) passed SDK HTTP
acceptance, four Builder interaction checks, four axe scans, and both measured
mobile views with zero horizontal overflow. Its fifth axe scan failed on nine
step-library labels during a disabled/busy state. The full run is **not passed**;
remaining review/restart/replay checks were not reached. Cleanup passed, port 8810
closed, and the user-owned 8808 service remained running.

The disabled-row opacity that caused effective text contrast of 3.58:1 and 2.42:1
has been replaced with solid muted text on a neutral background (5.94:1). The
isolated UI has been rebuilt and its manifest refreshed. The original failing
build and manifest are retained with that run under `tested-build/` and
`tested-build-sha256.json`. The same foreground command above reruns acceptance
against the correction; the later successful run above verifies that correction.

The redesigned shell, library, node cards, inspector, review queue, run history,
evidence surfaces, SDK workspace and shared controls are implemented. The preview
uses the current runtime and SDK 0.4.1 without backend changes or new dependencies.

- 250 guarded Studio tests passed, including 22 acceptance-runner cases.
- Eight offline React run states passed.
- Type checking and the isolated production build passed.
- Token consistency, formatting and source audits passed.
- The original fixture and 184 historical evidence/build/package files are unchanged.

See `provenance/ui-redesign/INDEPENDENT_REVIEW.md` for independent source review.
The expanded foreground check covers six redesign checks plus the nine existing
approval/browser checks and requires twelve axe scans. The fresh successful run
above qualifies the redesigned build independently of the prior design's result.
