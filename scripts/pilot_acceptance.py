"""Run offline pilot acceptance in a permitted foreground terminal; own every test process."""

import argparse
import errno
import hashlib
import json
import os
import queue
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "provenance/chrome-acceptance/ui"
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
CODE_LINE = re.compile(
    r"Synthetic (author|reviewer|observer) access code \(this process only\): ([A-Za-z0-9_-]{32})"
)


class AcceptanceFailed(RuntimeError):
    """Bounded diagnostics; never contain child output or fixture codes."""


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def port_closed(port: int) -> None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
            connection.settimeout(2)
            result = connection.connect_ex(("127.0.0.1", port))
    except OSError:
        raise AcceptanceFailed("loopback_check_blocked") from None
    if result == 0:
        raise AcceptanceFailed("port_occupied_no_process_changed")
    if result != errno.ECONNREFUSED:
        raise AcceptanceFailed("loopback_check_blocked")


def preflight(chrome: Path) -> dict:
    if sys.version_info[:2] != (3, 12):
        raise AcceptanceFailed("python_3_12_required")
    for executable in ("node", "npm", "uv"):
        if not shutil.which(executable):
            raise AcceptanceFailed(f"missing_{executable}")
    if not chrome.is_file() or not os.access(chrome, os.X_OK):
        raise AcceptanceFailed("chrome_executable_unavailable")
    for relative in (
        ".venv/bin/python",
        "studio-ui/node_modules/playwright/index.mjs",
        "studio-ui/node_modules/axe-core/axe.min.js",
    ):
        if not (ROOT / relative).is_file():
            raise AcceptanceFailed("cached_dependency_missing")
    expected = json.loads(
        (ROOT / "provenance/chrome-acceptance/corrected-build-sha256.json").read_text()
    )
    for relative, checksum in expected.items():
        if digest(ROOT / relative) != checksum:
            raise AcceptanceFailed("corrected_ui_fingerprint_mismatch")
    checksums = dict(
        (filename, checksum)
        for checksum, filename in (
            line.split() for line in (ROOT / "artifacts/sdk/SHA256SUMS").read_text().splitlines()
        )
    )
    for name in ("eva_workflow_sdk-0.4.1-py3-none-any.whl", "eva-workflow-client-0.4.1.tgz"):
        path = ROOT / "artifacts/sdk" / name
        if digest(path) != checksums.get(name):
            raise AcceptanceFailed("sdk_archive_fingerprint_mismatch")
        expected[str(path.relative_to(ROOT))] = checksums[name]
    for relative in (
        "scripts/pilot_acceptance.py",
        "scripts/pilot_http_sdk_check.py",
        "scripts/approval_browser_check.mjs",
        "examples/human_approval/python_consumer.py",
        "examples/human_approval/typescript-consumer.mjs",
        "examples/supplier_approval/consumer.py",
        "examples/supplier_approval/workflow.bundle.json",
        "scripts/supplier_approval_package_check.py",
    ):
        expected[relative] = digest(ROOT / relative)
    return expected


def stop_owned(process: subprocess.Popen | None) -> bool:
    """Return false after forced termination; never find or signal processes by port/name."""
    if process is None or process.poll() is not None:
        return True
    process.send_signal(signal.SIGINT)
    try:
        process.wait(timeout=60)
        return True
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)
        return False


def collect_codes(stream, received: queue.Queue) -> None:
    # Do not retain or forward arbitrary stdout. Readiness codes live only in memory.
    for line in stream:
        match = CODE_LINE.fullmatch(line.strip())
        if match:
            received.put((match[1], match[2]))


def start_server(port: int, database: Path) -> subprocess.Popen:
    return subprocess.Popen(
        [
            str(ROOT / ".venv/bin/python"),
            "-B",
            "-m",
            "studio_lab.server",
            "--port",
            str(port),
            "--database",
            str(database),
            "--ui-directory",
            str(UI),
            "--review-fixtures",
        ],
        cwd=ROOT,
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )


def await_codes(server: subprocess.Popen) -> dict[str, str]:
    received: queue.Queue = queue.Queue()
    threading.Thread(target=collect_codes, args=(server.stdout, received), daemon=True).start()
    deadline = time.monotonic() + 20
    codes = {}
    while len(codes) < 3:
        if server.poll() is not None:
            raise AcceptanceFailed("owned_server_start_failed")
        if time.monotonic() >= deadline:
            raise AcceptanceFailed("owned_server_start_timeout")
        try:
            role, code = received.get(timeout=0.1)
            codes[role] = code
        except queue.Empty:
            continue
    return codes


def safe_json(output: str, codes: dict[str, str]) -> dict:
    if any(code in output for code in codes.values()):
        raise AcceptanceFailed("fixture_code_output_withheld")
    try:
        value = json.loads(output)
    except ValueError:
        raise AcceptanceFailed("invalid_child_evidence") from None
    if not isinstance(value, dict):
        raise AcceptanceFailed("invalid_child_evidence")
    return value


def accepted(report: dict) -> bool:
    sdk, browser = report.get("sdk", {}), report.get("browser", {})
    return (
        sdk.get("passed") is True
        and sdk.get("live_http") == "passed"
        and set(sdk.get("consumers", {}))
        == {"python_service", "typescript_service", "python_supplier"}
        and browser.get("passed") is True
        and browser.get("portClosed") is True
        and report.get("cleanup") == "passed"
        and report.get("sdk_exit") == 0
        and report.get("browser_exit") == 0
        and "failure" not in report
    )


def execute(report: dict, output: Path, port: int, chrome: Path) -> None:
    server = child = None
    codes: dict[str, str] = {}
    owned_started = False
    orderly = True
    with tempfile.TemporaryDirectory(prefix="eva-pilot-acceptance-") as temporary:
        try:
            port_closed(port)
            print(
                f"Running installed SDK consumers on disposable loopback port {port}…", flush=True
            )
            server = start_server(port, Path(temporary) / "workspace.sqlite")
            owned_started = True
            report["cleanup"] = "failed"
            codes = await_codes(server)
            child = subprocess.Popen(
                [
                    str(ROOT / ".venv/bin/python"),
                    "-B",
                    str(ROOT / "scripts/pilot_http_sdk_check.py"),
                    "--loopback",
                    f"http://127.0.0.1:{port}",
                ],
                cwd=ROOT,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            stdout, _ = child.communicate(
                codes["author"] + "\n" + codes["reviewer"] + "\n", timeout=300
            )
            report["sdk_exit"] = child.returncode
            if child.returncode != 0:
                raise AcceptanceFailed("installed_sdk_http_failed")
            report["sdk"] = safe_json(stdout, codes)
            orderly = stop_owned(server)
            port_closed(port)
            if not orderly:
                raise AcceptanceFailed("sdk_server_forced_cleanup")
            print("Running Chrome approval, accessibility and recovery checks…", flush=True)
            child = subprocess.Popen(
                ["node", str(ROOT / "scripts/approval_browser_check.mjs")],
                cwd=ROOT,
                env={
                    **os.environ,
                    "STUDIO_BROWSER_PORT": str(port),
                    "STUDIO_BROWSER_UI_DIR": str(UI),
                    "STUDIO_BROWSER_OUTPUT_DIR": str(output / "chrome"),
                    "STUDIO_BROWSER_EXECUTABLE": str(chrome),
                },
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            report["browser_exit"] = child.wait(timeout=300)
            browser_report = output / "chrome/report.json"
            if browser_report.is_file():
                report["browser"] = safe_json(browser_report.read_text(), codes)
            if report["browser_exit"] != 0 or not report.get("browser", {}).get("passed"):
                raise AcceptanceFailed("browser_acceptance_failed")
        finally:
            # A second Ctrl-C must not skip the bounded cleanup. No detached workers.
            previous = {
                sig: signal.signal(sig, signal.SIG_IGN) for sig in (signal.SIGINT, signal.SIGTERM)
            }
            try:
                stopped = []
                for owned in (child, server):
                    try:
                        stopped.append(stop_owned(owned))
                    except (OSError, subprocess.TimeoutExpired):
                        stopped.append(False)
                if owned_started:
                    port_closed(port)
                    report["cleanup"] = "passed" if orderly and all(stopped) else "failed"
                else:
                    report["cleanup"] = "no_process_started"
            finally:
                for sig, handler in previous.items():
                    signal.signal(sig, handler)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8810)
    parser.add_argument("--chrome", type=Path, default=CHROME)
    parser.add_argument(
        "--preflight-only", action="store_true", help="No sockets, browsers or servers"
    )
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535 or args.port == 8808:
        parser.error("Choose port 1024–65535 other than the user-owned demo port 8808.")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    output = ROOT / "provenance/automated-acceptance" / stamp
    output.mkdir(parents=True, exist_ok=False)
    report: dict = {
        "passed": False,
        "mode": "preflight" if args.preflight_only else "full",
        "started_at": datetime.now(UTC).isoformat(),
        "port": args.port,
        "working_directory": str(ROOT),
        "sdk": {"live_http": "not_run"},
        "browser": {"passed": False, "status": "not_run"},
        "cleanup": "no_process_started",
    }

    def interrupted(_signal, _frame):
        raise KeyboardInterrupt

    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        report["fingerprints"] = preflight(args.chrome)
        report["preflight"] = "passed"
        if not args.preflight_only:
            execute(report, output, args.port, args.chrome)
            report["passed"] = accepted(report)
            if not report["passed"]:
                raise AcceptanceFailed("acceptance_evidence_incomplete")
    except KeyboardInterrupt:
        report["failure"] = "interrupted"
    except AcceptanceFailed as error:
        report["failure"] = str(error)
    except subprocess.TimeoutExpired:
        report["failure"] = "owned_child_timeout"
    except (OSError, ValueError):
        report["failure"] = "local_prerequisite_or_evidence_unavailable"
    finally:
        signal.signal(signal.SIGTERM, previous)
        report["finished_at"] = datetime.now(UTC).isoformat()
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    status = (
        "PASSED"
        if report["passed"]
        else (
            "PREFLIGHT ONLY — live acceptance NOT RUN"
            if args.preflight_only and "failure" not in report
            else "NOT PASSED: " + report.get("failure", "incomplete")
        )
    )
    print(status)
    print(f"Evidence: {output / 'report.json'}")
    return 0 if report["passed"] or (args.preflight_only and "failure" not in report) else 1


if __name__ == "__main__":
    sys.exit(main())
