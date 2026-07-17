"""Entry points for the workstream CLI."""

import subprocess
import sys

import tyro

from .commands import (
    cmd_add,
    cmd_attach,
    cmd_context,
    cmd_delete,
    cmd_dir,
    cmd_fork,
    cmd_gc,
    cmd_list,
    cmd_new,
    cmd_regen,
    cmd_source,
    cmd_exec,
    cmd_status,
)
from .config import (
    AddCmd,
    AttachCmd,
    CLI,
    ContextCmd,
    DeleteCmd,
    DirCmd,
    ExecCmd,
    ForkCmd,
    GcCmd,
    ListCmd,
    NewCmd,
    RegenCmd,
    SourceCmd,
    StatusCmd,
    load_config,
)


def _main(prog: str) -> None:
    try:
        config = load_config()
        cli = tyro.cli(CLI, prog=prog)  # pyright: ignore[reportAny]

        match cli.subcommand:
            case NewCmd() as cmd:
                cmd_new(config, cmd)
            case AddCmd() as cmd:
                cmd_add(config, cmd)
            case DeleteCmd() as cmd:
                cmd_delete(config, cmd)
            case StatusCmd() as cmd:
                cmd_status(config, cmd)
            case AttachCmd() as cmd:
                cmd_attach(config, cmd)
            case ListCmd():
                cmd_list(config)
            case GcCmd() as cmd:
                cmd_gc(config, cmd)
            case RegenCmd() as cmd:
                cmd_regen(config, cmd)
            case DirCmd() as cmd:
                cmd_dir(config, cmd)
            case ForkCmd() as cmd:
                cmd_fork(config, cmd)
            case SourceCmd() as cmd:
                cmd_source(config, cmd)
            case ContextCmd() as cmd:
                cmd_context(config, cmd)
            case ExecCmd() as cmd:
                cmd_exec(config, cmd)
    except KeyboardInterrupt:
        sys.exit(130)
    except PermissionError as e:
        print(f"Permission denied: {e}", file=sys.stderr)
        sys.exit(1)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    """Run the canonical workstream command."""
    _main("workstream")


def legacy_main() -> None:
    """Run the transitional vstream compatibility command."""
    _main("vstream")


if __name__ == "__main__":
    main()
