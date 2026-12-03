"""The development host reserves its port before changing persistent state."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest


@pytest.mark.parametrize("occupied", [True, False])
def test_host_reserves_port_before_adoption(
    monkeypatch: pytest.MonkeyPatch, occupied: bool
) -> None:
    source = Path(__file__).resolve().parents[1] / "apps/finance-review-desk/project/serve.py"
    spec = importlib.util.spec_from_file_location("finance_host_order", source)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    calls: list[str] = []

    class Server:
        def __init__(self, address: Any, handler: Any, *, bind_and_activate: bool) -> None:
            assert address == ("127.0.0.1", 8844)
            assert not bind_and_activate

        def __enter__(self) -> "Server":
            return self

        def __exit__(self, *args: Any) -> None:
            calls.append("close")

        def server_bind(self) -> None:
            calls.append("bind")
            if occupied:
                raise OSError("occupied")

        def server_activate(self) -> None:
            calls.append("listen")

        def serve_forever(self) -> None:
            calls.append("serve")
            raise KeyboardInterrupt

    class Lifespan:
        def __init__(self, app: Any) -> None:
            assert app == "app"

        def __enter__(self) -> None:
            calls.append("startup")

        def __exit__(self, *args: Any) -> None:
            calls.append("shutdown")

    def load(*args: Any, **kwargs: Any) -> str:
        assert kwargs == {"adopt_release": True, "acknowledge_behavior_change": True}
        calls.append("adopt")
        return "app"

    monkeypatch.setattr(module, "ThreadingHTTPServer", Server)
    monkeypatch.setattr(module, "TestClient", Lifespan)
    monkeypatch.setattr(module, "load_application", load)
    monkeypatch.setattr(module, "os", SimpleNamespace(environ={}))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(source),
            "--studio-origin",
            "http://127.0.0.1:8843",
            "--database",
            "unused.sqlite",
            "--adopt-release",
            "--acknowledge-behavior-change",
        ],
    )
    if occupied:
        with pytest.raises(OSError, match="occupied"):
            module.main()
        assert calls == ["bind", "close"]
    else:
        module.main()
        assert calls == ["bind", "adopt", "startup", "listen", "serve", "shutdown", "close"]


def test_load_executes_verified_source_instead_of_cached_bytecode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os
    import py_compile

    source = Path(__file__).resolve().parents[1] / "apps/finance-review-desk/project/serve.py"
    spec = importlib.util.spec_from_file_location("finance_host_cache", source)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    generated = tmp_path / "generated"
    generated.mkdir()
    workflow = generated / "workflow.py"
    workflow.write_text('bind = "BAD"\n')
    timestamp = 1700000000
    os.utime(workflow, (timestamp, timestamp))
    py_compile.compile(str(workflow), doraise=True)
    verified = 'bind = "OK!"\n'
    workflow.write_text(verified)
    os.utime(workflow, (timestamp, timestamp))
    cache = Path(importlib.util.cache_from_source(str(workflow)))
    original_cache = cache.read_bytes()
    (generated / "release.contract.json").write_text("{}")
    (tmp_path / "queue.json").write_text("[]")
    contract = object()
    app = SimpleNamespace(mount=lambda *args, **kwargs: None)

    def create(**kwargs: Any) -> Any:
        assert kwargs["bind_workflow"] == "OK!"
        assert kwargs["release_contract"] is contract
        return app

    monkeypatch.setattr(module, "ReleaseContract", SimpleNamespace(load=lambda _: contract))
    monkeypatch.setattr(module, "generate_client", lambda *args: verified)
    monkeypatch.setattr(module, "create_app", create)
    monkeypatch.setattr(module, "StaticFiles", lambda **kwargs: None)
    try:
        assert (
            module.load_application(
                tmp_path, generated, tmp_path / "unused.sqlite", "http://127.0.0.1:8843"
            )
            is app
        )
        assert cache.read_bytes() == original_cache
    finally:
        sys.modules.pop("finance_generated_workflow", None)
