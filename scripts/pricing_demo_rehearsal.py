"""Run the seven-step local demo against one foreground Studio and retain its evidence."""

import argparse
import io
import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio_lab.server import run_server  # noqa: E402


class FixtureStartup(io.TextIOBase):
    """Keep the five process-local fixture codes in memory for the browser driver."""

    def __init__(self) -> None:
        self.codes: dict[str, str] = {}
        self.ready = threading.Event()
        self.partial = ""

    def write(self, text: str) -> int:
        self.partial += text
        while "\n" in self.partial:
            row, self.partial = self.partial.split("\n", 1)
            match = re.fullmatch(
                r"Synthetic ([a-z-]+) access code \(this process only\): ([\w-]+)", row
            )
            if match:
                self.codes[match[1]] = match[2]
                if set(self.codes) == {
                    "developer",
                    "analyst",
                    "release-owner",
                    "requester",
                    "reviewer",
                }:
                    self.ready.set()
        return len(text)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--wheelhouse", type=Path, required=True)
    args = parser.parse_args()
    evidence = args.evidence.resolve()
    if ROOT / ".demo-tmp" not in evidence.parents:
        parser.error("Use a new evidence directory under .demo-tmp.")
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", args.port))
    evidence.mkdir(exist_ok=False, parents=True)
    startup = FixtureStartup()
    stopped = threading.Event()
    errors: list[str] = []
    archive = str(evidence / "pricing.zip")
    origin = f"http://127.0.0.1:{args.port}"
    wheels = [
        "--artifacts",
        str(args.artifacts.resolve()),
        "--wheelhouse",
        str(args.wheelhouse.resolve()),
    ]

    def run_step(name: str, command: list[str], *, with_codes: bool = False) -> None:
        result = subprocess.run(
            command,
            cwd=ROOT,
            input=json.dumps(startup.codes) if with_codes else "",
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=240,
        )
        output = result.stdout
        for code in startup.codes.values():
            output = output.replace(code, "[redacted]")
        (evidence / f"{name}.log").write_text(output, encoding="utf-8")
        if result.returncode:
            raise RuntimeError(f"{name} exited {result.returncode}")

    def exercise() -> None:
        try:
            if not startup.ready.wait(timeout=30) or stopped.is_set():
                raise RuntimeError("Studio did not finish fixture startup")
            run_step("step1", [sys.executable, "scripts/pricing_quickstart_check.py", *wheels])
            run_step(
                "screen",
                [
                    "node",
                    "studio-ui/tests/pricing-rehearsal.browser.mjs",
                    origin,
                    "--archive",
                    archive,
                ],
                with_codes=True,
            )
            run_step(
                "step7",
                [
                    sys.executable,
                    "scripts/pricing_export_check.py",
                    "--origin",
                    origin,
                    "--archive",
                    archive,
                    *wheels,
                ],
                with_codes=True,
            )
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
            errors.append(str(error))
        finally:
            if not stopped.is_set():
                os.kill(os.getpid(), signal.SIGINT)

    driver = threading.Thread(target=exercise, name="pricing-demo-driver")
    driver.start()
    try:
        with redirect_stdout(startup):
            run_server(args.port, ROOT / "studio-ui/dist", None, demo=True, new_database=True)
    finally:
        stopped.set()
        startup.ready.set()
        driver.join()
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", args.port)) == 0:
            errors.append("The rehearsal port is still open")
    if errors:
        raise SystemExit(", ".join(errors))
    print(f"Seven steps passed. Loopback port {args.port} closed. Evidence in {evidence}.")


if __name__ == "__main__":
    main()
