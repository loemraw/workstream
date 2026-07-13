#!/bin/bash
# Build the kernel using vng --build.
#
# Auto-gathers kernel.config fragments from all packages whose sources
# are present in the stream. This means if you have fstests source,
# the fstests kernel.config fragment (CONFIG_BTRFS_FS=y, etc.) is
# automatically included.
#
# Environment (set by vstream):
#   KERNEL_DIR      - path to the kernel worktree
#   PACKAGES_DIR    - path to the packages directory
#   STREAM_SOURCES  - space-separated list of source names present

set -e

# Ensure build dependencies are installed
sudo dnf install -y \
    gcc make flex bison bc perl \
    elfutils-libelf-devel openssl-devel dwarves

cd "$KERNEL_DIR"

# Auto-gather kernel config fragments from all packages
CONFIG_ARGS=()
for source in $STREAM_SOURCES; do
    fragment="$PACKAGES_DIR/$source/kernel.config"
    if [[ -f "$fragment" ]]; then
        echo "Including kernel config fragment: $source"
        CONFIG_ARGS+=(--config "$fragment")
    fi
done

vng --build --force "${CONFIG_ARGS[@]}" "$@"
