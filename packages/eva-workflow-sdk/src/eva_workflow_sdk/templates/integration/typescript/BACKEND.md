# Node 24 TypeScript worker

Install the supplied `@eva/workflow-client` version in `package.json` from its
local tarball. Extract trusted package artifacts into a fresh project
directory. The client has no transitive Node dependencies. Node 24 can run
the generated TypeScript module directly.

```sh
mkdir -p node_modules/@eva/workflow-client
tar -xzf /path/to/eva-workflow-client-@SDK_VERSION@.tgz --strip-components=1 -C node_modules/@eva/workflow-client
node --test worker.test.mjs
node worker.mjs --origin http://127.0.0.1:8788 --database worker.sqlite submit --key quote-001 --input example-input.json
node worker.mjs --origin http://127.0.0.1:8788 --database worker.sqlite inspect --key quote-001
node worker.mjs --origin http://127.0.0.1:8788 --database worker.sqlite consume --key quote-001
```

Start the matching packaged Studio with the released workflow available.
Each worker invocation reads the current synthetic code from standard input.

For a backend job, connect a `Client` with `createLoopbackTransport(origin)`
and sign in with an explicitly supplied synthetic identity. Open a `Store`
and call `await execute(bind(client), store, "submit", key, inputs)` with the
existing business request key. Close both objects in `finally`. Schedule a
read or consumption job for a review pause and use an explicit operator
action for a replay. Node's SQLite API uses blocking disk I/O, so keep this
work in a background worker when integrating with an HTTP server.
