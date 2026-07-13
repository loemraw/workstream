#!/bin/bash
# Boot a VM configured for running fsperf benchmarks.
#
# Creates a single large disk for benchmark workloads.
#
# Environment (set by vstream):
#   STREAM_DIR   - path to the stream directory
#   KERNEL_DIR   - path to the kernel worktree
#   PACKAGES_DIR - path to the packages directory

set -e

DISK_DIR="$STREAM_DIR/.disks"
mkdir -p "$DISK_DIR"

img="$DISK_DIR/fsperf.img"
if [[ ! -f "$img" ]]; then
    truncate -s 100G "$img"
fi

VNG_ARGS=(--cpus 4 --memory 16G --disk "$img")

source "$PACKAGES_DIR/_lib/boot.sh"
