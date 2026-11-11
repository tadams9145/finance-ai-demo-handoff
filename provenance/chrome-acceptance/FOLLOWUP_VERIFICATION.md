# Chrome follow-up correction and remaining gates

The manual Chrome results in [CHROME_ACCEPTANCE.md](CHROME_ACCEPTANCE.md) describe
the pilot build served before this correction. The author, stale-source, reload,
input-retention, manual narrow-layout/keyboard, and 60-second expiry observations
remain valid within that stated scope.

## Corrected finding

An expired review with no human decision incorrectly said “The decision remains
in Review inbox.” The shared run inspector now displays “The proposal and its
evidence remain available in Review inbox.” Approved/rejected reviews retain the
recorded-decision guidance, including approved runs that later block.

The reviewer reproduced the defect in the actual React component renderer before
the fix. The final renderer passes eight states, including expired/no-decision
and approved/blocked continuation; see [rendered-ui-after.json](rendered-ui-after.json).
TypeScript, formatting, design-token consistency and the strict static audit also
passed. These are offline component/build checks, not fresh Chrome acceptance of
the corrected sentence.

The isolated corrected UI is `provenance/chrome-acceptance/ui`. Source/build
checksums are in [corrected-build-sha256.json](corrected-build-sha256.json).
No runtime, SDK, workflow contract or permission behavior changed. The prior
pilot UI and all prior milestone/pilot evidence remain unchanged. The original
fixture and copied baseline still match; see [preservation.json](preservation.json).

## Resume the live check

The existing user-started foreground service still serves `provenance/pilot/ui`.
In the same terminal that owns it, stop with Ctrl-C and run:

```sh
test -f "$eva_browser_workspace/workspace.sqlite" && \
.venv/bin/python -B -m studio_lab.server \
  --port 8808 \
  --database "$eva_browser_workspace/workspace.sqlite" \
  --ui-directory provenance/chrome-acceptance/ui \
  --review-fixtures
```

Keep the same workspace variable and database. The file-existence check prevents
accidentally starting a new database if the shell variable is absent. This restart
loads the corrected UI and provides a real server-restart acceptance opportunity.
Fixture codes rotate per process; provide the three new code lines directly as
text for the live test, never in saved evidence or command-line arguments.

The previously supplied reviewer/observer entries were rejected. The screenshot
text could not be recovered reliably, so no role-dependent action was bypassed or
claimed as tested. Fresh reviewer approval/rejection and exact-result comparison,
observer restrictions, same-database server restart, corrected copy in Chrome,
supplier live reuse and automated accessibility/network/page-error checks remain
open. Browser reload is not server restart, and manual keyboard/layout observation
is not an automated accessibility scan.
