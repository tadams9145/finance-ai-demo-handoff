"""Read-only comparison against the source snapshot made before this experiment."""

import hashlib
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
record = json.loads((ROOT / "provenance/original-snapshot.json").read_text())
source = Path(record["source"])
errors = []
for relative, expected in record["files"].items():
    for label, folder in (("original", source), ("copied baseline", ROOT)):
        target = folder / relative
        if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            errors.append(f"{label}: {relative}")
status = subprocess.run(
    ["git", "status", "--porcelain=v1", "--untracked-files=all"],
    cwd=source,
    env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
    check=True,
    capture_output=True,
    text=True,
).stdout
if status != record["git_status"]:
    errors.append("Original Git status differs from the recorded snapshot.")
result = {
    "source": str(source),
    "original_files_checked": len(record["files"]),
    "copied_baseline_files_checked": len(record["files"]),
    "original_git_status_unchanged": status == record["git_status"],
    "differences": errors,
}
print(json.dumps(result, indent=2))
if errors:
    raise SystemExit(1)
