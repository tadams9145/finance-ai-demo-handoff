# Final independent verification receipt

29 November 2026 · Combined candidate `7cf631aa7acfe6b4600a54fbab0cc9c9308177a7` · Tree `5ab8412dab956a892bd24191d12c918dd9bc5d44`

A disposable detached checkout ran the project’s pinned Python and Node dependencies offline. It finished clean. Both browser checks used intercepted assets and mock data. No process listened on the two mocked browser origins. [Changed files](changed-files.txt) · [Toolchain and lock hashes](toolchain.txt) · [Clean status](worktree-status.txt)

| Check | Result |
| --- | --- |
| Python and configured mypy | 1,249 passed, 2 skipped and 22 warnings. The optional pinned frontend audit accounts for both skips. The binding tests contributed five passes. Configured mypy passed over 60 source files. [Full pytest](pytest.txt) · [Focused binding tests](bindings-tests.txt) · [Mypy](mypy.txt) |
| Binding CLI | 16 comparison sections and 20 uncovered compiler pins. The report counted 30 semantic agreements, 26 reference agreements, 4 representation differences, 9 mismatches and 31 unverified entries. The focused tests check reference-versus-behavior classification, same-case extraction evidence, scorer mutation and separation controls, and the bounded missing-evidence diagnostic. Fresh compiler build and runtime execution digests matched the frozen scorecard identities. Release equivalence remains unqualified. [Binding report](binding-report.json) · [Statistics](binding-stats.json) |
| Locked ACR canvas | The golden declaration matched at 766 bytes and all nine ordered steps matched compiler output. Mocked Chrome checked two slots, nine nodes, nine labelled edges, two outcomes and zero API or external requests. The browser fixture bundler warned that a React Flow module directive was ignored. [Browser](locked-acr-browser.txt) · [Fixture hashes](canvas-inputs.sha256) |
| Existing Studio | Production Vite build passed, 15 JavaScript tests passed, and existing mocked review browser boundaries passed. [Build](studio-build.txt) · [JavaScript](studio-js.tap) · [Browser](studio-browser.txt) |
| Python packages | Built four wheels and four source distributions. Installed a standalone SDK environment with six distributions and a full wheel environment with 57. Dependency checks passed. Installed SDK runs compiled the exact 766-byte declaration, and the full consumer exercised the in-process Finance session and authorization routes. All 42 development-wheel Python files and 10 UI/API files matched the combined checkout’s inputs and generated build. [SDK consumer](py-sdk-only-consumer.txt) · [Full consumer](py-installed-consumer.txt) · [Inventory](dev-wheel-inventory.txt) |
| TypeScript package | Packed the offline tarball and rebuilt the dist independently. Both matched the checked-in 40-file dist. A clean strict consumer compiled and ran, and six shipped JS files passed 65/65 tests on the rebuilt dist. [Consumer](ts-consumer.txt) · [Distribution parity](ts-dist-parity.txt) · [Client tests](ts-client-tests.tap) |
| Frozen scorecard | Exact tracked JSON match with 43/43 extractions and 43/43 route/outcome pairs. Label rotation preserved replies and lowered matches to 0/43 and 31/43. Renaming IDs and files and permuting cases preserved replies and both 43/43 scores with independent relabeling. The OS denied adapter reads of the actual synthetic oracle. Extended evidence confirmed 86 unique source receipts and 43 model observations. [Frozen result](scorecard.json) · [Extended evidence](scorecard-extended.json) · [Counts](scorecard-evidence-counts.txt) |
| Aggregate Ruff | Same 17 inherited lint diagnostics and six inherited format failures as the baseline. Lint matching used paths, locations, rule codes and messages. [Comparison](ruff-baseline-parity.txt) · [Lint](ruff-lint.json) · [Format](ruff-format.txt) |

## Production asset and archive parity

All nine as-built package hashes match the original candidate `f264480`. The ten generated UI and API documentation files match the original production build byte for byte. The source-inclusive UI manifest differs only at `studio-ui/src/styles.css`, where Tailwind excludes the test harness from scanning. This resolves the development archive footprint observed at `3315191`. [Package checksums](packages.sha256) · [Production asset hashes](production-assets.sha256) · [Archive comparison](archive-baseline-comparison.txt) · [Build manifest](build-manifest.json)

## Commands

Run from the pinned checkout with a fresh `$qa_tmp` outside the source tree.

```sh
export UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
uv sync --offline --frozen --extra trusted --group dev
.venv/bin/python scripts/security/check_local_dependencies.py
.venv/bin/python -m pytest -q -rs
.venv/bin/python -m pytest -q studio_tests/test_m1_bindings.py
.venv/bin/python -m mypy
.venv/bin/ruff check --output-format json
.venv/bin/ruff format --check
.venv/bin/python -m qualification.m1 > "$qa_tmp/scorecard.json"
cmp provenance/m1-acr/scorecard.json "$qa_tmp/scorecard.json"
.venv/bin/python -m qualification.m1 --include-case-evidence
.venv/bin/python -m qualification.m1.bindings
(cd studio-ui && npm ci --offline --ignore-scripts --no-audit --no-fund && npm run build)
node --test studio-ui/tests/*.test.mjs
export STUDIO_BROWSER_EXECUTABLE='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
node studio-ui/tests/review-packet-preview.browser.mjs
node studio-ui/tests/locked-acr.browser.mjs
.venv/bin/python scripts/build_api_docs.py --output studio-ui/dist/api-docs
.venv/bin/python scripts/build_sdk.py --ui-directory studio-ui/dist --output "$qa_tmp/artifacts"
uv build --offline --no-cache --out-dir "$qa_tmp/artifacts" --package eva-finance-desk
uv build --offline --no-cache --out-dir "$qa_tmp/artifacts" --package eva-force-backend-fixture
uv export --offline --frozen --extra trusted --group dev --no-emit-workspace --output-file "$qa_tmp/locked-third-party.txt"
studio-ui/node_modules/.bin/tsc -p packages/eva-workflow-client --noEmitOnError --outDir "$qa_tmp/ts-dist-second"
```

The clean Python environments used `uv venv --offline`, `uv pip sync --offline --require-hashes` with the lock export, `uv pip install --offline --no-deps` with the rebuilt wheels, and `uv pip check --offline`. The SDK-only environment used the SDK's five transitive dependencies selected from the same lock export. The TypeScript test staged all six shipped JavaScript files beside the freshly packed `dist` and ran `node --test`. The strict standalone consumer installed the new tarball with `npm install --offline --ignore-scripts --no-audit --no-fund`, then ran pinned `tsc -p tsconfig.json` and `node out/main.js`. Python and TypeScript consumers adapted the earlier independent baseline test inputs and ran anew.

This verification covers a local synthetic pipeline and a mocked, locked browser fixture. Release Engineering toolchain approval, Finance acceptance, security adoption, C24, durable approve/return and release equivalence remain open.
