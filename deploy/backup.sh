#!/bin/sh
# Daily backup of the snapshots and run log into ~/backups, keeping the newest 30 archives.
set -eu
cd "$HOME"
mkdir -p backups
out="backups/overhang-data-$(date -u +%Y%m%d).tar.gz"
tar -czf "$out.tmp" data/snapshots data/runs.log
mv "$out.tmp" "$out"
tar -tzf "$out" > /dev/null
ls -1t backups/overhang-data-*.tar.gz | tail -n +31 | xargs -r rm -f
echo "$(date -u +%FT%TZ) backup ok $out" >> data/backup.log
