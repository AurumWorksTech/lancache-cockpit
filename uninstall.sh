#!/usr/bin/env bash
set -euo pipefail
if (( EUID != 0 )); then echo 'Run with sudo' >&2; exit 1; fi
systemctl stop lancache-metrics.service lancache.service lancache-bind9.service 2>/dev/null || true
systemctl disable lancache-metrics.service 2>/dev/null || true
rm -f /etc/containers/systemd/lancache.container /etc/containers/systemd/lancache-bind9.container /etc/systemd/system/lancache-metrics.service
systemctl daemon-reload
rm -rf /usr/share/cockpit/lancache /usr/local/libexec/lancache-cockpit
printf 'Stopped and removed services + Cockpit extension. Kept logs, cache volume, images, .env, and /var/lib/lancache-cockpit statistics.\n'
printf 'To remove data intentionally: sudo podman volume rm lancache-cache; sudo rm -rf /var/lib/lancache-cockpit\n'
