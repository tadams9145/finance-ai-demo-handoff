# EVA Studio precision UI polish

## Status

The precision UI build passed full foreground acceptance in
[20261111T225834Z-e91d2554](provenance/automated-acceptance/20261111T225834Z-e91d2554/report.json):
22 browser checks, 18 axe scans and installed SDK consumers. On 12 November,
the saved desktop/laptop builder and narrow reviewer screenshots were inspected;
these views show coherent panels, readable content and no visible overlap.
This inspection covers those images, not every interaction or supporting screen.

The current source also includes a later drag optimization. Its isolated preview
and remaining browser gate are documented in [DRAG_PERFORMANCE_HANDOFF.md](DRAG_PERFORMANCE_HANDOFF.md).
The earlier polish pass does not validate that later change. The latest attempt
passed SDK HTTP checks but Chrome closed during launch before opening a page.
No alternative tool or Terminal automation was used to bypass that boundary.

The actual local `apple-design` skill was read, along with its complete guidance.
There are no linked guidance files in that package. The maintained DESIGN.md
records the applied direction: a precise desktop workspace with immediate press
feedback, readable hierarchy, stable controls, restrained selection color and
independent appearance preferences. React Flow retains graph manipulation.

The accepted Stack-style build remains in `provenance/ui-redesign/ui`; its passed
15 browser checks and 12 axe scans are historical baseline evidence, not a pass
for this polish. SDK 0.4.1 and backend behavior are unchanged.

## What changed

- Shared typography, colors, panel geometry, controls, focus and disabled states.
- A quieter shell with workflow actions on the relevant authoring screens.
- Compact, legible nodes; grouped configuration; clearer connection controls.
- Review submission times, receipt metadata, required reasons and recorded outcomes.
- Selected run state, readable history and consistently grouped API/SDK panels.
- Reduced-motion, reduced-transparency and increased-contrast treatments.

The design system has one CSS/token owner. Five GPT-6.1 Sol agents handled the
system, builder, supporting screens, verification and independent review. See
`provenance/apple-polish/DIRECTION.md` for scope and ownership.

## Completed local checks

- 252 guarded Studio tests passed on the final source.
- Eight existing run-state renders and 15 new component-state renders passed.
- Five stylesheet source assertions passed; these do not prove computed layout.
- TypeScript, the isolated production build, Python lint/format, Prettier,
  DESIGN lint, generated-token consistency and the strict UI audit passed.
- The 35-entry source/build manifest passed the no-socket preflight in
  `provenance/automated-acceptance/20261111T225622Z-9a054583/report.json`.
- All 496 protected historical files and 105 original/copied fixture files match.

See [verification summary](provenance/apple-polish/verification-summary.json),
[offline component evidence](provenance/apple-polish/offline-check.json), and
[independent review](provenance/apple-polish/INDEPENDENT_REVIEW.md).

## Foreground verification

The command below identifies the historical polish build. Current source has since
changed; use the command in DRAG_PERFORMANCE_HANDOFF.md for current verification.
Reproducing this historical gate requires its matching source snapshot:

```sh
cd /Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab
.venv/bin/python -B scripts/pilot_acceptance.py \
  --ui-directory provenance/apple-polish/ui \
  --build-manifest provenance/apple-polish/build-sha256.json \
  --check-redesign \
  --check-apple-polish
```

The runner uses cached dependencies, disposable databases and its own foreground
processes on 127.0.0.1:8810. It refuses occupied ports and reserves the user's
8808 and 8812 services. It shuts down its own processes and verifies cleanup.
No existing database is attached, and fixture access codes are kept out of reports.

The expanded gate preserves the existing nine workflow and six redesign checks.
It adds seven polish checks and six axe scans, requiring **22 browser checks and
18 axe scans** in total, plus installed Python/TypeScript SDK HTTP acceptance.
It captures desktop (1440), laptop (1280), narrow (390), and a 720px reflow proxy.
The reflow proxy is not a claim of actual 200% browser zoom or device testing.

Evidence is written to a new `provenance/automated-acceptance/<timestamp>-<suffix>/`
directory. Review `report.json` and the `chrome/apple-polish-*.png` screenshots.
Do not declare visual acceptance from an automated pass alone: inspect the images
and correct confirmed issues. Axe incomplete rules require human judgment.

`--preflight-only` checks prerequisites and fingerprints without opening sockets.
Its report explicitly says that live acceptance did not run.

## Open the new local preview

In a separate foreground terminal, use a fresh synthetic workspace on unused
port 8814. This leaves the user's existing previews untouched:

```sh
cd /Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab
eva_apple_workspace=$(mktemp -d /tmp/eva-apple-preview.XXXXXX)
.venv/bin/python -B -m studio_lab.server \
  --port 8814 \
  --database "$eva_apple_workspace/workspace.sqlite" \
  --ui-directory provenance/apple-polish/ui \
  --review-fixtures
```

Open http://127.0.0.1:8814. Keep the terminal open; Ctrl-C stops this preview.
Retain that temporary database path if testing restart recovery. Do not save
process-specific fixture codes in documentation or screenshots.

## Preservation

`provenance/apple-polish/preserved-before-sha256.json` records all 496 historical
provenance/default-build files present before work began. The source/build manifest
identifies the new output separately. The original financial fixture, SDK archives,
accepted builds, existing databases and user-owned services are preserved.

The preparation-time verification report and independent review in
`provenance/apple-polish/` retain their original pending-live status. The later
foreground report linked above supersedes that status for the polish build. No dependency downloads, remote fonts, telemetry or CDN assets were
introduced.
