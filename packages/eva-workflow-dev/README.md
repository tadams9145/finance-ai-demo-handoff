# EVA workflow developer runtime 0.6.0

Optional synthetic runtime for `eva-workflow test` and `eva-workflow dev`.
The wheel includes Studio and its locally built UI. The lightweight
`eva-workflow-sdk` remains independently installable without this package.

Install the matching local wheels with your approved offline dependency cache.
Then run `eva-workflow init my-workflow`, change to that directory, and run
`eva-workflow doctor` and `eva-workflow test`.

`eva-workflow dev --port 8822` starts a foreground Studio on `127.0.0.1`
with a temporary database. Ctrl-C stops it. Supply `--database new.sqlite` to
retain a fresh workspace; the starter command refuses existing database files.
The runtime prints process-local synthetic identity codes. Do not put these
codes into source control. Approvals remain explicit and independently authorized.

All connector operations use synthetic fixtures. This does not provide production
authentication, live cloud integrations, distributed workers or Windows support.
The qualified environment is Python 3.12 on macOS. No network is used by the test
command; dev serves only the explicit loopback port. Tracing is disabled.

Maintainers build this distribution from the repository's `studio_lab` sources and
an isolated UI build with `scripts/build_sdk.py`. The staged source distribution
contains those sources and the UI and can be rebuilt independently. Do not build
this metadata-only directory directly.

The 0.6 runtime also serves immutable published release contracts and complete
Python/TypeScript integration projects. Studio’s integration workbench uses
these read-only exports. Generated workers persist application intent and run
IDs separately, pause for independent review, and deduplicate their example
result writes. Run inspection and direct links never resubmit execution.
