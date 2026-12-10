# LANCache Cockpit

**LANCache for Rocky Linux 10 and AlmaLinux 10**, powered by Podman, BIND9, and a native Cockpit dashboard.

Caches supported **HTTP downloads** to reduce repeated WAN traffic. HTTPS connections pass through and **are not cached**. This is an independent community project, not an official Rocky, AlmaLinux, or Cockpit product.

> **Status:** v0.4.0 release candidate. Tested on Rocky Linux 10; validate DNS, caching, SELinux, and maintenance timers in your environment before production use.

## Features

- **Nginx LANCache** — persistent HTTP cache (80 GB configured limit), HTTPS SNI passthrough.
- **BIND9** — intercepts supported download domains and forwards other DNS queries.
- **Podman + Quadlet** — systemd-managed containers, no Docker daemon.
- **Cockpit dashboard** — cache HIT rate, estimated bandwidth saved, origin traffic, and historical charts at `https://SERVER_IP:9090`.
- **Optional host maintenance** — nightly DNF updates and reboot only when required.

## Install

Use a Rocky/AlmaLinux 10 host with a **static IP**, available ports **53, 80, and 443**, and SELinux enforcing. Install from a **permanent path**: the metrics service references that path.

```bash
sudo dnf install -y podman cockpit cockpit-podman python3 git bind-utils policycoreutils
sudo systemctl enable --now cockpit.socket

sudo mkdir -p /opt/lancache-cockpit
sudo chown "$USER":"$USER" /opt/lancache-cockpit
# Clone this repository into /opt/lancache-cockpit, then:
cd /opt/lancache-cockpit
cp .env.example .env
nano .env
sudo ./deploy.sh
sudo ./install-cockpit.sh
```

### Configure `.env`

Replace the example IPs with your cache server's real LAN address:

```ini
CACHE_IP=192.0.2.50
CACHE_BIND_IP=192.0.2.50
DNS_BIND_IP=192.0.2.50
DNS_FORWARDERS=1.1.1.1; 1.0.0.1;
NGINX_UPSTREAM_DNS=8.8.8.8 8.8.4.4
AGGRESSIVE_SHARED_CACHE_KEY=false
```

**Important:** Keep Nginx's upstream resolvers separate from BIND9's intercepted DNS to avoid forwarding loops. The default hostname-aware cache key reduces cross-domain collisions.

### Network access

The installer **does not change firewalld rules**. Allow **TCP/UDP 53** and **TCP 80/443** only from authorized client networks; allow **TCP 9090** only from management networks. Do not expose recursive DNS or Cockpit publicly. Point intended clients at the BIND9 resolver; don't point the cache host's own DNS at its intercepting resolver.

## Verify

```bash
sudo systemctl status lancache lancache-bind9 lancache-metrics --no-pager
sudo podman ps
sudo podman exec lancache nginx -t

dig @SERVER_IP edgedl.me.gvt1.com +short
# Should return the cache server IP.

dig @SERVER_IP example.org +short
# Should resolve normally through configured forwarders.

grep -E 'cs=(MISS|HIT)' logs/access.log | tail -20
sudo podman exec lancache du -sh /var/cache/nginx/cache
```

Look for an initial `MISS` followed by `HIT` for the same download. Then visit **Cockpit → Tools → LANCache**. "Bandwidth saved" estimates bytes served from cache, **not** a precise WAN measurement. The source Nginx rules are obtained from [AurumWorksTech/nginx_lancache](https://github.com/AurumWorksTech/nginx_lancache).

## Optional automatic host updates

```bash
sudo ./install-auto-updates.sh
systemctl list-timers --all 'lancache-host-*'
```

- **12:15 AM America/New_York:** install host RPM updates.
- **1:00 AM America/New_York:** reboot **only if required** by updates, within a 10-minute window; no catch-up reboot if the window is missed.

These tasks **do not update container images or upstream Nginx source**. Host package updates may restart services even when no reboot is needed. To disable both timers:

```bash
sudo ./disable-auto-updates.sh
```

## Troubleshooting and removal

```bash
sudo journalctl -u lancache -u lancache-bind9 -u lancache-metrics -n 80 --no-pager
sudo journalctl -u lancache-host-update -u lancache-host-reboot -n 40 --no-pager
sudo ausearch -m AVC -ts recent  # If SELinux blocks access
```

For a Cockpit-only update, run `sudo ./install-cockpit.sh` from the updated checkout, then hard-refresh the page. To uninstall the stack while preserving cache data, run `sudo ./uninstall.sh`.

See [docs/VALIDATION.md](docs/VALIDATION.md), [SECURITY.md](SECURITY.md), and [CHANGELOG.md](CHANGELOG.md). **Licensing has not yet been finalized**; see [LICENSE-STATUS.md](LICENSE-STATUS.md).
