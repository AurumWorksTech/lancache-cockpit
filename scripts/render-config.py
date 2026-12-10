#!/usr/bin/env python3
"""Safely validate and render fixed Quadlet templates from simple .env fields."""
import ipaddress
import os
import re
import sys
from pathlib import Path

FIELDS = {'CACHE_IP', 'CACHE_BIND_IP', 'DNS_BIND_IP', 'DNS_FORWARDERS', 'NGINX_UPSTREAM_DNS', 'AGGRESSIVE_SHARED_CACHE_KEY'}

def read_env(path):
    result = {}
    for i, line in enumerate(path.read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('#'): continue
        if '=' not in line: raise ValueError(f'.env line {i}: expected KEY=VALUE')
        key, value = line.split('=', 1)
        key = key.strip()
        if key not in FIELDS or key in result: raise ValueError(f'.env line {i}: unknown or duplicate key {key}')
        result[key] = value.strip()
    def ip(key, default=None):
        val = result.get(key, default)
        if not val: raise ValueError(f'{key} is required')
        addr = ipaddress.IPv4Address(val)
        docs = [ipaddress.IPv4Network(x) for x in ('192.0.2.0/24','198.51.100.0/24','203.0.113.0/24')]
        if addr.is_multicast or addr.is_unspecified or addr.is_loopback or addr.is_reserved or addr.is_link_local or any(addr in net for net in docs):
            raise ValueError(f'{key} must be a routable IPv4 address')
        return str(addr)
    host = ip('CACHE_IP')
    a = ip('CACHE_BIND_IP', host)
    b = ip('DNS_BIND_IP', host)
    fwds = result.get('DNS_FORWARDERS', '1.1.1.1; 1.0.0.1;')
    vals = [x.strip() for x in fwds.split(';') if x.strip()]
    if not 1 <= len(vals) <= 4: raise ValueError('DNS_FORWARDERS must list 1-4 IP addresses separated by semicolons')
    for v in vals: ipaddress.IPv4Address(v)
    dns = result.get('NGINX_UPSTREAM_DNS', '8.8.8.8 8.8.4.4').split()
    if not 1 <= len(dns) <= 4: raise ValueError('NGINX_UPSTREAM_DNS requires 1-4 space-separated IP addresses')
    for v in dns: ipaddress.IPv4Address(v)
    shared = result.get('AGGRESSIVE_SHARED_CACHE_KEY', 'false').lower()
    if shared not in ('true', 'false'): raise ValueError('AGGRESSIVE_SHARED_CACHE_KEY must be true or false')
    return {'CACHE_IP':host,'CACHE_BIND_IP':a,'DNS_BIND_IP':b,'DNS_FORWARDERS':'; '.join(vals) + ';', 'NGINX_UPSTREAM_DNS':' '.join(dns), 'AGGRESSIVE_SHARED_CACHE_KEY':shared}

def render(root, cfg):
    if re.search(r'[\s%]', str(root)): raise ValueError('Project directory path must not contain whitespace or %')
    out = Path('/etc/containers/systemd')
    out.mkdir(parents=True, exist_ok=True)
    templates = [('lancache.container.in','lancache.container'),('lancache-bind9.container.in','lancache-bind9.container')]
    for src, target in templates:
        data = (root/'quadlet'/src).read_text()
        for name, value in {**cfg,'PROJECT_DIR':str(root)}.items():
            data = data.replace('__'+name+'__',value)
        (out/target).write_text(data)
        (out/target).chmod(0o644)
    # The upstream's intentionally shared cache key omits hostname. Default to
    # host-aware keys to prevent a cross-host cache collision.
    conf = (root/'upstream/etc/nginx/nginx.conf').read_text()
    conf = conf.replace('resolver 8.8.8.8 8.8.4.4 ipv6=off;', 'resolver '+cfg['NGINX_UPSTREAM_DNS']+' ipv6=off;')
    if cfg['AGGRESSIVE_SHARED_CACHE_KEY'] == 'false':
        conf = conf.replace('proxy_cache_key "$request_method|$uri|$slice_range";', 'proxy_cache_key "$request_method|$host$uri|$slice_range";')
    (root/'generated').mkdir(parents=True, exist_ok=True)
    (root/'generated/nginx.conf').write_text(conf)
    Path('/etc/lancache-podman/dns.env').write_text('CACHE_IP='+cfg['CACHE_IP']+'\nDNS_FORWARDERS='+cfg['DNS_FORWARDERS']+'\n')
    Path('/etc/lancache-podman/dns.env').chmod(0o600)

if __name__ == '__main__':
    root = Path(sys.argv[1]).resolve()
    try:
        cfg = read_env(root/'.env')
        if '--validate-only' not in sys.argv: render(root,cfg)
        print('Validated configuration for '+cfg['CACHE_IP'])
    except (ValueError,OSError) as e:
        sys.exit(f'Configuration error: {e}')
