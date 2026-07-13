#!/bin/bash
# Install btrfs-progs inside the VM.
#
# Installs to /usr/local because that's first in the default PATH inside
# the VM. Commands invoked via `vstream ssh --command` run under sshd with
# only /etc/profile loaded — they do NOT source /tmp/vstream-env from
# .zshenv, so a $HOME/.local install would be invisible to them (and to
# fstests' `type -P btrfs` lookup). /usr is a writable overlay
# (virtme_rw_overlay5=/usr), so the install is RAM-only and ephemeral.

set -e

cd "$STREAM_DIR/btrfs-progs"
make install prefix=/usr/local

echo "btrfs-progs installed to /usr/local"
echo "btrfs version: $(/usr/local/bin/btrfs version)"
