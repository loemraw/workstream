"""Entry point for vstream CLI."""

import subprocess
import sys

import tyro

from .commands import (
    cmd_add,
    cmd_attach,
    cmd_build,
    cmd_delete,
    cmd_dir,
    cmd_fork,
    cmd_gc,
    cmd_list,
    cmd_new,
    cmd_regen,
    cmd_run,
    cmd_ssh,
    cmd_status,
)
from .config import (
    AddCmd,
    AttachCmd,
    BuildCmd,
    CLI,
    DeleteCmd,
    DirCmd,
    ForkCmd,
    GcCmd,
    ListCmd,
    NewCmd,
    RegenCmd,
    RunCmd,
    SshCmd,
    StatusCmd,
    load_config,
)


def main() -> None:
    """Main entry point."""
    try:
        config = load_config()
        cli = tyro.cli(CLI, prog="vstream")  # pyright: ignore[reportAny]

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
            case BuildCmd() as cmd:
                cmd_build(config, cmd)
            case RunCmd() as cmd:
                cmd_run(config, cmd)
            case SshCmd() as cmd:
                cmd_ssh(config, cmd)
    except KeyboardInterrupt:
        sys.exit(130)
    except PermissionError as e:
        print(f"Permission denied: {e}", file=sys.stderr)
        sys.exit(1)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
