#!/bin/bash
# Build blktests in-tree.
#
# Environment expected from the caller:
#   STREAM_DIR - path to the stream directory

set -e

# Ensure build dependencies are installed
sudo dnf install -y \
    automake e2fsprogs gcc libtool pkgconf xfsprogs \
    device-mapper device-mapper-multipath g++ \
    pkgconfig\(liburing\)

cd "$STREAM_DIR/blktests"
make -j "$(nproc)"
