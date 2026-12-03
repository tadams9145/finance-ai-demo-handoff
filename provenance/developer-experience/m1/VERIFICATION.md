# M1 implementation and verification

SDK/runtime 0.6.0 implements immutable release-bound clients, complete durable
consumer projects, redacted inspection and the Studio integration workbench.
Implementation complete; qualification remains incomplete as detailed below.

Final integrated Python suite: 328 passed. TypeScript: 39 passed before the
additional parity corpus. Strict mypy (37 source files), Ruff, UI typecheck and
production build passed. Route parser, deterministic ZIP extraction and unsafe
path checks passed. See adjacent logs and package build manifests.

The installed-consumer rehearsal uses actual wheels and a TypeScript tarball in
fresh external projects. Exact generated worker functions run in separate Python
and Node processes through an injected JSON-lines transport into the real ASGI
API. Both languages passed approval, rejection, blocked input, lost acknowledgement,
process crash, concurrent submit/consume, read-only reopening and trace scenarios;
five admitted runs and one application effect each. This is not live HTTP
qualification. Final artifacts and their source/build hashes are in packages-final.
Intermediate candidates are preserved separately.

Native Chrome loaded actual compiled Studio components with a deterministic mock
API from a local file. Keyboard release selection, uncertain acknowledgement,
history navigation, preserved input/request intent, explicit replay and direct
accepted-run inspection were observed. Native checks found and resolved a React
cleanup error from Promise-returning scrollTo and response JSON overflow. Final
accepted response had zero document overflow at 1440, 1024 and 390 pixels. Local
axe scans at those widths reported zero violations and one manual-review rule.
These targeted mocked checks are not the full automated/live browser acceptance.
Screenshot capture returned blank white content despite a populated accessibility
tree; pixel-level visual qualification remains incomplete. No screenshot pass is
claimed. The automated browser assertions remain available in dx_ui scripts.

Loopback listener creation is denied with EPERM in this environment; the installed
HTTP snippet rehearsal and new live preview could not run. Existing user services
were left untouched. The historical spawned-Chrome registration failure remains
an additional browser constraint. No security bypass was attempted. Human
first-time-developer timing/usability criteria remain unmeasured.
