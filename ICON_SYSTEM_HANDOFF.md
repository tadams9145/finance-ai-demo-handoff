# Unified interface icons

The latest build is `provenance/icon-system/ui`. The user-owned 8818 preview still
serves `provenance/provider-connections/ui` and has not been changed.

Lucide 1.71.0 remains the locally installed interface icon library. A shared
workflow-icons.tsx vocabulary maps scripted AI to BrainCircuit, conditions to
Split, saved results to Archive, review to UserRoundCheck and APIs to SquareCode.
Official Azure Functions and Snowflake artwork stays unchanged. No new dependency,
remote assets or emoji were introduced.

Neutral bordered tiles, 20px canvas/18px library glyphs and a consistent 1.75
Lucide stroke replace the less distinct pastel/sparkle treatment. Configuration,
contracts, mapping, connection, import/export, retry, identity, review status and
evidence controls now have appropriate decorative library glyphs. Text labels,
accessible names and action handlers remain intact. No drag state logic changed.

TypeScript, formatting, production build, DESIGN lint, strict static audit, 23
component-state renders, five stylesheet assertions, provider/mapping regressions
and 11 canvas-state cases passed. All three installed SDK consumers passed over
loopback HTTP. Chrome closed during launch before a page or browser assertions;
new screenshots and live visual verification remain pending. Cleanup passed.

[Acceptance attempt](provenance/automated-acceptance/20261112T154618Z-a758e718/report.json)
and [verification summary](provenance/icon-system/verification-summary.json).
All 47 source/build hashes match and 562 historical files remain unchanged.

## New foreground preview

Port 8820 was free when inspected. Use a separate disposable workspace:

```sh
cd /Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab
eva_icon_workspace=$(mktemp -d /tmp/eva-icon-preview.XXXXXX)
.venv/bin/python -B -m studio_lab.server \
  --port 8820 --database "$eva_icon_workspace/workspace.sqlite" \
  --ui-directory provenance/icon-system/ui --review-fixtures
```

Open http://127.0.0.1:8820. Keep the terminal open; Ctrl-C stops this preview.
Existing databases and foreground services remain untouched.

## Remaining browser gate

```sh
cd /Users/tyler.a.adams/Developer/ecolab/eva-workflow-studio-lab
.venv/bin/python -B scripts/pilot_acceptance.py \
  --ui-directory provenance/icon-system/ui \
  --build-manifest provenance/icon-system/build-sha256.json \
  --check-redesign --check-apple-polish
```

Inspect the resulting desktop, laptop and narrow screenshots and canvas-drag.json
before declaring live visual/performance acceptance. No sandbox workaround was used.
