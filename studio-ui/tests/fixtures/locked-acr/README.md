# Locked ACR canvas fixture

Run from the Studio repository root after installing the pinned Python and Studio
UI dependencies.

```sh
UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy uv sync --offline --frozen --extra trusted --group dev
npm --prefix studio-ui ci --offline --ignore-scripts --no-audit --no-fund
STUDIO_BROWSER_EXECUTABLE="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" node studio-ui/tests/locked-acr.browser.mjs
```

Omit `STUDIO_BROWSER_EXECUTABLE` when Playwright's Chromium is already installed.
The test compiles the existing SDK example, bundles the browser fixture in
memory, and serves it from Playwright interception. No listener is started.

The unchanged `acr.canvas.json` and `acr.compile-context.json` are from
`outputs/ecolab-force-implementation-plan-20261125/contracts/` in the parent
workspace. These frozen synthetic authoring specimens allow the test to run in
an independent checkout. Their SHA-256 sums are:

- `acr.canvas.json` — `6937753e6870960afe79feb07497232eaf45685572196b4a877ae16b1df9e646`
- `acr.compile-context.json` — `c4abeec7c5064de1bedd348d08d4b52b0c0fce08c09121ba8140460c49ddfa26`

The declaration assertion compares the canvas selections and context to the
existing golden bytes and real SDK compiler result. A separate assertion
compares every ordered instruction to the compiler's verified result. The
browser uses independent expectations for labels and physical connectivity.
Terminal outcomes appear within their finalizer cards, keeping all nine actual
steps visible. The fixture covers rendering and locked interactions.
