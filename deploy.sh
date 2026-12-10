#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
cd "$ROOT"
if (( EUID != 0 )); then echo 'Run: sudo ./deploy.sh' >&2; exit 1; fi
source /etc/os-release
case "${ID:-}" in rocky|almalinux) ;; *) echo 'This build targets Rocky/AlmaLinux 10 only.' >&2; exit 1;; esac
[[ ${VERSION_ID%%.*} == 10 ]] || { echo 'This build targets EL10 only.' >&2; exit 1; }
if [[ ! -f .env ]]; then cp .env.example .env; echo 'Edit .env to set your actual LAN IP, then rerun.' >&2; exit 1; fi
# Validate user-controlled values before any install/build operation.
/usr/bin/python3 "$ROOT/scripts/render-config.py" "$ROOT" --validate-only
if ! command -v podman >/dev/null || ! command -v cockpit-bridge >/dev/null || ! command -v git >/dev/null; then
  dnf install -y podman cockpit cockpit-podman python3 git bind-utils policycoreutils
fi
for c in podman git python3 systemctl; do command -v "$c" >/dev/null || { echo "Missing dependency: $c" >&2; exit 1; }; done
# Reject obvious conflicts without changing existing host services.
for port in 53 80 443; do
  if command -v ss >/dev/null && ss -H -lntu 2>/dev/null | awk '{print $5}' | grep -Eq "(:|])${port}$"; then
    echo "WARNING: A host service is already listening on port $port. Confirm it isn't bound to the configured cache IP." >&2
  fi
done
if [[ ! -f upstream/etc/nginx/nginx.conf ]]; then
  git clone --depth 1 --branch debian https://github.com/AurumWorksTech/nginx_lancache.git upstream
fi
printf 'Nginx upstream commit: '; git -C upstream rev-parse --short HEAD
install -d -m 0755 logs
install -d -m 0700 /etc/lancache-podman
python3 "$ROOT/scripts/render-config.py" "$ROOT"
podman build --pull=missing -f Containerfile.nginx -t localhost/lancache-nginx:el10 .
podman build --pull=missing -f Containerfile.bind9 -t localhost/lancache-bind9:el10 .
podman volume exists lancache-cache || podman volume create lancache-cache >/dev/null
# Label shared log directory for the container; SELinux remains enforcing.
if command -v semanage >/dev/null; then :; fi
systemctl daemon-reload
for unit in lancache.service lancache-bind9.service; do
  if ! systemctl cat "$unit" >/dev/null 2>&1; then
    echo "Quadlet did not generate $unit. Check /etc/containers/systemd and journalctl." >&2
    exit 1
  fi
done
systemctl restart lancache.service lancache-bind9.service
systemctl --no-pager --full status lancache.service lancache-bind9.service || true
printf '\nNext: sudo ./install-cockpit.sh\n'
