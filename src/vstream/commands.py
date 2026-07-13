"""Command implementations for vstream CLI."""

import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

from .config import (
    AddCmd,
    AttachCmd,
    BuildCmd,
    Config,
    DeleteCmd,
    DirCmd,
    ForkCmd,
    GcCmd,
    NewCmd,
    RegenCmd,
    RunCmd,
    SourceSpec,
    SshCmd,
    StatusCmd,
    get_source_dir,
    get_stream_dir,
)

# =============================================================================
# Helpers
# =============================================================================


def get_current_stream(config: Config) -> str | None:
    """Detect current stream from cwd."""
    cwd = Path.cwd()
    try:
        rel = cwd.relative_to(config.streams_dir)
        return rel.parts[0] if rel.parts else None
    except ValueError:
        return None


def list_sources_in_stream(config: Config, stream_name: str) -> list[str]:
    """List source directories present in a stream."""
    stream_dir = get_stream_dir(config, stream_name)
    sources: list[str] = []
    if not stream_dir.exists():
        return sources
    for entry in sorted(stream_dir.iterdir()):
        # A source directory is a git worktree (has .git file or directory)
        if entry.is_dir() and (entry / ".git").exists():
            sources.append(entry.name)
    return sources


def run_hook(config: Config, hook_name: str, args: list[str]) -> None:
    """Run a hook executable if it exists.

    Prints a warning on non-zero exit, does not abort.
    """
    hook = config.hooks_dir / hook_name
    if not hook.exists():
        return
    if not os.access(hook, os.X_OK):
        print(f"Warning: hook '{hook}' is not executable, skipping", file=sys.stderr)
        return

    result = subprocess.run([str(hook), *args])
    if result.returncode != 0:
        print(
            f"Warning: hook '{hook_name}' exited with code {result.returncode}",
            file=sys.stderr,
        )


def regenerate_configs(config: Config, stream_name: str) -> None:
    """Run post-create hook to regenerate per-stream config files.

    All config generation (e.g., fast-fstests.toml) is handled by hooks,
    not by vstream core. This keeps vstream tool-agnostic.
    """
    stream_dir = get_stream_dir(config, stream_name)
    sources = list_sources_in_stream(config, stream_name)

    if not sources:
        print(f"No sources found in stream '{stream_name}'", file=sys.stderr)
        sys.exit(1)

    run_hook(config, "post-create", [str(stream_dir), stream_name, *sources])


# =============================================================================
# Worktree Operations
# =============================================================================


def create_worktree(
    repo: Path,
    worktree_dir: Path,
    branch: str | None,
    refspec: str | None = None,
) -> bool:
    """Create a git worktree.

    Args:
        repo: Path to the source git repository
        worktree_dir: Where to create the worktree
        branch: Branch name (creates new branch if specified)
        refspec: Git ref to base on (tag, branch, commit SHA)

    Returns:
        True if successful, False otherwise
    """
    if not repo.exists():
        print(f"Repository not found: {repo}", file=sys.stderr)
        return False

    if worktree_dir.exists():
        print(f"Worktree already exists: {worktree_dir}")
        return True

    cmd = ["git", "-C", str(repo), "worktree", "add"]

    if branch:
        cmd.extend(["-b", branch, str(worktree_dir)])
        if refspec:
            cmd.append(refspec)
    else:
        cmd.append("--detach")
        cmd.append(str(worktree_dir))
        if refspec:
            cmd.append(refspec)

    print(f"Creating worktree: {worktree_dir}")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print(f"Failed to create worktree: {result.stderr}", file=sys.stderr)
        return False

    print(f"Created: {worktree_dir}")
    return True


def remove_worktree(repo: Path, worktree_dir: Path, force: bool = False) -> bool:
    """Remove a git worktree.

    Returns True if successful or worktree doesn't exist.
    """
    if not worktree_dir.exists():
        return True

    cmd = ["git", "-C", str(repo), "worktree", "remove"]
    if force:
        cmd.append("--force")
    cmd.append(str(worktree_dir))

    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print(f"Failed to remove worktree: {result.stderr}", file=sys.stderr)
        return False

    print(f"Removed worktree: {worktree_dir}")
    return True


def find_worktree_repo(worktree_dir: Path) -> Path | None:
    """Find the main repository for a worktree by reading its .git file."""
    git_path = worktree_dir / ".git"
    if not git_path.exists():
        return None

    if git_path.is_dir():
        # It's a regular repo, not a worktree
        return worktree_dir

    # .git is a file containing "gitdir: /path/to/.git/worktrees/<name>"
    content = git_path.read_text().strip()
    if not content.startswith("gitdir:"):
        return None

    gitdir = Path(content.split(":", 1)[1].strip())
    # Walk up from .git/worktrees/<name> to .git, then parent is the repo
    if "worktrees" in gitdir.parts:
        idx = gitdir.parts.index("worktrees")
        repo_git_dir = Path(*gitdir.parts[:idx])
        return repo_git_dir.parent

    return None


# =============================================================================
# Interactive Mode
# =============================================================================


def get_git_refs(repo_path: Path) -> list[str]:
    """Get all branches and tags from a git repository."""
    result = subprocess.run(
        [
            "git",
            "-C",
            str(repo_path),
            "for-each-ref",
            "refs/heads",
            "refs/tags",
            "refs/remotes/origin",
            "--sort=-creatordate",
            "--format=%(refname:short)",
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return []
    return [ref.strip() for ref in result.stdout.strip().split("\n") if ref.strip()]


def run_interactive_setup(
    config: Config,
) -> tuple[list[SourceSpec], str | None]:
    """Interactive source and branch selection.

    Returns:
        Tuple of (source_specs, branch_name)
    """
    try:
        from simple_term_menu import TerminalMenu  # pyright: ignore[reportMissingImports,reportUnknownVariableType]
        from iterfzf import iterfzf  # pyright: ignore[reportMissingImports,reportUnknownVariableType]
    except ImportError:
        print(
            "Interactive mode requires optional dependencies.",
            file=sys.stderr,
        )
        print("Install them: pip install 'vstream[interactive]'", file=sys.stderr)
        sys.exit(1)

    if not config.sources:
        print("No source aliases configured. Add [sources] to config.toml.", file=sys.stderr)
        sys.exit(1)

    source_names = list(config.sources.keys())
    print("Stream Setup")
    print("=" * 40)

    # Step 1: Multi-select sources
    menu = TerminalMenu(  # pyright: ignore[reportUnknownVariableType]
        source_names,
        title="Select sources (Space to toggle, Enter to confirm):",
        multi_select=True,
        show_multi_select_hint=True,
        preselected_entries=[0],
    )
    selected_indices: tuple[int, ...] = menu.show()  # pyright: ignore[reportUnknownMemberType,reportUnknownVariableType]

    if not selected_indices:
        selected_indices = (0,)
    if isinstance(selected_indices, int):
        selected_indices = (selected_indices,)

    # Step 2: For each selected source, fuzzy-select refspec
    specs: list[SourceSpec] = []
    for idx in selected_indices:  # pyright: ignore[reportUnknownVariableType]
        source = source_names[idx]
        repo = config.sources[source]

        print(f"\nSelect {source} refspec (or press Esc for HEAD):")
        refs = get_git_refs(repo)

        refspec: str | None = None
        if refs:
            refs_with_head = ["HEAD (detached)"] + refs
            selected: str | None = iterfzf(refs_with_head, prompt=f"{source}> ")  # pyright: ignore[reportUnknownVariableType]
            if selected and selected != "HEAD (detached)":
                refspec = selected  # pyright: ignore[reportUnknownVariableType]

        specs.append(SourceSpec(name=source, repo_path=repo, refspec=refspec))  # pyright: ignore[reportUnknownArgumentType]

    # Step 3: Optionally create a new branch
    branch = input("\nCreate new branch for all worktrees (empty for none): ").strip() or None

    return specs, branch


# =============================================================================
# Time Formatting
# =============================================================================


def format_relative_time(dt: datetime) -> str:
    """Format datetime as relative time (e.g., '2 days ago')."""
    now = datetime.now()
    delta = now - dt

    if delta.days == 0:
        if delta.seconds < 60:
            return "just now"
        elif delta.seconds < 3600:
            mins = delta.seconds // 60
            return f"{mins}m ago"
        else:
            hours = delta.seconds // 3600
            return f"{hours}h ago"
    elif delta.days == 1:
        return "yesterday"
    elif delta.days < 7:
        return f"{delta.days}d ago"
    elif delta.days < 30:
        weeks = delta.days // 7
        return f"{weeks}w ago"
    else:
        return dt.strftime("%Y-%m-%d")


# =============================================================================
# Stream Expiry (--timeout)
# =============================================================================

REAP_FILE = ".vstream-reap-at"  # inside a stream dir; holds epoch seconds

_DURATION_RE = re.compile(r"(\d+)\s*([dhms])", re.IGNORECASE)


def parse_duration(s: str) -> int:
    """Parse a duration like '24h', '90m', '7d', '1h30m' into seconds."""
    units = {"d": 86400, "h": 3600, "m": 60, "s": 1}
    matches = _DURATION_RE.findall(s.strip())
    if not matches:
        print(f"Invalid duration: '{s}'. Use forms like 24h, 90m, 7d, 1h30m.", file=sys.stderr)
        sys.exit(1)
    return sum(int(n) * units[u.lower()] for n, u in matches)


def format_duration(seconds: int) -> str:
    """Render seconds as a compact string like '1d 2h' or '45m'."""
    parts: list[str] = []
    for unit, size in (("d", 86400), ("h", 3600), ("m", 60)):
        if seconds >= size:
            parts.append(f"{seconds // size}{unit}")
            seconds %= size
    return " ".join(parts) or f"{seconds}s"


def _reap_unit(stream_name: str) -> str:
    return "vstream-reap-" + re.sub(r"[^A-Za-z0-9_.-]", "_", stream_name)


def schedule_reap(config: Config, stream_name: str, seconds: int) -> None:
    """Record an expiry and schedule a systemd transient timer to delete the stream."""
    stream_dir = get_stream_dir(config, stream_name)
    expiry = datetime.now() + timedelta(seconds=seconds)
    _ = (stream_dir / REAP_FILE).write_text(str(int(expiry.timestamp())))

    vstream_bin = shutil.which("vstream") or sys.argv[0]
    unit = _reap_unit(stream_name)
    result = subprocess.run(
        [
            "systemd-run", "--user", f"--on-active={seconds}s", f"--unit={unit}",
            f"--description=Auto-delete vstream '{stream_name}'",
            vstream_bin, "delete", "-n", stream_name, "-y", "-f",
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        print(f"Auto-delete scheduled in {format_duration(seconds)} (timer: {unit}.timer)")
    else:
        print(
            f"Warning: could not schedule reap timer ({result.stderr.strip()}); "
            "expiry recorded, run 'vstream gc' to reap.",
            file=sys.stderr,
        )


def cancel_reap(stream_name: str) -> None:
    """Best-effort stop of a scheduled reap timer."""
    _ = subprocess.run(
        ["systemctl", "--user", "stop", f"{_reap_unit(stream_name)}.timer"],
        capture_output=True,
        text=True,
    )


# =============================================================================
# Commands
# =============================================================================


def cmd_new(config: Config, cmd: NewCmd) -> None:
    """Create a new stream with git worktrees."""
    branch = cmd.branch

    if cmd.interactive:
        specs, branch = run_interactive_setup(config)
    else:
        if not cmd.source:
            print("No sources specified. Use --source to add sources.", file=sys.stderr)
            print("Examples:", file=sys.stderr)
            print("  vstream new myfix --source kernel", file=sys.stderr)
            print("  vstream new myfix --source kernel@v6.13 --source fstests", file=sys.stderr)
            print("  vstream new myfix --source mykernel=~/linux@v6.13", file=sys.stderr)
            sys.exit(1)

        specs = [SourceSpec.parse(s, config.sources) for s in cmd.source]

    stream_dir = get_stream_dir(config, cmd.name)

    if stream_dir.exists():
        print(f"Stream already exists: {stream_dir}", file=sys.stderr)
        sys.exit(1)

    # Create stream directory
    stream_dir.mkdir(parents=True)
    print(f"Created stream: {stream_dir}")

    # Create worktrees
    for spec in specs:
        worktree_dir = stream_dir / spec.name
        if not create_worktree(spec.repo_path, worktree_dir, branch, spec.refspec):
            print(f"Warning: Failed to create {spec.name} worktree", file=sys.stderr)

    # Generate config files and run hooks
    regenerate_configs(config, cmd.name)

    # Optional auto-delete after a timeout
    if cmd.timeout:
        schedule_reap(config, cmd.name, parse_duration(cmd.timeout))

    # Optional: open a tmux session for the new stream
    if cmd.tmux:
        attach_stream(config, cmd.name)


def cmd_add(config: Config, cmd: AddCmd) -> None:
    """Add a source to a stream."""
    spec = SourceSpec.parse(cmd.source, config.sources)

    worktree_dir = get_source_dir(config, cmd.name, spec.name)
    if not create_worktree(spec.repo_path, worktree_dir, cmd.branch, spec.refspec):
        sys.exit(1)

    # Re-run hooks so generated configs pick up the new source
    sources = list_sources_in_stream(config, cmd.name)
    stream_dir = get_stream_dir(config, cmd.name)
    run_hook(config, "post-create", [str(stream_dir), cmd.name, *sources])


def cmd_delete(config: Config, cmd: DeleteCmd) -> None:
    """Delete a stream and its git worktrees."""
    stream_dir = get_stream_dir(config, cmd.name)

    if not stream_dir.exists():
        print(f"Stream not found: {cmd.name}", file=sys.stderr)
        sys.exit(1)

    sources = list_sources_in_stream(config, cmd.name)

    # Confirmation prompt
    if not cmd.yes:
        print(f"This will delete stream '{cmd.name}' with sources: {', '.join(sources) or '(none)'}")
        response = input("Are you sure? [y/N] ").strip().lower()
        if response != "y":
            print("Aborted")
            return

    # Run post-delete hook before teardown
    run_hook(config, "post-delete", [str(stream_dir), cmd.name])

    # Remove worktrees
    all_removed = True
    for source in sources:
        worktree_dir = get_source_dir(config, cmd.name, source)
        repo = find_worktree_repo(worktree_dir)
        if repo is None:
            print(f"Warning: could not find repo for {source}, removing directory", file=sys.stderr)
            continue
        if not remove_worktree(repo, worktree_dir, cmd.force):
            all_removed = False

    if not all_removed and not cmd.force:
        print(
            "Some worktrees could not be removed. Use --force to force delete.",
            file=sys.stderr,
        )
        sys.exit(1)

    # Remove stream directory
    shutil.rmtree(stream_dir)
    cancel_reap(cmd.name)
    print(f"Deleted stream: {cmd.name}")


def cmd_status(config: Config, cmd: StatusCmd) -> None:
    """Show status of a stream."""
    stream_dir = get_stream_dir(config, cmd.name)
    if not stream_dir.exists():
        print(f"Stream not found: {cmd.name}", file=sys.stderr)
        sys.exit(1)

    print(f"Stream: {cmd.name}")
    print(f"Directory: {stream_dir}")
    print()

    sources = list_sources_in_stream(config, cmd.name)
    if sources:
        print("Sources:")
        for source in sources:
            source_dir = get_source_dir(config, cmd.name, source)
            result = subprocess.run(
                ["git", "-C", str(source_dir), "describe", "--always", "--dirty"],
                capture_output=True,
                text=True,
            )
            ref = result.stdout.strip() if result.returncode == 0 else "unknown"

            # Also get branch name
            branch_result = subprocess.run(
                ["git", "-C", str(source_dir), "branch", "--show-current"],
                capture_output=True,
                text=True,
            )
            branch = branch_result.stdout.strip()

            # Check for matching package
            package_dir = config.packages_dir / source
            has_build = (package_dir / "build.sh").exists()
            has_run = (package_dir / "run.sh").exists()
            package_info = ""
            if has_build or has_run:
                parts = []
                if has_build:
                    parts.append("build")
                if has_run:
                    parts.append("run")
                package_info = f" [package: {'+'.join(parts)}]"

            if branch:
                print(f"  {source}: {branch} ({ref}){package_info}")
            else:
                print(f"  {source}: {ref} (detached){package_info}")
    else:
        print("No sources found")

    print()
    ff_toml = stream_dir / "fast-fstests.toml"
    if ff_toml.exists():
        print(f"fast-fstests.toml: present")


def cmd_list(config: Config) -> None:
    """List all streams."""
    if not config.streams_dir.exists():
        print(f"Streams directory not found: {config.streams_dir}")
        return

    streams = sorted(
        (d for d in config.streams_dir.iterdir() if d.is_dir()),
        key=lambda d: d.stat().st_mtime,
        reverse=True,
    )

    if not streams:
        print("No streams found")
        return

    current = get_current_stream(config)

    for stream_dir in streams:
        name = stream_dir.name
        sources = list_sources_in_stream(config, name)
        sources_str = ", ".join(sources) if sources else "(empty)"
        marker = "*" if name == current else " "
        mtime = datetime.fromtimestamp(stream_dir.stat().st_mtime)
        time_str = format_relative_time(mtime)
        ttl = ""
        reap_file = stream_dir / REAP_FILE
        if reap_file.exists():
            try:
                rem = int(float(reap_file.read_text().strip()) - datetime.now().timestamp())
                ttl = f" [reaps in {format_duration(rem)}]" if rem > 0 else " [expired]"
            except ValueError:
                pass
        print(f"{marker} {name}: {sources_str} ({time_str}){ttl}")


def cmd_gc(config: Config, cmd: GcCmd) -> None:
    """Delete streams whose recorded expiry has passed."""
    if not config.streams_dir.exists():
        return
    now = datetime.now().timestamp()
    reaped = 0
    for stream_dir in sorted(config.streams_dir.iterdir()):
        reap_file = stream_dir / REAP_FILE
        if not stream_dir.is_dir() or not reap_file.exists():
            continue
        try:
            expiry = float(reap_file.read_text().strip())
        except ValueError:
            continue
        if now < expiry:
            continue
        name = stream_dir.name
        if cmd.dry_run:
            print(f"would reap (expired): {name}")
            continue
        print(f"Reaping expired stream: {name}")
        cmd_delete(config, DeleteCmd(name=name, force=cmd.force, yes=True))
        reaped += 1
    if not cmd.dry_run and reaped == 0:
        print("Nothing to reap.")


def cmd_regen(config: Config, cmd: RegenCmd) -> None:
    """Regenerate config files for a stream."""
    regenerate_configs(config, cmd.name)


def cmd_dir(config: Config, cmd: DirCmd) -> None:
    """Print the stream directory path."""
    stream_dir = get_stream_dir(config, cmd.name)
    if not stream_dir.exists():
        print(f"Stream not found: {cmd.name}", file=sys.stderr)
        sys.exit(1)
    print(stream_dir)


def cmd_fork(config: Config, cmd: ForkCmd) -> None:
    """Fork an existing stream."""
    src_dir = get_stream_dir(config, cmd.name)
    dst_dir = get_stream_dir(config, cmd.new_name)

    if not src_dir.exists():
        print(f"Source stream not found: {cmd.name}", file=sys.stderr)
        sys.exit(1)

    if dst_dir.exists():
        print(f"Stream already exists: {cmd.new_name}", file=sys.stderr)
        sys.exit(1)

    sources = list_sources_in_stream(config, cmd.name)
    if not sources:
        print(f"No sources found in stream '{cmd.name}'", file=sys.stderr)
        sys.exit(1)

    # Create destination stream directory
    dst_dir.mkdir(parents=True)
    print(f"Forking stream '{cmd.name}' -> '{cmd.new_name}'")

    # Create new worktrees at the same commits as the source stream
    for source in sources:
        src_worktree = get_source_dir(config, cmd.name, source)
        dst_worktree = get_source_dir(config, cmd.new_name, source)

        # Get the current commit of the source worktree
        result = subprocess.run(
            ["git", "-C", str(src_worktree), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            print(f"Warning: Failed to get HEAD for {source}", file=sys.stderr)
            continue

        commit = result.stdout.strip()

        # Find the main repo for this worktree
        repo = find_worktree_repo(src_worktree)
        if repo is None:
            print(f"Warning: Could not find repo for {source}", file=sys.stderr)
            continue

        if not create_worktree(repo, dst_worktree, cmd.branch, commit):
            print(f"Warning: Failed to create {source} worktree", file=sys.stderr)

    # Copy non-worktree files (e.g., fast-fstests.toml) with path rewriting
    for entry in src_dir.iterdir():
        if entry.is_dir() and (entry / ".git").exists():
            continue  # Skip worktrees (already created above)
        if entry.name.startswith("."):
            continue  # Skip hidden dirs like .disks
        dst_entry = dst_dir / entry.name
        if dst_entry.exists():
            continue
        if entry.is_file():
            content = entry.read_text()
            content = content.replace(str(src_dir), str(dst_dir))
            _ = dst_entry.write_text(content)
            print(f"Copied: {entry.name}")

    # Run post-create hook
    run_hook(config, "post-create", [str(dst_dir), cmd.new_name, *sources])


def attach_stream(config: Config, name: str) -> None:
    """Create-or-switch a tmux session for a stream, one window per worktree.

    Idempotent: if the session exists, ensures a window per worktree and switches
    to it. Uses `switch-client` when already inside tmux, else `attach`.
    """
    if shutil.which("tmux") is None:
        print("tmux not found in PATH", file=sys.stderr)
        return
    stream_dir = get_stream_dir(config, name)
    if not stream_dir.exists():
        print(f"Stream not found: {name}", file=sys.stderr)
        sys.exit(1)

    sources = list_sources_in_stream(config, name)
    sources.sort(key=lambda s: (s != "kernel", s))  # kernel window first

    def tmux(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["tmux", *args], capture_output=True, text=True)

    if tmux("has-session", "-t", f"={name}").returncode != 0:
        first = sources[0] if sources else None
        first_dir = str(stream_dir / first) if first else str(stream_dir)
        tmux("new-session", "-d", "-s", name, "-n", first or "sh", "-c", first_dir)

    existing = tmux("list-windows", "-t", f"={name}", "-F", "#{window_name}").stdout.split()
    for src in sources:
        if src not in existing:
            tmux("new-window", "-t", name, "-n", src, "-c", str(stream_dir / src))

    if os.environ.get("TMUX"):
        tmux("switch-client", "-t", name)
    else:
        subprocess.run(["tmux", "attach", "-t", name])
    print(f"tmux session: {name}")


def cmd_attach(config: Config, cmd: AttachCmd) -> None:
    """Create or switch to a tmux session for a stream."""
    attach_stream(config, cmd.name)


def cmd_build(config: Config, cmd: BuildCmd) -> None:
    """Build all components in the stream by running matching package build scripts."""
    stream_dir = get_stream_dir(config, cmd.name)
    if not stream_dir.exists():
        print(f"Stream not found: {cmd.name}", file=sys.stderr)
        sys.exit(1)

    sources = list_sources_in_stream(config, cmd.name)
    if not sources:
        print(f"No sources found in stream '{cmd.name}'", file=sys.stderr)
        sys.exit(1)

    kernel_dir = stream_dir / "kernel"

    # Build environment passed to all build scripts
    env = {
        **os.environ,
        "STREAM_DIR": str(stream_dir),
        "STREAM_NAME": cmd.name,
        "KERNEL_DIR": str(kernel_dir),
        "PACKAGES_DIR": str(config.packages_dir),
        "STREAM_SOURCES": " ".join(sources),
    }

    # Run build.sh for each source that has a matching package
    built_any = False
    for source in sources:
        build_script = config.packages_dir / source / "build.sh"
        if not build_script.exists():
            print(f"No build package for '{source}', skipping")
            continue

        print(f"Building {source}...")
        result = subprocess.run(
            ["bash", str(build_script)],
            env=env,
            cwd=str(stream_dir / source),
        )
        if result.returncode != 0:
            print(f"Build failed for '{source}' (exit code {result.returncode})", file=sys.stderr)
            sys.exit(1)
        built_any = True

    if not built_any:
        print("No matching build packages found for any source", file=sys.stderr)
        sys.exit(1)

    print("Build complete")


def cmd_run(config: Config, cmd: RunCmd) -> None:
    """Boot a VM using a package's run.sh script."""
    stream_dir = get_stream_dir(config, cmd.name)
    if not stream_dir.exists():
        print(f"Stream not found: {cmd.name}", file=sys.stderr)
        sys.exit(1)

    kernel_dir = stream_dir / "kernel"
    if not kernel_dir.exists():
        print(f"No kernel source in stream '{cmd.name}'", file=sys.stderr)
        sys.exit(1)

    sources = list_sources_in_stream(config, cmd.name)

    env = {
        **os.environ,
        "STREAM_DIR": str(stream_dir),
        "STREAM_NAME": cmd.name,
        "KERNEL_DIR": str(kernel_dir),
        "PACKAGES_DIR": str(config.packages_dir),
        "STREAM_SOURCES": " ".join(sources),
    }

    if cmd.command:
        import shlex
        env["VSTREAM_CMD"] = shlex.join(cmd.command)

    if cmd.package:
        # Run with a specific package's run.sh
        run_script = config.packages_dir / cmd.package / "run.sh"
        if not run_script.exists():
            print(f"No run package for '{cmd.package}'", file=sys.stderr)
            available = [
                p.parent.name
                for p in config.packages_dir.glob("*/run.sh")
            ]
            if available:
                print(f"Available run packages: {', '.join(available)}", file=sys.stderr)
            sys.exit(1)

        result = subprocess.run(
            ["bash", str(run_script)],
            env=env,
        )
        sys.exit(result.returncode)
    else:
        # Default: use boot.sh with no extra args (minimal VM)
        boot_script = config.packages_dir / "_lib" / "boot.sh"
        env["VNG_ARGS"] = ""
        result = subprocess.run(
            ["bash", str(boot_script)],
            env=env,
        )
        sys.exit(result.returncode)


def cmd_ssh(config: Config, cmd: SshCmd) -> None:
    """SSH into a running VM."""
    stream_dir = get_stream_dir(config, cmd.name)
    if not stream_dir.exists():
        print(f"Stream not found: {cmd.name}", file=sys.stderr)
        sys.exit(1)

    kernel_dir = stream_dir / "kernel"

    vng_cmd = ["vng", "--ssh-client", str(cmd.port)]
    if cmd.root:
        vng_cmd.extend(["--user", "root"])
    if cmd.command:
        vng_cmd.extend(["--remote-cmd", cmd.command])

    result = subprocess.run(vng_cmd, cwd=str(kernel_dir))
    sys.exit(result.returncode)
