#!/bin/bash
# Boot a VM configured for running blktests.
#
# Environment (set by vstream):
#   STREAM_DIR   - path to the stream directory
#   KERNEL_DIR   - path to the kernel worktree
#   PACKAGES_DIR - path to the packages directory

set -e

DISK_DIR="$STREAM_DIR/.disks"
mkdir -p "$DISK_DIR"

NUM_DISKS=4
DISK_SIZE="12G"

for i in $(seq 1 "$NUM_DISKS"); do
    img="$DISK_DIR/disk$i.img"
    if [[ ! -f "$img" ]]; then
        truncate -s "$DISK_SIZE" "$img"
    fi
done

VNG_ARGS=(--cpus 4 --memory 4G)
for i in $(seq 1 "$NUM_DISKS"); do
    VNG_ARGS+=(--disk "$DISK_DIR/disk$i.img")
done

source "$PACKAGES_DIR/_lib/boot.sh"
