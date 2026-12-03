"""Run the scripted adapter on approved projections, with an OS-enforced file boundary."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from studio_lab.m1_fixtures import contracts

from .scorecard import ORACLE

# Leave loader and system-library access intact. User data, the checkout and other
# task temp files are excluded; only the Python runtime and disposable stage reopen.
PROFILE = """
(version 1)
(allow default)
(deny network*)
(deny file-write*)
(deny file-read-data (subpath "/Users") (subpath "/Volumes") (subpath "/private/tmp")
  (subpath "/private/var/folders") (subpath (param "CHECKOUT")))
(allow file-read-data (subpath (param "RUNTIME")) (subpath (param "STAGE")))
"""
EVALUATE = """
import json, sys
sys.path.insert(0, sys.argv[1])
from adapter_modules.contracts import ExtractionInput
from adapter_modules.adapter import scripted_extract
inputs = json.load(sys.stdin)
print(json.dumps([scripted_extract(ExtractionInput.from_wire(row)).to_wire() for row in inputs],
                 sort_keys=True, allow_nan=False))
"""
PROBE = """
import sys
try:
    with open(sys.argv[1], "rb") as file:
        file.read(1)
except PermissionError:
    sys.exit(0)
sys.exit(20)
"""


def evaluate_isolated(
    inputs: list[contracts.ExtractionInput],
) -> list[dict[str, Any]]:
    sandbox = Path("/usr/bin/sandbox-exec")
    if sys.platform != "darwin" or not sandbox.is_file():
        raise RuntimeError("The macOS read-isolated fixture runner is unavailable.")
    # Refuse a missing oracle separately so a missing-file result cannot prove isolation.
    if not ORACLE.is_file():
        raise RuntimeError("The provisional scoring key is missing.")
    runtime = Path(sys.base_prefix).resolve(strict=True)
    interpreter = Path(sys.executable).resolve(strict=True)
    if not interpreter.is_relative_to(runtime) or ORACLE.resolve().is_relative_to(runtime):
        raise RuntimeError("Unsafe fixture runtime or key path.")
    with TemporaryDirectory(prefix="ecolab-m1-gateway-") as temp:
        stage = Path(temp).resolve(strict=True)
        modules = stage / "adapter_modules"
        modules.mkdir()
        for name in ("contracts.py", "adapter.py"):
            shutil.copyfile(Path(contracts.__file__).with_name(name), modules / name)
        command = [
            str(sandbox),
            "-D",
            f"RUNTIME={runtime}",
            "-D",
            f"STAGE={stage}",
            "-D",
            f"CHECKOUT={ORACLE.resolve().parents[3]}",
            "-p",
            PROFILE,
            str(interpreter),
            "-IBS",
            "-c",
        ]
        env = {"PATH": os.defpath, "LC_ALL": "C"}
        subprocess.run(
            [*command, PROBE, str(ORACLE.resolve())],
            cwd=stage,
            env=env,
            check=True,
            capture_output=True,
            text=True,
            timeout=20,
        )
        result = subprocess.run(
            [*command, EVALUATE, str(stage)],
            cwd=stage,
            env=env,
            check=True,
            text=True,
            input=json.dumps([value.to_wire() for value in inputs], allow_nan=False),
            capture_output=True,
            timeout=30,
        )
    payload = json.loads(result.stdout)
    if (
        not isinstance(payload, list)
        or len(payload) != len(inputs)
        or not all(isinstance(row, dict) for row in payload)
    ):
        raise ValueError("Incomplete fixture gateway response.")
    return payload
