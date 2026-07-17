#!/bin/bash
# Build fsperf (Rust-based filesystem performance benchmarks).
#
# Environment expected from the caller:
#   STREAM_DIR - path to the stream directory

set -e

# Ensure runtime and build dependencies are installed
sudo dnf install -y \
    python3 btrfs-progs python3-pip cargo

cd "$STREAM_DIR/fsperf"

# Build the btrfs-frag-view tool if present
if [[ -d src/frag ]]; then
    (cd src/frag && cargo build --release)
fi
