# Changelog

## v0.4.0 — Optional scheduled host maintenance (pilot)

- Added two DST-aware Eastern systemd timers: host package updates at 00:15 and reboot-required check at 01:00.
- Reboot guard enforces 01:00–01:10 ET, and no reboot when no upgrade restart is required.
- Added shared nonblocking lock, conflicting-timer detection, install/disable scripts, and operator notes.
- Does **not** automatically update Nginx/BIND container images or upstream source.


## v0.3.0 — Rocky Linux 10 Cockpit chart fix (pilot)

- Fixed graph rendering: separate cache HIT and origin bars (not visually stacked as solid bands).
- Added UTC timestamps and horizontal scale labels.
- Zero-filled 24 hourly buckets, aggregated seven UTC calendar days, and grouped all-time monthly data.
- Added collector regression tests for time-series grouping and empty periods.
- Updated in-place Cockpit upgrade instructions; no change to Podman Quadlets or Nginx/BIND9 configuration.

## v0.2.0 — Rocky Linux 10 pilot

- Rootful Podman + Quadlet, BIND9, Nginx LANCache, Cockpit dashboard, and SQLite collector.
- Hostname-aware cache keys by default, EL10 images, SELinux-compatible layout.
