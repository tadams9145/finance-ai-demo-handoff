import json
import os
import signal
from pathlib import Path

import pytest

from scripts import frontend_audit


def test_auditor_rejects_unpinned_source(tmp_path):
    upstream = tmp_path / "audit_project.py"
    upstream.write_text("raise AssertionError('unpinned source executed')\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Expected [0-9a-f]{64}"):
        frontend_audit.load_auditor(upstream)


@pytest.mark.parametrize("symlink", [False, True])
def test_auditor_refuses_existing_output(tmp_path, capsys, symlink):
    prior = tmp_path / "prior.json"
    prior.write_bytes(b"historical evidence\n")
    output = prior
    if symlink:
        output = tmp_path / "dangling.json"
        output.symlink_to(tmp_path / "missing.json")

    with pytest.raises(SystemExit) as error:
        frontend_audit.main(
            [
                str(tmp_path),
                "--mode",
                "strict",
                "--output",
                str(output),
                "--upstream",
                str(tmp_path / "missing-audit.py"),
            ]
        )

    assert error.value.code == 2
    assert "Audit report path already exists" in capsys.readouterr().err
    assert prior.read_bytes() == b"historical evidence\n"
    if symlink:
        assert output.is_symlink() and not output.exists()


@pytest.mark.parametrize(
    "prefix",
    [
        'const quotient = "12" / 2;',
        'const route = `#/${view}${kind && id ? `/${kind}/${encodeURIComponent(id)}` : ""}`;',
    ],
)
def test_strict_audit_advances_past_slash_and_preserves_rules(tmp_path, capsys, prefix):
    explicit_upstream = os.getenv("EVA_FRONTEND_AUDIT_UPSTREAM")
    upstream = Path(explicit_upstream) if explicit_upstream else frontend_audit.UPSTREAM_PATH
    if not explicit_upstream and not upstream.is_file():
        pytest.skip("Set EVA_FRONTEND_AUDIT_UPSTREAM to the pinned local audit_project.py")

    config = tmp_path / "premium-ui.json"
    config.write_text(
        json.dumps({"sourceRoots": ["src"], "ownership": {"Select/Listbox": "authored"}}),
        encoding="utf-8",
    )
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    (source_dir / "App.tsx").write_text(
        prefix + "\n"
        'const regex = /<button type="button">/;\n'
        "export const panel = (\n"
        "  <form>\n"
        '    <button type="button">Missing action</button>\n'
        "    <button onClick={act}>Has action</button>\n"
        "    <textarea />\n"
        "    <select />\n"
        "  </form>\n"
        ");\n",
        encoding="utf-8",
    )

    def timeout(signum, frame):
        raise TimeoutError("JSX audit stalled at a slash")

    previous_handler = signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, 5)
    try:
        status = frontend_audit.main(
            [
                str(tmp_path),
                "--mode",
                "strict",
                "--config",
                str(config),
                "--upstream",
                str(upstream),
            ]
        )
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)

    assert status == 1
    assert not (tmp_path / "premium-audit.json").exists()
    report = json.loads(capsys.readouterr().out)
    assert [(item["ruleId"], item["file"], item["line"]) for item in report["findings"]] == [
        ("affordance.actionless-button", "src/App.tsx", 5),
        ("form.novalidate-missing", "src/App.tsx", 4),
        ("form.textarea-resize-missing", "src/App.tsx", 7),
        ("ownership.native-select-conflict", "src/App.tsx", 8),
    ]
