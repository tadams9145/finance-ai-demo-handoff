"""The installed runtime package contains every part of the runtime the source tree has."""

from scripts import build_sdk


def test_every_runtime_package_is_built_into_the_installed_runtime():
    runtime = build_sdk.ROOT / "studio_lab"
    staged = {path.relative_to(runtime).as_posix() for path in build_sdk.runtime_packages()}
    in_source = {
        path.parent.relative_to(runtime).as_posix() for path in runtime.rglob("__init__.py")
    }
    assert staged == in_source
    assert {".", "m1_fixtures", "packs"} <= staged
