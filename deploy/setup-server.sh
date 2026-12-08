#!/bin/sh
# Run once on the server as root (sudo sh setup-server.sh /path/to/public_key.pub).
# Creates the unprivileged user "overhang" and lets its user timers run without a login.
# Touches nothing else on the server.
set -eu
pub="$1"
id overhang >/dev/null 2>&1 || useradd --create-home --shell /bin/bash overhang
install -d -m 700 -o overhang -g overhang /home/overhang/.ssh
install -m 600 -o overhang -g overhang "$pub" /home/overhang/.ssh/authorized_keys
loginctl enable-linger overhang
command -v python3 rsync
echo "user overhang ready"
