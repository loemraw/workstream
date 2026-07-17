import json
import os
import subprocess
from pathlib import Path

import pytest

import workstream.config as config_module
from workstream.commands import (
    LEGACY_REAP_FILE,
    REAP_FILE,
    _find_reap_file,
    context_environment,
    run_hook,
    stream_context,
)
from workstream.config import Config, resolve_config_path


def _git_repo(path: Path) -> None:
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", path], check=True)
    subprocess.run(["git", "-C", path, "config", "user.name", "Test"], check=True)
    subprocess.run(
        ["git", "-C", path, "config", "user.email", "test@example.com"],
        check=True,
    )
    (path / "README").write_text("source\n")
    subprocess.run(["git", "-C", path, "add", "README"], check=True)
    subprocess.run(["git", "-C", path, "commit", "-qm", "initial"], check=True)


def test_context_records_sources_and_renders_shell_environment(tmp_path: Path):
    streams = tmp_path / "streams"
    kernel = streams / "work" / "kernel"
    _git_repo(kernel)
    config = Config(streams_dir=streams, hooks_dir=tmp_path / "hooks")

    context = stream_context(config, "work")
    environment = context_environment(context)

    source = context["sources"]["kernel"]
    assert context["schema_version"] == 1
    assert source["path"] == str(kernel.resolve())
    assert len(source["commit"]) == 40
    assert source["dirty"] is False
    assert environment["WORKSTREAM_NAME"] == "work"
    assert environment["WORKSTREAM_SOURCE_KERNEL"] == str(kernel.resolve())
    assert environment["VSTREAM_NAME"] == environment["WORKSTREAM_NAME"]
    assert (
        environment["VSTREAM_SOURCE_KERNEL"] == environment["WORKSTREAM_SOURCE_KERNEL"]
    )


def test_context_environment_rejects_normalized_source_collision(tmp_path: Path):
    streams = tmp_path / "streams"
    for name in ("foo-bar", "foo_bar"):
        _git_repo(streams / "work" / name)
    config = Config(streams_dir=streams, hooks_dir=tmp_path / "hooks")

    with pytest.raises(ValueError, match="same environment name"):
        _ = context_environment(stream_context(config, "work"))


def test_hook_receives_context_on_stdin_and_environment(tmp_path: Path):
    streams = tmp_path / "streams"
    _git_repo(streams / "work" / "kernel")
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    output = tmp_path / "hook.json"
    environment = tmp_path / "hook.env"
    hook = hooks / "post-create"
    hook.write_text(
        "#!/bin/sh\n"
        f"cat > {output}\n"
        f"printf '%s\\n%s\\n%s\\n%s\\n' "
        f'"$WORKSTREAM_EVENT" "$WORKSTREAM_SOURCE_KERNEL" '
        f'"$VSTREAM_EVENT" "$VSTREAM_SOURCE_KERNEL" > {environment}\n'
    )
    hook.chmod(0o755)
    config = Config(streams_dir=streams, hooks_dir=hooks)

    run_hook(config, "post-create", "work")

    assert json.loads(output.read_text())["name"] == "work"
    assert environment.read_text().splitlines() == [
        "post-create",
        str((streams / "work" / "kernel").resolve()),
        "post-create",
        str((streams / "work" / "kernel").resolve()),
    ]


def test_config_environment_prefers_workstream_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    canonical = tmp_path / "workstream.toml"
    legacy = tmp_path / "vstream.toml"
    monkeypatch.setenv("WORKSTREAM_CONFIG_PATH", str(canonical))
    monkeypatch.setenv("VSTREAM_CONFIG_PATH", str(legacy))

    assert resolve_config_path() == canonical

    monkeypatch.delenv("WORKSTREAM_CONFIG_PATH")
    assert resolve_config_path() == legacy


def test_config_path_prefers_new_default_then_falls_back_to_legacy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    canonical = tmp_path / "workstream" / "config.toml"
    legacy = tmp_path / "vstream" / "config.toml"
    monkeypatch.delenv("WORKSTREAM_CONFIG_PATH", raising=False)
    monkeypatch.delenv("VSTREAM_CONFIG_PATH", raising=False)
    monkeypatch.setattr(config_module, "DEFAULT_CONFIG_PATH", canonical)
    monkeypatch.setattr(config_module, "LEGACY_CONFIG_PATH", legacy)
    legacy.parent.mkdir()
    legacy.write_text("streams_dir = '~/streams'\n")

    assert resolve_config_path() == legacy

    canonical.parent.mkdir()
    canonical.write_text("streams_dir = '~/streams'\n")
    assert resolve_config_path() == canonical


def test_reap_file_prefers_new_marker_and_accepts_legacy(tmp_path: Path):
    legacy = tmp_path / LEGACY_REAP_FILE
    legacy.write_text("1")

    assert _find_reap_file(tmp_path) == legacy

    canonical = tmp_path / REAP_FILE
    canonical.write_text("2")
    assert _find_reap_file(tmp_path) == canonical


def test_legacy_python_package_reexports_commands():
    from vstream.commands import context_environment as legacy_context_environment

    assert legacy_context_environment is context_environment


def test_shell_integration_is_valid_bash():
    script = Path(__file__).parents[1] / "shell-integration.sh"

    subprocess.run(["bash", "-n", script], check=True, env=os.environ)
