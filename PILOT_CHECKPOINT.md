# Local offline pilot checkpoint

The current Stack AI-inspired redesign is also verified. Its full acceptance
evidence is `provenance/automated-acceptance/20261111T222556Z-8a635248/`;
[UI_REDESIGN_HANDOFF.md](UI_REDESIGN_HANDOFF.md) provides the preview instructions
and exact acceptance scope. Earlier commits and tags below remain historical.

For the later completed manual Chrome walkthrough, see
[post-restart acceptance](provenance/chrome-acceptance/post-restart/CHROME_ACCEPTANCE.md).
The tag below retains the original pilot snapshot and its acceptance status at
that time; corrected UI and subsequent evidence are in later commits.

The subsequent automated closeout adds `scripts/pilot_acceptance.py`.
Its offline validation and the user's foreground live run both passed. The
[full acceptance report](provenance/automated-acceptance/20261111T214249Z-822bbf88/report.json)
records installed SDK HTTP consumers, nine Chrome checks, seven axe scans and
successful cleanup. Reproduction instructions remain in
[PILOT_HANDOFF.md](PILOT_HANDOFF.md#finish-automated-acceptance).

The experiment is checkpointed in its own local Git repository under the tag
`eva-studio-offline-pilot-0.4.1`. This is the repository's first commit, so it
includes the preexisting experiment and preserved financial baseline as well as
the pilot corrections and new example. It does not change the original
`eva-force-backend-fixture` repository. No remote push or deployment is performed.

Inspect the checkpoint from `eva-workflow-studio-lab`:

```sh
git show --no-patch eva-studio-offline-pilot-0.4.1
git status --short
```

The committed snapshot includes source, documentation, tests, prior evidence,
the isolated pilot UI and packaged SDK releases. Local environments, node_modules,
caches, SQLite databases and their lock/journal files are excluded. The previous
default `studio-ui/dist` remains unchanged on this workstation; the pilot's
separate UI is the checkpointed demonstration build.

`provenance/pilot/final/source-sha256.json` identifies final source/build files;
`evidence-sha256.json` identifies pilot evidence. `artifacts/sdk/SHA256SUMS`
covers every retained SDK archive, including the three new 0.4.1 packages.

Read `PILOT_VERIFICATION.md` before treating this checkpoint as accepted. The
tag's original interactive browser gate was environment-blocked; the later manual
Chrome follow-up is linked above. Business acceptance remains with the
program/business owner. The tag is a reproducible
offline technical checkpoint, not production approval.
