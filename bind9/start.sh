#!/bin/sh
set -eu
: "${CACHE_IP:?CACHE_IP must be set}"
case "$CACHE_IP" in
  *[!0-9.]*|'') echo 'CACHE_IP must be an IPv4 address' >&2; exit 1 ;;
esac
# Allow privately addressed clients only. Restrict further at host/network firewall.
cat > /etc/named.conf <<CONFIG
options {
    directory "/var/cache/bind";
    listen-on port 53 { any; };
    listen-on-v6 { none; };
    recursion yes;
    allow-query { localhost; 10.0.0.0/8; 172.16.0.0/12; 192.168.0.0/16; };
    allow-recursion { localhost; 10.0.0.0/8; 172.16.0.0/12; 192.168.0.0/16; };
    forward only;
    forwarders { ${DNS_FORWARDERS:-1.1.1.1; 9.9.9.9;} };
    dnssec-validation auto;
};
CONFIG
# Every intercepted zone has an apex and wildcard address.
for domain in \
    download.windowsupdate.com \
    tlu.dl.delivery.mp.microsoft.com \
    officecdn.microsoft.com \
    officecdn.microsoft.com.edgesuite.net \
    dl.google.com \
    gvt1.com \
    ardownload.adobe.com \
    ccmdl.adobe.com \
    agsupdate.adobe.com
do
    zonefile="/var/named/db.${domain}"
    cat > "$zonefile" <<ZONE
\$TTL 60
@ IN SOA ns.lancache.local. hostmaster.lancache.local. ( 2026110501 3600 600 86400 60 )
@ IN NS ns.lancache.local.
@ IN A ${CACHE_IP}
* IN A ${CACHE_IP}
ZONE
    printf 'zone "%s" { type primary; file "%s"; };\n' "$domain" "$zonefile" >> /etc/named.conf
done
chown named:named /var/named/db.*
named-checkconf -z /etc/named.conf
exec /usr/sbin/named -g -u named -c /etc/named.conf
