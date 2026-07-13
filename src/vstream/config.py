"""Configuration and CLI definitions for vstream."""

import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, cast

import tomllib
from tyro.conf import (
    DisallowNone,
    OmitSubcommandPrefixes,
    Positional,
    UseAppendAction,
    arg,
    subcommand,
)
from tyro.constructors import MISSING_NONPROP  # pyright: ignore[reportAny]


DEFAULT_CONFIG_PATH = Path.home() / ".config" / "vstream" / "config.toml"


# =============================================================================
# Source Spec Parsing
# =============================================================================

# Pattern: [name=][path][@refspec]
# Examples: kernel, kernel@v6.13, kernel=~/linux, kernel=~/linux@v6.13
_SOURCE_SPEC_RE = re.compile(
    r"^"
    + r"(?P<name>[a-zA-Z0-9_-]+)"  # name is always required
    + r"(?:=(?P<path>[^@]+))?"  # optional =path
    + r"(?:@(?P<ref>.+))?"  # optional @refspec
    + r"$"
)


@dataclass
class SourceSpec:
    """Parsed source specification."""

    name: str
    repo_path: Path
    refspec: str | None = None

    @staticmethod
    def parse(spec: str, aliases: dict[str, Path]) -> "SourceSpec":
        """Parse a source spec string.

        Formats:
            name            -> alias lookup, HEAD
            name@ref        -> alias lookup, refspec
            name=path       -> explicit path, HEAD
            name=path@ref   -> explicit path, refspec
        """
        m = _SOURCE_SPEC_RE.match(spec)
        if not m:
            print(f"Invalid source spec: '{spec}'", file=sys.stderr)
            print("Format: name[=path][@refspec]", file=sys.stderr)
            print("Examples: kernel, kernel@v6.13, kernel=~/linux@v6.13", file=sys.stderr)
            sys.exit(1)

        name = m.group("name")
        path_str = m.group("path")
        ref = m.group("ref") or None

        if path_str:
            repo_path = Path(path_str).expanduser()
        elif name in aliases:
            repo_path = aliases[name]
        else:
            print(f"Unknown source '{name}'. Not found in config aliases.", file=sys.stderr)
            print(f"Available aliases: {', '.join(aliases) or '(none)'}", file=sys.stderr)
            print(f"Or specify path explicitly: --source {name}=~/path/to/repo", file=sys.stderr)
            sys.exit(1)

        return SourceSpec(name=name, repo_path=repo_path, refspec=ref)


# =============================================================================
# Subcommand Dataclasses
# =============================================================================


def _detect_stream_from_cwd() -> str:
    """Detect current stream name from cwd, or return MISSING."""
    cwd = Path.cwd()
    config_path_str = os.getenv("VSTREAM_CONFIG_PATH")
    config_path = Path(config_path_str) if config_path_str else DEFAULT_CONFIG_PATH
    streams_dir = Path("~/streams").expanduser()
    if config_path.exists():
        with open(config_path, "rb") as f:
            data: dict[str, object] = tomllib.load(f)
        val = data.get("streams_dir")
        if val:
            streams_dir = Path(str(val)).expanduser()
    try:
        rel = cwd.relative_to(streams_dir)
        if rel.parts:
            return rel.parts[0]
    except ValueError:
        pass
    return cast(str, MISSING_NONPROP)


@dataclass
class NewCmd:
    """Create a new stream with git worktrees."""

    name: Positional[str]
    """Name of the stream to create."""

    source: Annotated[list[str], UseAppendAction, arg(aliases=("-s",))] = field(default_factory=list)
    """Source specs: name[=path][@refspec]."""

    branch: Annotated[str | None, DisallowNone, arg(aliases=("-b",))] = None
    """Create new branch with this name for all worktrees."""

    interactive: Annotated[bool, arg(aliases=("-i",))] = False
    """Interactive mode: select sources and refspecs interactively."""

    timeout: Annotated[str | None, DisallowNone, arg(aliases=("-t",))] = None
    """Auto-delete this stream after a duration (e.g. 24h, 90m, 7d, 1h30m)."""

    tmux: bool = False
    """After creating the stream, open/switch to a tmux session for it."""


@dataclass
class AddCmd:
    """Add a source to the current stream."""

    source: Positional[str]
    """Source spec: name[=path][@refspec]."""

    name: Annotated[str, arg(aliases=("-n",))] = field(default_factory=_detect_stream_from_cwd)
    """Stream name. Defaults to current stream (detected from cwd)."""

    branch: Annotated[str | None, DisallowNone, arg(aliases=("-b",))] = None
    """Branch name to create for the worktree."""


@dataclass
class DeleteCmd:
    """Delete a stream and its git worktrees."""

    name: Annotated[str, arg(aliases=("-n",))] = field(default_factory=_detect_stream_from_cwd)
    """Stream name. Defaults to current stream (detected from cwd)."""

    force: Annotated[bool, arg(aliases=("-f",))] = False
    """Force delete even if worktrees have uncommitted changes."""

    yes: Annotated[bool, arg(aliases=("-y",))] = False
    """Skip confirmation prompt."""


@dataclass
class StatusCmd:
    """Show status of a stream."""

    name: Annotated[str, arg(aliases=("-n",))] = field(default_factory=_detect_stream_from_cwd)
    """Stream name. Defaults to current stream (detected from cwd)."""


@dataclass
class AttachCmd:
    """Create or switch to a tmux session for a stream (one window per worktree)."""

    name: Annotated[str, arg(aliases=("-n",))] = field(default_factory=_detect_stream_from_cwd)
    """Stream name. Defaults to current stream (detected from cwd)."""


@dataclass
class ListCmd:
    """List all streams, sorted by most recently modified."""

    pass


@dataclass
class GcCmd:
    """Delete streams whose --timeout has expired."""

    force: Annotated[bool, arg(aliases=("-f",))] = False
    """Force delete even if worktrees have uncommitted changes."""

    dry_run: bool = False
    """List expired streams without deleting them."""


@dataclass
class RegenCmd:
    """Regenerate config files for a stream."""

    name: Annotated[str, arg(aliases=("-n",))] = field(default_factory=_detect_stream_from_cwd)
    """Stream name. Defaults to current stream (detected from cwd)."""


@dataclass
class DirCmd:
    """Print the stream directory path."""

    name: Annotated[str, arg(aliases=("-n",))] = field(default_factory=_detect_stream_from_cwd)
    """Stream name. Defaults to current stream (detected from cwd)."""


@dataclass
class ForkCmd:
    """Fork an existing stream."""

    new_name: Positional[str]
    """Name for the new forked stream."""

    name: Annotated[str, arg(aliases=("-n",))] = field(default_factory=_detect_stream_from_cwd)
    """Source stream to fork from. Defaults to current stream (detected from cwd)."""

    branch: Annotated[str | None, DisallowNone, arg(aliases=("-b",))] = None
    """Create new branch for all worktrees. Without this, worktrees are detached at the source commits."""


@dataclass
class BuildCmd:
    """Build all components in the current stream.

    Runs packages/<source>/build.sh for each source present in the stream.
    The kernel package auto-gathers kernel.config fragments from all packages.
    """

    name: Annotated[str, arg(aliases=("-n",))] = field(default_factory=_detect_stream_from_cwd)
    """Stream name. Defaults to current stream (detected from cwd)."""


@dataclass
class RunCmd:
    """Boot a VM with an optional test-harness package.

    Runs packages/<package>/run.sh which defines the VM shape (CPUs, memory, disks)
    and invokes vng. Trailing positional args become a one-shot command run in
    place of an interactive shell. Use `--` if the command starts with a flag:
    `vstream run -p fstests -- ./check -g auto`.
    """

    package: Annotated[str | None, arg(aliases=("-p",))] = None
    """Package name (e.g., fstests, blktests, fsperf). Omit for a minimal VM."""

    command: Positional[list[str]] = field(default_factory=list)
    """Command to run in the VM. Opens an interactive shell if omitted."""

    name: Annotated[str, arg(aliases=("-n",))] = field(default_factory=_detect_stream_from_cwd)
    """Stream name. Defaults to current stream (detected from cwd)."""


@dataclass
class SshCmd:
    """SSH into a running VM."""

    name: Annotated[str, arg(aliases=("-n",))] = field(default_factory=_detect_stream_from_cwd)
    """Stream name. Defaults to current stream (detected from cwd)."""

    port: Annotated[int, arg(aliases=("-p",))] = 3000
    """SSH port (VSOCK CID) to connect to."""

    root: Annotated[bool, arg(aliases=("-r",))] = False
    """Connect as root."""

    command: Annotated[str | None, DisallowNone] = None
    """Command to run in the VM. Opens interactive shell if omitted."""


# Subcommand union type
Subcommand = (
    Annotated[NewCmd, subcommand("new")]
    | Annotated[AddCmd, subcommand("add")]
    | Annotated[DeleteCmd, subcommand("delete")]
    | Annotated[StatusCmd, subcommand("status")]
    | Annotated[AttachCmd, subcommand("attach")]
    | Annotated[ListCmd, subcommand("list")]
    | Annotated[GcCmd, subcommand("gc")]
    | Annotated[RegenCmd, subcommand("regen")]
    | Annotated[DirCmd, subcommand("dir")]
    | Annotated[ForkCmd, subcommand("fork")]
    | Annotated[BuildCmd, subcommand("build")]
    | Annotated[RunCmd, subcommand("run")]
    | Annotated[SshCmd, subcommand("ssh")]
)


# =============================================================================
# Main Config Dataclass
# =============================================================================


@dataclass
class Config:
    """Loaded configuration (from TOML + CLI)."""

    streams_dir: Path
    packages_dir: Path
    hooks_dir: Path = field(default_factory=lambda: DEFAULT_CONFIG_PATH.parent / "hooks")
    sources: dict[str, Path] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.streams_dir = self.streams_dir.expanduser()
        self.packages_dir = self.packages_dir.expanduser()
        self.hooks_dir = self.hooks_dir.expanduser()


@dataclass
class CLI:
    """Manage development streams (git worktrees + virtme-ng).

    Configuration is loaded from ~/.config/vstream/config.toml (or the path
    specified by VSTREAM_CONFIG_PATH environment variable).
    """

    subcommand: Annotated[Subcommand, OmitSubcommandPrefixes]
    """Subcommand to run."""


# =============================================================================
# Config Loading
# =============================================================================


def load_config() -> Config:
    """Load configuration from TOML file.

    Reads streams_dir, packages_dir, hooks_dir, and [sources] table.
    """
    config_path_str = os.getenv("VSTREAM_CONFIG_PATH")
    config_path = Path(config_path_str) if config_path_str else DEFAULT_CONFIG_PATH

    if not config_path.exists():
        print(f"Config file not found: {config_path}", file=sys.stderr)
        print("Create it or set VSTREAM_CONFIG_PATH.", file=sys.stderr)
        sys.exit(1)

    with open(config_path, "rb") as f:
        data: dict[str, object] = tomllib.load(f)

    streams_dir_val = data.get("streams_dir", "~/streams")
    streams_dir = Path(str(streams_dir_val))
    packages_dir_val = data.get("packages_dir", "~/vstream/packages")
    packages_dir = Path(str(packages_dir_val))

    hooks_dir_val = data.get("hooks_dir")
    if hooks_dir_val:
        hooks_dir = Path(str(hooks_dir_val))
    else:
        hooks_dir = DEFAULT_CONFIG_PATH.parent / "hooks"

    sources: dict[str, Path] = {}
    raw_sources = cast(dict[str, str], data.get("sources", {}))
    for name_key, path_val in raw_sources.items():
        sources[name_key] = Path(path_val).expanduser()

    return Config(
        streams_dir=streams_dir,
        packages_dir=packages_dir,
        hooks_dir=hooks_dir,
        sources=sources,
    )


# =============================================================================
# Convenience Functions
# =============================================================================


def get_stream_dir(config: Config, name: str) -> Path:
    """Get the directory for a stream."""
    return config.streams_dir / name


def get_source_dir(config: Config, stream_name: str, source: str) -> Path:
    """Get the worktree directory for a source in a stream."""
    return get_stream_dir(config, stream_name) / source
