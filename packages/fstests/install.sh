#!/bin/bash
# Install fstests inside the VM.
# /mnt is writable via --overlay-rwdir (writes go to RAM, host unaffected).
#
# virtme-ng --disk creates virtio-blk devices: /dev/vda, /dev/vdb, ...

set -e

mkdir -p /mnt/test /mnt/scratch

# Format TEST_DEV if it has no filesystem yet
if ! blkid /dev/vda &>/dev/null; then
    echo "Formatting /dev/vda as btrfs..."
    mkfs.btrfs -f /dev/vda
fi

# Generate local.config in the fstests worktree
cat > "$STREAM_DIR/fstests/local.config" << 'EOF'
FSTYP=btrfs
TEST_DIR=/mnt/test
TEST_DEV=/dev/vda
SCRATCH_DEV_POOL="/dev/vdb /dev/vdc /dev/vdd /dev/vde /dev/vdf /dev/vdg /dev/vdh /dev/vdi /dev/vdj"
SCRATCH_MNT=/mnt/scratch
EOF

echo "fstests local.config written"
