#!/bin/bash
# Build fstests in-tree.
#
# The fstests worktree is at $STREAM_DIR/fstests/ and is automatically
# visible inside the VM at the same path (host rootfs is CoW-mounted).
#
# Environment expected from the caller:
#   STREAM_DIR - path to the stream directory

set -e

# Ensure build and runtime dependencies are installed
sudo dnf install -y \
    acl attr automake btrfs-progs dosfstools e2fsprogs exfatprogs \
    fuse3 gcc libtool fio fio-engine-libaio lvm2 make mtools \
    nvme-cli pkgconf sqlite-devel xfsdump xfsprogs \
    blktrace dbench e2fsprogs-devel fsverity-utils gdbm-devel \
    kernel-headers libaio-devel quota btrfs-progs-devel \
    xfsprogs-devel \
    device-mapper-devel hwloc-devel libacl-devel libattr-devel \
    libuuid-devel

cd "$STREAM_DIR/fstests"
make -j "$(nproc)"
