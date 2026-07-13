#!/bin/bash
# Boot a VM for COW amplification pressure testing.
#
# Memory-constrained, multi-CPU VM with a single backing disk for the btrfs
# loop device. Matches the crash repro envelope from the project notes
# (~768 MiB RAM, multi-worker contention).

set -e

DISK_DIR="$STREAM_DIR/.disks${VSTREAM_INSTANCE:+/$VSTREAM_INSTANCE}"
mkdir -p "$DISK_DIR"

DISK="$DISK_DIR/cow-amp.qcow2"
if [[ ! -f "$DISK" ]]; then
    qemu-img create -f qcow2 "$DISK" 12G >/dev/null
fi

VNG_ARGS=(
    --user root
    --cpus 8
    --memory 768M
    --overlay-rwdir /mnt
    --disk "$DISK"
)

STREAM_CWD="$STREAM_DIR"

source "$PACKAGES_DIR/_lib/boot.sh"
