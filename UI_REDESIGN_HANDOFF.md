# EVA Studio interface redesign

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
approval/browser checks and requires twelve axe scans. These **live checks have
not yet run against the redesigned build**. Mobile geometry, visual fidelity,
dropdown placement and real keyboard interactions still require that run and
inspection of its screenshots. The previous design's accepted browser result
does not qualify this new build.
