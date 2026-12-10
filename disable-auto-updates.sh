#!/usr/bin/env bash
set -euo pipefail
if (( EUID != 0 )); then echo 'Run: sudo ./disable-auto-updates.sh' >&2; exit 1; fi
systemctl disable --now lancache-host-update.timer lancache-host-reboot.timer
printf 'LANCache automatic host update and reboot timers disabled; installed files and history preserved.\n'
