"""Install built artifacts into disposable consumer projects using local caches only."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def command(arguments: list[str], directory: Path, stdin: str | None = None) -> str:
    result = subprocess.run(
        arguments,
        cwd=directory,
        text=True,
        capture_output=True,
        check=False,
        input=stdin,
        timeout=90,
    )
    if result.returncode:
        raise RuntimeError("Offline consumer package verification failed.")
    return result.stdout


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--loopback", help="Optional already-running isolated loopback Studio")
    parser.add_argument(
        "--sdk-version",
        default=tomllib.loads((ROOT / "packages/eva-workflow-sdk/pyproject.toml").read_text())[
            "project"
        ]["version"],
        help="Built SDK version to install; defaults to the current package version",
    )
    parser.add_argument(
        "--reviews",
        action="store_true",
        help="Read a synthetic reviewer code from stdin and rehearse approval through the installed packages",
    )
    args = parser.parse_args()
    if (
        not all(part.isdecimal() for part in args.sdk_version.split("."))
        or len(args.sdk_version.split(".")) != 3
    ):
        parser.error("Use a three-part numeric SDK version.")
    review_code = sys.stdin.readline().strip() if args.reviews else None
    with tempfile.TemporaryDirectory(prefix="eva-sdk-installed-consumers-") as directory:
        consumer = Path(directory)
        env = consumer / "python-env"
        command(
            ["uv", "venv", "--offline", "--python", str(ROOT / ".venv/bin/python"), str(env)],
            consumer,
        )
        python = str(env / "bin/python")
        command(
            [
                "uv",
                "pip",
                "install",
                "--offline",
                "--python",
                python,
                str(ROOT / f"artifacts/sdk/eva_workflow_sdk-{args.sdk_version}-py3-none-any.whl"),
            ],
            consumer,
        )
        shutil.copyfile(
            ROOT / "examples/supplier_review/build_bundle.py", consumer / "build_bundle.py"
        )
        command([python, "-I", "build_bundle.py", "workflow.bundle.json"], consumer)
        python_check = command(
            [
                python,
                "-I",
                "-c",
                """
import importlib.util, json
from pathlib import Path
import eva_workflow_sdk
from eva_workflow_sdk import WorkflowBundle
assert '/python-env/' in eva_workflow_sdk.__file__
assert importlib.util.find_spec('studio_lab') is None
assert importlib.util.find_spec('langgraph') is None
bundle = WorkflowBundle.load(Path('workflow.bundle.json').read_bytes())
assert len(bundle.content.tests) == 4
bundle.content.workflow.id = 'supplier-sdk-consumer'
bundle = WorkflowBundle.build(bundle.content.workflow, bundle.content.operations, bundle.content.tests)
Path('typescript.bundle.json').write_text(bundle.dumps())
print(json.dumps({'version': eva_workflow_sdk.__version__, 'authoring_without_studio': True, 'cases': 4}))
""",
            ],
            consumer,
        )
        shutil.copyfile(
            ROOT / "examples/human_approval/build_bundle.py", consumer / "approval_bundle.py"
        )
        command([python, "-I", "approval_bundle.py", "approval.bundle.json"], consumer)
        report_bundle = json.loads((consumer / "approval.bundle.json").read_text())
        assert report_bundle["content"]["workflow"]["schema_version"] == 3
        (consumer / "package.json").write_text(
            '{"name":"eva-sdk-consumer-check","private":true,"type":"module"}'
        )
        command(
            [
                "npm",
                "install",
                "--offline",
                "--ignore-scripts",
                "--no-audit",
                "--no-fund",
                str(ROOT / f"artifacts/sdk/eva-workflow-client-{args.sdk_version}.tgz"),
            ],
            consumer,
        )
        command(
            [
                "node",
                "--input-type=module",
                "-e",
                "import {Client} from '@eva/workflow-client'; if (typeof Client !== 'function') throw new Error('invalid SDK');",
            ],
            consumer,
        )
        report = {
            "python": json.loads(python_check),
            "typescript": {"installed_tarball": True},
            "setup": "offline caches only",
        }
        if args.loopback:
            command(
                ["uv", "pip", "install", "--offline", "--python", python, "httpx==0.28.1"], consumer
            )
            shutil.copyfile(
                ROOT / "examples/service_durable_consumer.py", consumer / "python-consumer.py"
            )
            report["python_durable"] = json.loads(
                command([python, "-I", "python-consumer.py", args.loopback], consumer)
            )
            shutil.copyfile(
                ROOT / "examples/supplier_review/typescript-consumer.mjs", consumer / "consumer.mjs"
            )
            result = command(
                ["node", "consumer.mjs", args.loopback, str(consumer / "typescript.bundle.json")],
                consumer,
            )
            report["typescript"] = json.loads(result)
            if args.reviews:
                assert review_code
                shutil.copyfile(
                    ROOT / "examples/human_approval/python_consumer.py", consumer / "approval.py"
                )
                report["python_approval"] = json.loads(
                    command(
                        [python, "-I", "approval.py", args.loopback], consumer, review_code + "\n"
                    )
                )
                shutil.copyfile(
                    ROOT / "examples/human_approval/typescript-consumer.mjs",
                    consumer / "approval.mjs",
                )
                report["typescript_approval"] = json.loads(
                    command(["node", "approval.mjs", args.loopback], consumer, review_code + "\n")
                )
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
