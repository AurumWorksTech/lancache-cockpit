#!/usr/bin/env bash
set -euo pipefail
# The timer is DST-aware, and the additional guard prevents accidental
# daytime reboots when the service is started manually or a timer is delayed.
local_hm="$(TZ=America/New_York date +%H%M)"
if (( 10#$local_hm < 100 || 10#$local_hm > 110 )); then
  echo "No reboot: outside 01:00-01:10 America/New_York (now ${local_hm})."
  exit 0
fi
exec 9>/run/lancache-host-maintenance.lock
if ! flock -n 9; then
  echo 'No reboot: host updates or other maintenance are in progress.'
  exit 0
fi
# dnf-plugins-core provides the supported reboot-required status check.
set +e
result="$(/usr/bin/dnf needs-restarting -r 2>&1)"
status=$?
set -e
case "$status" in
  0) echo 'No reboot required.'; exit 0 ;;
  1)
    # Fail closed: an unrelated DNF error must never trigger a reboot.
    if ! grep -qi 'reboot is required' <<< "$result"; then
      echo "Reboot check inconclusive; leaving host online: $result" >&2
      exit 1
    fi
    ;;
  *) echo "Reboot check failed (exit $status); leaving host online: $result" >&2; exit 1 ;;
esac
printf 'Required reboot approved within 01:00-01:10 Eastern maintenance window.\n'
/usr/bin/systemctl reboot
