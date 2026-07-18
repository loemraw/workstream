import json
import os
import subprocess
from pathlib import Path

import pytest

import workstream.config as config_module
from workstream.commands import (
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
        f"printf '%s\\n%s\\n' "
        f'"$WORKSTREAM_EVENT" "$WORKSTREAM_SOURCE_KERNEL" > {environment}\n'
    )
    hook.chmod(0o755)
    config = Config(streams_dir=streams, hooks_dir=hooks)

    run_hook(config, "post-create", "work")

    assert json.loads(output.read_text())["name"] == "work"
    assert environment.read_text().splitlines() == [
        "post-create",
        str((streams / "work" / "kernel").resolve()),
    ]


def test_config_environment_uses_workstream_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    canonical = tmp_path / "workstream.toml"
    monkeypatch.setenv("WORKSTREAM_CONFIG_PATH", str(canonical))

    assert resolve_config_path() == canonical


def test_config_path_uses_default(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    canonical = tmp_path / "workstream" / "config.toml"
    monkeypatch.delenv("WORKSTREAM_CONFIG_PATH", raising=False)
    monkeypatch.setattr(config_module, "DEFAULT_CONFIG_PATH", canonical)
    assert resolve_config_path() == canonical


def test_shell_integration_is_valid_bash():
    script = Path(__file__).parents[1] / "shell-integration.sh"

    subprocess.run(["bash", "-n", script], check=True, env=os.environ)
