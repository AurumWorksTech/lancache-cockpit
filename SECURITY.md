# Security

This stack is intended for a **trusted LAN**. Never expose BIND9 recursive DNS or the Cockpit interface to the public Internet. Restrict ports 53/80/443 to permitted client segments, and port 9090 to administrators. Maintain SELinux enforcing and limit access to Cockpit accounts.

Report security concerns privately to the repository maintainer rather than filing public issues with reproduction details that include private infrastructure. No dedicated vulnerability-reporting address is published in this release candidate.

The user must review host maintenance timers before enabling unattended updates and reboots. The metrics figures are estimates from Nginx logs, not audited network counters.
