#!/bin/bash
# Build btrfs-progs from source.
#
# Installs to /usr/local on the host, which is visible in the VM.
#
# Environment expected from the caller:
#   STREAM_DIR - path to the stream directory

set -e

# Ensure build dependencies are installed
sudo dnf install -y \
    automake gcc libtool pkgconf \
    e2fsprogs-devel python3-devel python3-setuptools \
    python3-sphinx python3-sphinx_rtd_theme \
    pkgconfig\(blkid\) pkgconfig\(libudev\) pkgconfig\(libzstd\) \
    pkgconfig\(lzo2\) pkgconfig\(uuid\) pkgconfig\(zlib\)

cd "$STREAM_DIR/btrfs-progs"

[[ -f configure ]] || ./autogen.sh
./configure --disable-documentation --enable-experimental --disable-python
make -j "$(nproc)"
