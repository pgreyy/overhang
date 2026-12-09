#!/bin/sh
# Run from the project folder on your computer: sh deploy/install.sh overhang@SERVER
# Copies the code and .env to the server user's home and starts the timers.
# Set SSH to choose a key, e.g. SSH="ssh -i KEYFILE -o IdentitiesOnly=yes".
set -eu
dest="$1"
SSH="${SSH:-ssh}"
export RSYNC_RSH="$SSH"
rsync -a --delete --exclude data/ --exclude .git/ --exclude __pycache__/ --exclude .env --exclude .local/ --exclude build/ ./ "$dest:app/"
rsync -a --chmod=F600 .env "$dest:app/.env"
$SSH "$dest" 'set -e
  mkdir -p ~/data ~/backups ~/keys ~/.config/systemd/user
  chmod 700 ~/data ~/backups ~/keys
  cp ~/app/deploy/systemd/* ~/.config/systemd/user/
  chmod +x ~/app/deploy/backup.sh
  systemctl --user daemon-reload
  systemctl --user enable --now overhang-collect.timer overhang-backup.timer
  [ -e ~/www ] || (cd ~/app && OVERHANG_DATA=~/data OVERHANG_SITE_URL=https://overhang.greyy.cc OVERHANG_WWW=~/www python3 -m overhang.site)
  systemctl --user enable overhang-web.service >/dev/null 2>&1; systemctl --user restart overhang-web.service
  if [ -f ~/keys/tunnel.env ]; then systemctl --user enable overhang-tunnel.service >/dev/null 2>&1; systemctl --user restart overhang-tunnel.service; fi
  systemctl --user list-timers --no-pager | grep overhang'
