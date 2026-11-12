# Apple polish verification

## Offline evidence

`node scripts/apple_polish_offline_check.mjs` renders the actual Studio components in Node with synthetic initial state. It exercises Builder, API & SDK, Run history, and Review inbox, including loading, empty, unavailable, collapsed, permission-limited, invalid-reason, failed-refresh, and recorded-decision states. It checks rendered landmarks and labels, disabled actions, exact long proposal and digest values, and keyboard-focusable JSON markup. Five stylesheet source assertions cover focus and the three appearance preferences plus forced colors. See [offline-check.json](offline-check.json) for the cases and source fingerprints.

Playwright's pinned headless Chromium executable was absent. The installed Google Chrome process exited with `SIGABRT` before opening a local file, and Playwright reported `kill EPERM` while cleaning up. The process exited and Playwright removed its temporary directories. No HTTP listener or connection was attempted during the offline check. Screenshots, viewport geometry, computed appearance, keyboard interactions, and axe scans remain pending.

## Foreground browser evidence

The existing approval runner can exercise the additional Apple polish checks with its owned browser and isolated workspace:

```sh
.venv/bin/python -B scripts/pilot_acceptance.py \
  --ui-directory provenance/apple-polish/ui \
  --build-manifest provenance/apple-polish/build-sha256.json \
  --check-redesign --check-apple-polish
```

The seven added checks and six added axe scans cover whole-app captures at 1440 × 1100, 1280 × 800, and 390 × 844. The 720 × 550 viewport represents the CSS space available at 200% on a 1440 × 1100 viewport. The runner measures Builder panel order and document overflow, checks keyboard focus and Escape restoration, emulates appearance preferences independently, and captures loading, unavailable, empty, long packet metadata, disabled decisions, and run receipt states. The captured paths and measured dimensions appear in the foreground run's `applePolishViewports` report entries.
