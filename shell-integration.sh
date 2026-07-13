# vstream shell integration
#
# Add to your .zshrc or .bashrc:
#   source ~/vstream/shell-integration.sh
#
# Provides global functions that detect the current stream from cwd
# and run tools with the correct per-stream configuration.

# v - vng wrapper with stream context
#
# Detects the current stream and runs vng from the kernel worktree.
# Equivalent to: cd ~/streams/<name>/kernel && vng "$@"
#
# Usage:
#   v --build             # build kernel
#   v --run               # boot VM
#   v --run --ssh 3000    # boot VM with SSH
v() {
    local stream_dir kernel_dir
    stream_dir="$(vstream dir 2>/dev/null)" || {
        echo "Not in a stream directory." >&2
        return 1
    }
    kernel_dir="$stream_dir/kernel"
    if [[ ! -d "$kernel_dir" ]]; then
        echo "No kernel source in stream." >&2
        return 1
    fi
    (cd "$kernel_dir" && vng "$@")
}

# ff - fast-fstests wrapper with stream context
#
# Usage:
#   ff -n 10 -g btrfs/auto          # run tests
#   ff -n 5 btrfs/001 btrfs/002     # run specific tests
#   ff compare                       # compare runs
#   ff record my-baseline            # record a run
ff() {
    local stream_dir config_path
    stream_dir="$(vstream dir 2>/dev/null)" || {
        echo "Not in a stream directory." >&2
        return 1
    }
    config_path="$stream_dir/fast-fstests.toml"
    if [[ ! -f "$config_path" ]]; then
        echo "fast-fstests.toml not found in $stream_dir" >&2
        echo "Run 'vstream regen' to regenerate configs." >&2
        return 1
    fi
    FAST_FSTESTS_CONFIG_PATH="$config_path" fast-fstests "$@"
}
