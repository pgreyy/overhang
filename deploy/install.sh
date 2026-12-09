#!/bin/sh
# Run from the project folder on your computer: sh deploy/install.sh overhang@SERVER
# Copies the code and .env to the server user's home and starts the timers.
# Set SSH to choose a key, e.g. SSH="ssh -i KEYFILE -o IdentitiesOnly=yes".
set -eu
dest="$1"
SSH="${SSH:-ssh}"
export RSYNC_RSH="$SSH"
rsync -a --delete --exclude data/ --exclude .git/ --exclude __pycache__/ --exclude .env ./ "$dest:app/"
rsync -a --chmod=F600 .env "$dest:app/.env"
$SSH "$dest" 'set -e
  mkdir -p ~/data ~/backups ~/.config/systemd/user
  chmod 700 ~/data ~/backups
  cp ~/app/deploy/systemd/* ~/.config/systemd/user/
  chmod +x ~/app/deploy/backup.sh
  systemctl --user daemon-reload
  systemctl --user enable --now overhang-collect.timer overhang-backup.timer
  systemctl --user list-timers --no-pager | grep overhang'
