#!/usr/bin/env bash
set -euo pipefail
# Both services share a non-blocking lock: never reboot during a live upgrade.
exec 9>/run/lancache-host-maintenance.lock
if ! flock -n 9; then
  echo 'Update skipped: another LANCache maintenance task is in progress.'
  exit 0
fi
# 00:15 update window, imposed by systemd timer; manual start is still possible.
echo 'LANCache host update: starting dnf upgrade.'
/usr/bin/dnf -y upgrade --refresh
echo 'LANCache host update: completed.'
