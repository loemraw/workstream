#!/bin/bash
# Boot a VM configured for running fstests.
#
# Provides a root shell, large memory, multiple disks for TEST_DEV +
# SCRATCH_DEV_POOL, and a writable /mnt overlay for mountpoints.

set -e

# Per-instance subdir when set (used by fast-fstests for parallel VMs).
# Unset → $STREAM_DIR/.disks (single-instance default).
DISK_DIR="$STREAM_DIR/.disks${VSTREAM_INSTANCE:+/$VSTREAM_INSTANCE}"
mkdir -p "$DISK_DIR"

# Clean up per-instance disk dirs on exit so parallel fast-fstests runs
# don't leave stale .raw files behind. Single-instance (interactive) runs
# keep their disks for reboot persistence.
if [[ -n "${VSTREAM_INSTANCE:-}" ]]; then
    trap 'rm -rf "$DISK_DIR"' EXIT
fi

NUM_DISKS=10
DISK_SIZE="12G"

for i in $(seq 1 "$NUM_DISKS"); do
    img="$DISK_DIR/disk$i.raw"
    if [[ ! -f "$img" ]]; then
        qemu-img create -f raw "$img" "$DISK_SIZE" >/dev/null
    fi
done

VNG_ARGS=(--user root --cpus 8 --memory 10G --overlay-rwdir /mnt)
for i in $(seq 1 "$NUM_DISKS"); do
    VNG_ARGS+=(--disk "$DISK_DIR/disk$i.raw")
done

STREAM_CWD="$STREAM_DIR/fstests"

# boot.sh ends with `exec vng …`, which would replace this shell and
# destroy the EXIT trap. Run it in a subshell so vng replaces the
# subshell instead, leaving this script alive to fire the trap.
(source "$PACKAGES_DIR/_lib/boot.sh")
