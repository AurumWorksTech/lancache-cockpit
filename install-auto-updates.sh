#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
if (( EUID != 0 )); then echo 'Run: sudo ./install-auto-updates.sh' >&2; exit 1; fi
source /etc/os-release
case "${ID:-}:${VERSION_ID%%.*}" in rocky:10|almalinux:10) ;; *) echo 'Rocky Linux 10 or AlmaLinux 10 required.' >&2; exit 1 ;; esac
# Avoid two unrelated, unattended package managers running at once.
for timer in dnf-automatic.timer dnf-automatic-install.timer dnf5-automatic.timer; do
  if systemctl is-enabled --quiet "$timer" 2>/dev/null || systemctl is-active --quiet "$timer" 2>/dev/null; then
    echo "Conflicting automatic update timer detected: $timer" >&2
    echo 'Disable or reconcile it explicitly before installing this schedule.' >&2
    exit 1
  fi
done
/usr/bin/dnf install -y dnf-plugins-core util-linux
# Confirm the reboot predicate exists before enabling the 01:00 timer.
if ! /usr/bin/dnf needs-restarting --help >/dev/null 2>&1; then
  echo 'dnf needs-restarting is unavailable; refusing to enable reboot timer.' >&2
  exit 1
fi
install -d -m 0755 /usr/local/libexec/lancache-host-maintenance
install -m 0755 "$ROOT/maintenance/update-host.sh" "$ROOT/maintenance/reboot-if-needed.sh" /usr/local/libexec/lancache-host-maintenance/
for unit in lancache-host-update.service lancache-host-update.timer lancache-host-reboot.service lancache-host-reboot.timer; do
  install -m 0644 "$ROOT/maintenance/$unit" "/etc/systemd/system/$unit"
done
if command -v restorecon >/dev/null 2>&1; then
  restorecon -RF /usr/local/libexec/lancache-host-maintenance /etc/systemd/system/lancache-host-{update,reboot}.{service,timer} || true
fi
systemctl daemon-reload
systemctl enable --now lancache-host-update.timer lancache-host-reboot.timer
printf '\nMaintenance schedule (Eastern, DST-aware):\n'
systemctl list-timers --all 'lancache-host-*' --no-pager
printf '\nCheck: systemd-analyze calendar "*-*-* 01:00:00 America/New_York"\n'
printf 'Disable: sudo ./disable-auto-updates.sh\n'
