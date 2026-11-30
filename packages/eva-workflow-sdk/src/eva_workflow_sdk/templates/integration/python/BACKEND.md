# Python 3.12 worker

Install the SDK version in `requirements.txt` from your supplied local
wheel directory, which must include the dependency wheels. With a Python 3.12
virtual environment active, run these commands in the export directory.

```sh
mkdir -p vendor
cp /path/to/local-wheels/*.whl vendor/
python -m pip install --no-index -r requirements.txt
python -m unittest test_worker
python worker.py --origin http://127.0.0.1:8788 --database worker.sqlite submit --key quote-001 --input example-input.json
python worker.py --origin http://127.0.0.1:8788 --database worker.sqlite inspect --key quote-001
python worker.py --origin http://127.0.0.1:8788 --database worker.sqlite consume --key quote-001
```

Start the matching packaged Studio with the released workflow available.
Each worker invocation reads the current synthetic code from standard input.

For a backend job, open a `Client.loopback(origin)` context, sign in with the
explicitly supplied synthetic identity and call `execute(bind(client), store,
"submit", key, inputs)`. Open one `Store` per job and close it in `finally`.
Pass the existing business request key from your job system. When it reports
`awaiting_review`, arrange a later read or consumption job for that key. Send
`replay` only as an explicit operator action after inspecting the unknown
intent. The worker uses blocking I/O, so call it from a background job or a
thread when integrating with an async web framework.

In offline CI, compare a candidate contract against the exported contract
and lock from this project.

```sh
eva-workflow compare-releases release-contract.json candidate-contract.json --lock consumer-lock.json
```

Exit 0 allows compatibility checks to proceed. Exit 2 identifies a breaking
wire change, exit 3 requests behavioral review, and exit 1 reports invalid
input or a mismatched lock. Check the field paths and remediation in the JSON
report. Regenerate the project explicitly when adopting a release.
