# Run Studio and Finance Desk together

From the delivered project directory, bootstrap a fresh Python 3.12 environment and workspace once.

```sh
python3.12 bootstrap.py --environment .venv --workspace workspace
```

Use the same workspace for later runs to preserve Studio releases and Desk history.

```sh
.venv/bin/python launch.py --workspace workspace
```

The foreground terminal prints the Studio and Finance Desk URLs after both hosts respond. The default ports are `8843` and `8844`. If either port is occupied, supply two distinct unused ports with `--studio-port` and `--desk-port`. Both hosts use `127.0.0.1`. The launcher checks the selected release against the generated client and the workspace’s published Studio release. The Desk opens `workspace/desk.sqlite` and creates it on the first successful start if needed.

Use the process-scoped synthetic author code to submit an assessment and the reviewer code to make a separate review decision. The launcher prints the codes in the foreground terminal. Enter them in the app during the current session. Press Ctrl-C once to stop both hosts. An unexpected exit also stops the surviving host.

## Switch to a reviewed release

Publish the candidate in the same Studio workspace. Use `prepare.py` to generate a separate client directory from that release. After reviewing the comparison, stop the launcher and restart with the explicit adoption flags.

```sh
.venv/bin/python launch.py --workspace workspace --generated adopted-release \
  --adopt-release --acknowledge-behavior-change
```

Use `--acknowledge-behavior-change` when the reviewed candidate changes behavior. After successful adoption, continue using `--generated adopted-release` on later launches. Existing assessments and pending reviews retain the releases they began with. New assessments use the active release.

The offline tests cover preflight, readiness and failure handling with injected probes. A separate foreground helper check exercises real child cleanup and Ctrl-C without binding sockets. Live loopback and browser qualification are pending.
