#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
if (( EUID != 0 )); then echo 'Run with sudo' >&2; exit 1; fi
command -v cockpit-bridge >/dev/null || { echo 'Install cockpit: sudo dnf install cockpit cockpit-podman' >&2; exit 1; }
install -d -m 0755 /usr/share/cockpit/lancache /var/lib/lancache-cockpit /usr/local/libexec/lancache-cockpit
install -m 0644 "$ROOT"/cockpit/lancache/{index.html,dashboard.js,style.css,manifest.json} /usr/share/cockpit/lancache/
install -m 0755 "$ROOT"/collector/collector.py /usr/local/libexec/lancache-cockpit/collector.py
sed "s@__PROJECT_DIR__@$ROOT@g" "$ROOT/collector/lancache-metrics.service" > /etc/systemd/system/lancache-metrics.service
systemctl daemon-reload
systemctl enable --now cockpit.socket lancache-metrics.service
systemctl restart lancache-metrics.service
if command -v restorecon >/dev/null; then restorecon -RF /usr/share/cockpit/lancache /var/lib/lancache-cockpit /usr/local/libexec/lancache-cockpit || true; fi
echo 'Cockpit installed: https://HOST:9090 → Tools → LANCache'
