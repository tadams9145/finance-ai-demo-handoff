# Post-interruption verification — 12 November 2026

Resumed from clean committed HEAD `6119164`, including M3 delivery `bceb70a`.
No application, package, build, database, or existing-service changes were made.
This record supplements the M3 evidence; it does not replace historical results.

## Fresh checks

- Final source/build/UI and five package archive fingerprints: 148 unique paths,
  zero mismatches (143 source/build paths include the 64 UI manifest paths).
- Offline API documentation drift: five files checked, no drift.
- API reference: all 27 OpenAPI operations, schemas, references and local search pass.
- Hash route format and invalid-address assertions pass. Browser assertions in
  that script were not run by this invocation.
- Generated project archives: exact Python/TypeScript byte mappings, ZIP integrity,
  deterministic output and unsafe-path rejection pass.
- Full source suites and installed-consumer rehearsals were not repeated; their
  prior 373 Python / 52 TypeScript and installed-package results remain prior evidence.

## Current environment blockers

The documented server command on unused port 8822 exited 2 with
`Choose an unused loopback port.` Its server masks the underlying OSError.
A single diagnostic bind to the same unused loopback address confirmed
`PermissionError: [Errno 1] Operation not permitted` (see listener.json).
The server binds before opening its disposable database or starting its worker.
No listener was established; no alternate port or privilege bypass was attempted.

A single isolated Playwright Chrome launch exited before loading the offline probe
page, with SIGABRT. The fresh log does not establish the internal cause of that
abort; the earlier macOS registration diagnosis remains historical evidence only.
Playwright recorded process exit and temporary-profile cleanup. A subsequent lsof
lookup found no open files for its PID 35306. See browser-launch.txt.

Real HTTP consumer checks, listener-dependent exact Studio snippets, full automated
browser acceptance, the two pending focus regressions, current visual pixel review,
and full accessibility qualification remain incomplete. Existing mocked native UI
results do not close these gates. No new native browser or screenshot pass is claimed.
First-time human usability/timing remains unmeasured.

## Preservation and resume point

Existing services on 8808/8812/8814/8816/8818/8820 retain their original PIDs.
Ports 8822 and 8824 are unused. No task-owned server or browser process remains.
All five final archives and their source/build fingerprints are unchanged.
A fresh preservation check also confirms all 856 historical M0 hashes and 104
prior-milestone hashes match (see preservation.json).
No code defect was established by this verification pass. No push, deployment,
external package publication, security-setting change, or dependency download occurred.

When an environment supports a permitted foreground loopback listener and browser,
resume the remaining HTTP/browser gates against the existing final artifacts and
a new disposable synthetic database. Do not rerun completed implementation work.
