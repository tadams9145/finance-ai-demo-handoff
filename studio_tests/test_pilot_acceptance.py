"""Acceptance evidence must fail closed, without sockets or real child processes."""

import errno
import json
import signal
import subprocess
from copy import deepcopy

import pytest

from scripts import pilot_acceptance as acceptance


def successful_report():
    return {
        "sdk": {
            "passed": True,
            "live_http": "passed",
            "consumers": {
                name: {} for name in ("python_service", "typescript_service", "python_supplier")
            },
        },
        "browser": {"passed": True, "portClosed": True},
        "cleanup": "passed",
        "sdk_exit": 0,
        "browser_exit": 0,
    }


@pytest.mark.parametrize(
    "path,value",
    [
        (("sdk", "live_http"), "not_run"),
        (("sdk", "consumers"), {"python_service": {}}),
        (("browser", "passed"), False),
        (("browser", "portClosed"), False),
        (("cleanup",), "failed"),
        (("sdk_exit",), 1),
        (("browser_exit",), -2),
        (("failure",), "interrupted"),
    ],
)
def test_incomplete_or_interrupted_evidence_cannot_pass(path, value):
    report = successful_report()
    assert acceptance.accepted(report)
    incomplete = deepcopy(report)
    target = incomplete
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    assert not acceptance.accepted(incomplete)


def test_code_bearing_or_invalid_child_output_is_withheld():
    secret = "synthetic-test-only-secret"
    for output in (json.dumps({"code": secret}), "not JSON", "[]"):
        with pytest.raises(acceptance.AcceptanceFailed) as error:
            acceptance.safe_json(output, {"author": secret})
        assert secret not in str(error.value)
        assert output not in str(error.value)


@pytest.mark.parametrize("forced", [False, True])
def test_cleanup_signals_only_owned_handle_and_reports_forcing(forced):
    class Owned:
        def __init__(self):
            self.calls = []

        def poll(self):
            return None

        def send_signal(self, sig):
            self.calls.append(("signal", sig))

        def wait(self, timeout):
            self.calls.append(("wait", timeout))
            if forced and timeout == 60:
                raise subprocess.TimeoutExpired("synthetic", timeout)

        def kill(self):
            self.calls.append(("kill",))

    owned = Owned()
    assert acceptance.stop_owned(owned) is not forced
    assert owned.calls[0] == ("signal", signal.SIGINT)
    assert (("kill",) in owned.calls) is forced


@pytest.mark.parametrize("result", [0, errno.EPERM, errno.ECONNREFUSED])
def test_occupied_and_blocked_ports_are_not_treated_as_free(monkeypatch, result):
    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def settimeout(self, timeout):
            pass

        def connect_ex(self, address):
            assert address == ("127.0.0.1", 8810)
            return result

    monkeypatch.setattr(acceptance.socket, "socket", lambda *_: Connection())
    if result == errno.ECONNREFUSED:
        acceptance.port_closed(8810)
    else:
        with pytest.raises(acceptance.AcceptanceFailed):
            acceptance.port_closed(8810)


def test_child_cleanup_failure_still_stops_server(monkeypatch, tmp_path):
    server = object()
    stopped = []

    class Child:
        def communicate(self, *args, **kwargs):
            raise acceptance.AcceptanceFailed("synthetic_child_failure")

    child = Child()

    def stop(process):
        stopped.append(process)
        if process is child:
            raise OSError("synthetic_cleanup_failure")
        return True

    monkeypatch.setattr(acceptance, "port_closed", lambda _: None)
    monkeypatch.setattr(acceptance, "start_server", lambda *_: server)
    monkeypatch.setattr(acceptance, "await_codes", lambda _: {"author": "a", "reviewer": "r"})
    monkeypatch.setattr(acceptance.subprocess, "Popen", lambda *_, **__: child)
    monkeypatch.setattr(acceptance, "stop_owned", stop)
    report = {"cleanup": "no_process_started"}
    with pytest.raises(acceptance.AcceptanceFailed, match="synthetic_child_failure"):
        acceptance.execute(report, tmp_path, 8810, acceptance.CHROME)
    assert stopped == [child, server]
    assert report["cleanup"] == "failed"
