# LANCache Cockpit

**v0.4.0 release candidate** — a Podman/Quadlet LANCache with DNS interception and a native Cockpit monitoring page for Rocky Linux 10 and AlmaLinux 10. Separate from the Debian/Docker edition.

**Repository:** `AurumWorksTech/lancache-cockpit` (suggested). This project is not an official Cockpit, Cisco, Rocky, or AlmaLinux product.

**Release status:** Pilot. Validate against your own hardware, firewalld/SELinux policy, and real caching traffic before production use. No license has been chosen; see [LICENSE-STATUS.md](LICENSE-STATUS.md).

## Architecture

- **Podman** rootful containers (`lancache`, `lancache-bind9`), managed by native **systemd Quadlets**; no Docker or podman-compose.
- **Nginx LANCache:** port 80 HTTP cache; port 443 TLS/SNI passthrough **not cached**. Persistent `lancache-cache` named volume, Nginx max cache 80GB.
- **BIND9:** port 53 TCP/UDP, private-network recursion only, DNS interception for supported download domains; forwards remaining DNS queries.
- **Cockpit:** native **Tools → LANCache** page on the existing Cockpit HTTPS port 9090. No port 8088 or unauthenticated dashboard.
- **Collector:** host systemd service reads Nginx logs and stores aggregate hourly data in SQLite, writing a JSON snapshot for the Cockpit page.

## Install (fresh Rocky 10 / Alma 10)

**Use a server with a static LAN IP and free ports 53, 80, 443.** The host's own DNS should not point to this intercepting resolver, and Nginx's upstream DNS must bypass interception. Keep SELinux enforcing. Deploy this from a permanent filesystem path such as `/opt/lancache-cockpit` (not under `/home` if using systemd sandboxing).

```bash
sudo dnf install -y podman cockpit cockpit-podman python3 git bind-utils policycoreutils
sudo systemctl enable --now cockpit.socket
# Clone this repository into /opt/lancache-cockpit (or extract the source archive there)
cd /opt/lancache-cockpit
cp .env.example .env
sudoedit .env                 # replace all example addresses
sudo ./deploy.sh
sudo ./install-cockpit.sh
```

The deployment script clones the `debian` branch of [AurumWorksTech/nginx_lancache](https://github.com/AurumWorksTech/nginx_lancache) as its upstream configuration, records the commit, builds two Rocky 10 images, writes Quadlets to `/etc/containers/systemd`, then starts the two services. The upstream checkout is deliberately not refreshed automatically on subsequent deployments; review changes before replacing it.

**Example `.env`** (use the real host IP, not these placeholders):

```ini
CACHE_IP=10.1.74.10
CACHE_BIND_IP=10.1.74.10
DNS_BIND_IP=10.1.74.10
DNS_FORWARDERS=1.1.1.1; 1.0.0.1;
NGINX_UPSTREAM_DNS=8.8.8.8 8.8.4.4
AGGRESSIVE_SHARED_CACHE_KEY=false
```

### Firewall

Do not expose DNS recursion to public networks or Cockpit to students. Allow DNS (53 TCP/UDP) and caching (80/443 TCP) only from authorized VLANs, and Cockpit 9090 only from management. The installer **does not** alter firewalld policy. Check that host listeners at 53/80/443 don't conflict with Podman.

### Test

```bash
sudo systemctl status lancache lancache-bind9 lancache-metrics --no-pager
sudo podman ps
sudo podman exec lancache nginx -t
sudo podman exec lancache-bind9 named-checkconf -z /etc/named.conf
dig @YOUR_CACHE_IP edgedl.me.gvt1.com +short
dig @YOUR_CACHE_IP example.org +short
sudo grep -E 'cs=(MISS|HIT)' logs/access.log | tail -20
sudo podman exec lancache du -sh /var/cache/nginx/cache
```

Open `https://YOUR_HOST_IP:9090` → **Tools → LANCache**. When traffic flows, look for MISS followed by HIT. The metric called *bandwidth saved* estimates HTTP response-body bytes served from cache; it isn't a precise WAN counter. BIND interceptions are intentionally limited; inspect `bind9/start.sh` for the full list.

### Security and compatibility

- Rocky 10 uses Nginx 1.26 and `nginx-mod-stream` from its AppStream repository. Podman 5 supports Quadlet. The v0.2 containers were reported running on Rocky 10; the v0.3 dashboard code still needs on-host verification.
- **Safe cache keys:** The original aggressive cache rule omits the requested hostname. This edition defaults to adding `$host` to prevent cross-CDN collisions, possibly reducing HITs across equivalent mirrors. Set `AGGRESSIVE_SHARED_CACHE_KEY=true` only after carefully reviewing the original behavior.
- **Origin DNS:** The Nginx resolver is separate from BIND9's intercepting DNS; never direct Nginx to BIND9 for download domains.
- `.env` contains no secrets, but local network information should still stay private. Generated output, logs, reports, and database files are excluded from Git.
- Cockpit access follows OS account authentication; the custom metrics snapshot contains aggregated domains, not client IP addresses.
- SELinux enforcement should remain enabled. If blocked, inspect `sudo ausearch -m AVC -ts recent` and `sudo journalctl -u lancache -u lancache-bind9 -u lancache-metrics` instead of turning SELinux off.
- The collector consumes a bind-mounted log. Excessive log rotation or truncation may lead to approximate counts; validate with real traffic before publishing figures.

### Uninstall (preserves cache data)

```bash
sudo ./uninstall.sh
```

**Note:** This is a pilot build. Confirm the chart, collector, DNS interception and maintenance timers on the host before publishing a tagged release. See `docs/VALIDATION.md`.

## Cockpit-only upgrade (v0.2 or v0.3 to v0.4)

**Do not re-run `deploy.sh` merely to update the chart.** Nginx and BIND9 do not change for this patch. From your newly extracted v0.4 directory, run:

```bash
sudo ./install-cockpit.sh
sudo systemctl status lancache-metrics --no-pager -l
```

The installer installs the updated Cockpit assets and collector, then restarts only the metrics service. Existing statistics remain in `/var/lib/lancache-cockpit/cache_stats.sqlite3` and are not deleted. **Hard-refresh** the Cockpit LANCache page (Ctrl+Shift+R) to clear cached browser JS/CSS. Confirm the chart displays discrete *side-by-side* green/blue bars and meaningful time labels.

Views: **Last 24 hours** has 24 UTC hourly buckets (including zero-traffic hours); **Last 7 days** has seven UTC calendar days; **All tracked** has UTC monthly buckets. The KPI totals and chart use matching windows. Aggregated report data contains no client IPs or requested paths, but *does* include source hostnames. No new listening ports.

If the Cockpit view does not refresh, inspect:

```bash
sudo journalctl -u lancache-metrics -n 60 --no-pager
sudo cat /var/lib/lancache-cockpit/summary.json | python3 -m json.tool | head -60
```

Rollback the UI only: run `sudo ./install-cockpit.sh` from your previous **v0.2** extracted directory. Old collector code reads the same SQLite database; no cache or DNS changes are needed.

## Optional host automatic updates and 01:00 Eastern reboot policy (v0.4)

Use **only on the Rocky/AlmaLinux 10 host**, after verifying the server operates normally. This adds two independent, explicitly Eastern-time systemd timers; **it does not update the Nginx/BIND9 upstream Git checkout or Podman images**.

- **00:15 AM America/New_York, daily:** install available host RPM updates with `dnf -y upgrade --refresh`.
- **01:00 AM America/New_York, daily:** check `dnf needs-restarting -r` and reboot **only if the host needs it**. There is no routine nightly reboot.
- The reboot helper refuses to restart outside **01:00–01:10 Eastern**, or while the update script holds the shared lock. Timer catch-up (`Persistent=false`) and random delays are disabled so a missed schedule won't execute later in the day. Timezone is embedded in the timer expressions, so you need not change the host's own timezone; DST is handled by systemd.
- On a day with an exceptionally long update, the 01:00 reboot check skips while the update is still running; a required reboot may occur in the next maintenance window. Package updates may restart individual system services when installed, *even without rebooting*. Schedule carefully on production networks.
- The installer **refuses** to coexist with an enabled/active `dnf-automatic`/`dnf5-automatic` timer, to avoid concurrent update workflows. It installs the required `dnf-plugins-core` package for the reboot-needed predicate.

```bash
sudo ./install-auto-updates.sh
systemctl list-timers 'lancache-host-*' --all --no-pager
systemd-analyze calendar '*-*-* 01:00:00 America/New_York'
sudo journalctl -u lancache-host-update -u lancache-host-reboot -n 60 --no-pager
```

To stop **both automated maintenance tasks** without touching the cache, Cockpit, or BIND9:

```bash
sudo ./disable-auto-updates.sh
```

If testing the reboot logic, **do not manually start** `lancache-host-reboot.service` during 01:00–01:10 Eastern: if updates require rebooting, it will actually reboot. Its timing guard prevents accidental runs outside that interval. To inspect the predicate without rebooting, run `sudo dnf needs-restarting -r` and inspect the exit code (`1` = reboot needed, `0` = not needed). This installer does not alter existing kernel or DNF package retention settings. See `docs/VALIDATION.md`.

### Enable maintenance on an existing v0.3 deployment

Extract v0.4 in a new directory. The application and charts are unchanged; **do not rerun** `deploy.sh` solely to enable automatic maintenance. Run `sudo ./install-auto-updates.sh` to add the two timers. Your Nginx cache volume and SQLite metrics history remain untouched.

## GitHub release checklist

- Keep initial repo private; do not commit `.env`, `logs/`, `upstream/`, `generated/`, SQLite data, or actual school reports.
- Test on Rocky 10 with SELinux enforcing and verify DNS interception, cache `MISS → HIT`, and Cockpit access.
- Confirm the 24h/7d/all chart labels, zero-activity buckets, and a fresh-data refresh.
- Choose and add a software license before advertising this as open source. Until then, third parties do not receive reuse/redistribution permissions by default.
- Publish a release only after a complete on-host validation. The Nginx/DNS integration still follows the separate upstream source and may change.

## Publishing this repository

Suggested repo: `AurumWorksTech/lancache-cockpit`. The directory name is not significant; keep the whole checkout in a **permanent location** such as `/opt/lancache-cockpit` because the collector service references its absolute log path. Do not remove or relocate a live installation without reinstalling Cockpit integration.

```bash
git init
git add .
git commit -m "LANCache Cockpit v0.4.0 release candidate"
git branch -M main
git remote add origin https://github.com/AurumWorksTech/lancache-cockpit.git
git push -u origin main
```

Create an empty repository first. Keep it private until operational tests and licensing are complete. `.env`, upstream checkout, runtime logs and generated files are ignored. The source ZIP intentionally does not bundle local telemetry or customer data.

**Operational scope:** host RPM updates are scheduled, but the container images and Git checkout are not auto-updated. A reboot occurs only if needed during the 01:00–01:10 Eastern guard window. Only deploy automated updates with an approved maintenance policy.
