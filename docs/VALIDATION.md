# Rocky Linux 10 pilot validation checklist

- [ ] `cat /etc/rocky-release` reports Rocky 10.x
- [ ] `getenforce` reports Enforcing
- [ ] `sudo podman info --format '{{.Host.OCIRuntime.Name}}'` runs
- [ ] `sudo systemctl cat lancache.service lancache-bind9.service` shows generated units
- [ ] `sudo systemctl status lancache lancache-bind9` both active
- [ ] `sudo podman exec lancache nginx -t` passes
- [ ] `sudo podman exec lancache-bind9 named-checkconf -z` passes
- [ ] DNS intercepted host -> `CACHE_IP`; ordinary domains forward externally
- [ ] Public Internet cannot reach recursive DNS or Cockpit; 53/80/443 restricted to trusted VLANs
- [ ] Nginx log records GET MISS followed by HIT for same URI and host
- [ ] Cache file count and occupied storage grow; persistent after reboot
- [ ] Cockpit Tools → LANCache is rendered and authenticated
- [ ] Collector writes `/var/lib/lancache-cockpit/summary.json`
- [ ] Restart services and verify cumulative collector metrics persist
- [ ] Check SELinux AVC denials for file labeling; do not disable SELinux
- [ ] Confirm hostname-aware cache key is present in effective Nginx config
- [ ] Compare HTTP `206` sliced responses in actual logs with advertised savings
- [ ] Verify update DNS zone CNAMEs and HTTPS connections behave correctly for real clients
- [ ] Test restore/uninstall without deleting cache data

## Troubleshooting

```bash
sudo journalctl -u lancache -u lancache-bind9 -u lancache-metrics -n 100 --no-pager
sudo podman logs lancache --tail 80
sudo podman logs lancache-bind9 --tail 80
sudo systemctl daemon-reload
sudo systemctl cat lancache.service
sudo ausearch -m AVC -ts recent 2>/dev/null | tail -50
```

## v0.4 host maintenance checks

- [ ] `sudo ./install-auto-updates.sh` succeeds on Rocky/AlmaLinux 10.
- [ ] `systemctl list-timers --all 'lancache-host-*'` shows 00:15 and 01:00 America/New_York correctly (compare to `systemd-analyze calendar`).
- [ ] Confirm no other automatic DNF timer is active.
- [ ] `sudo dnf needs-restarting -r` provides a valid 0/1 exit status and meaningful message.
- [ ] `sudo journalctl -u lancache-host-update -u lancache-host-reboot --no-pager` records maintenance decisions.
- [ ] Observe a successful maintenance night, including DNS and cache service recovery if a reboot is required.
- [ ] Ensure change management allows automatic package upgrades and a conditional 01:00 host reboot.
- [ ] Disable using `sudo ./disable-auto-updates.sh` if the policy is inappropriate.
