#!/usr/bin/env python3
"""SQLite-backed, incremental nginx log aggregation for a Cockpit page.

Only aggregate data (no client IP addresses or raw URLs) leaves this process.
"""
import json
import os
import re
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

LOG_PATH = Path(os.environ.get('ACCESS_LOG', '/var/log/nginx/access.log'))
DB_PATH = Path(os.environ.get('DATABASE', '/var/lib/lancache-cockpit/cache_stats.sqlite3'))
SNAPSHOT = Path(os.environ.get('SNAPSHOT', '/var/lib/lancache-cockpit/summary.json'))
POLL = max(1, int(os.environ.get('POLL_SECONDS', '5')))
HTTP_RE = re.compile(r'"(?:GET|HEAD|POST|PUT|PATCH|DELETE|OPTIONS) [^"\r\n]* HTTP/[^"\r\n]+"\s+(\d{3})\s+(\d+)\s+')
HOST_RE = re.compile(r'\s"([A-Za-z0-9._:-]+)"\s+sn=')
CACHE_RE = re.compile(r'\bcs=(HIT|MISS|BYPASS|EXPIRED|STALE|UPDATING|REVALIDATED|-)($|\s)')
UPSTREAM_RE = re.compile(r'\bul="([0-9., -]+)"')
DATE_RE = re.compile(r'\[([^\]]+)\]')


def parse(line):
    req, cache, date = HTTP_RE.search(line), CACHE_RE.search(line), DATE_RE.search(line)
    if not all((req, cache, date)):
        return None
    try:
        moment = datetime.strptime(date.group(1), '%d/%b/%Y:%H:%M:%S %z').astimezone(timezone.utc)
    except ValueError:
        return None
    host_match = HOST_RE.search(line)
    host = host_match.group(1).lower()[:253] if host_match else '(unknown)'
    status, body_bytes = cache.group(1), int(req.group(2))
    upstream = UPSTREAM_RE.search(line)
    origin = sum(int(v) for v in re.findall(r'\d+', upstream.group(1))) if upstream else 0
    # HTTP HIT body bytes approximate origin bandwidth avoided; no TLS/headers adjustment.
    saved = body_bytes if status in ('HIT', 'STALE', 'UPDATING') and not line.split('\"', 2)[1].startswith('HEAD ') else 0
    return (moment.strftime('%Y-%m-%dT%H:00:00Z'), host, status, body_bytes, origin, saved)


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=30)
    db.execute('PRAGMA journal_mode=WAL')
    db.execute('PRAGMA busy_timeout=30000')
    db.executescript('''
    CREATE TABLE IF NOT EXISTS hourly (
      hour TEXT NOT NULL, host TEXT NOT NULL, status TEXT NOT NULL,
      requests INTEGER NOT NULL DEFAULT 0,
      served INTEGER NOT NULL DEFAULT 0,
      origin INTEGER NOT NULL DEFAULT 0,
      saved INTEGER NOT NULL DEFAULT 0,
      PRIMARY KEY(hour,host,status)
    );
    CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    ''')
    return db


def ingest(db, max_bytes=4_000_000):
    try:
        stat = LOG_PATH.stat()
    except FileNotFoundError:
        return 0
    source = f'{stat.st_dev}:{stat.st_ino}'
    old_source = db.execute("SELECT value FROM state WHERE key='source'").fetchone()
    old_pos = db.execute("SELECT value FROM state WHERE key='offset'").fetchone()
    position = int(old_pos[0]) if old_pos else 0
    if not old_source or old_source[0] != source or stat.st_size < position:
        position = 0
    grouped = {}
    count = 0
    with LOG_PATH.open('rb') as fh:
        fh.seek(position)
        total = 0
        while total < max_bytes:
            begin = fh.tell()
            line = fh.readline()
            if not line:
                break
            if not line.endswith(b'\n'):
                fh.seek(begin)
                break
            total += len(line)
            item = parse(line.decode('utf-8', errors='replace'))
            if not item:
                continue
            hour, host, status, served, origin, saved = item
            key = (hour, host, status)
            row = grouped.setdefault(key, [0, 0, 0, 0])
            row[0] += 1
            row[1] += served
            row[2] += origin
            row[3] += saved
            count += 1
        next_pos = fh.tell()
    with db:
        for (hour, host, status), row in grouped.items():
            db.execute('''INSERT INTO hourly(hour,host,status,requests,served,origin,saved)
                          VALUES(?,?,?,?,?,?,?) ON CONFLICT(hour,host,status) DO UPDATE SET
                          requests=requests+excluded.requests,
                          served=served+excluded.served,
                          origin=origin+excluded.origin,
                          saved=saved+excluded.saved''', (hour,host,status,*row))
        db.execute("INSERT OR REPLACE INTO state(key,value) VALUES('source',?)", (source,))
        db.execute("INSERT OR REPLACE INTO state(key,value) VALUES('offset',?)", (str(next_pos),))
    return count


def chart_buckets(db, name, now):
    '''Time-aligned, zero-filled chart data in UTC.

    24h: 24 hourly buckets ending in the current hour.
    7d: 7 calendar-day buckets ending today.
    all: one bucket per UTC calendar month, covering all tracked records.
    '''
    if name == '24h':
        end = now.replace(minute=0, second=0, microsecond=0)
        starts = [end - timedelta(hours=i) for i in range(23, -1, -1)]
        bucket_format, label_format, unit = '%Y-%m-%dT%H', '%H:%M', 'hour'
    elif name == '7d':
        end = now.replace(hour=0, minute=0, second=0, microsecond=0)
        starts = [end - timedelta(days=i) for i in range(6, -1, -1)]
        bucket_format, label_format, unit = '%Y-%m-%d', '%a %d', 'day'
    else:
        oldest = db.execute('SELECT MIN(hour) FROM hourly').fetchone()[0]
        if not oldest:
            return [], 'month'
        first = datetime.strptime(oldest, '%Y-%m-%dT%H:00:00Z').replace(tzinfo=timezone.utc)
        start_year, start_month = first.year, first.month
        end_year, end_month = now.year, now.month
        total_months = max(1, (end_year-start_year)*12 + end_month-start_month + 1)
        starts = [datetime(start_year+(start_month-1+i)//12,
                           (start_month-1+i)%12+1, 1, tzinfo=timezone.utc)
                  for i in range(total_months)]
        bucket_format, label_format, unit = '%Y-%m', '%b %Y', 'month'

    if not starts:
        return [], unit
    # Query only the tracked window. Avoid per-bucket queries for larger histories.
    first_hour = starts[0].strftime('%Y-%m-%dT%H:00:00Z')
    rows = db.execute('''SELECT hour, SUM(saved), SUM(origin) FROM hourly
                         WHERE hour >= ? GROUP BY hour ORDER BY hour''', (first_hour,)).fetchall()
    data = {}
    for hour, saved, origin in rows:
        key = hour[:13] if name == '24h' else hour[:10] if name == '7d' else hour[:7]
        entry = data.setdefault(key, [0, 0])
        entry[0] += saved or 0
        entry[1] += origin or 0
    return ([{'label': start.strftime(label_format),
              'start': start.isoformat().replace('+00:00', 'Z'),
              'saved_bytes': data.get(start.strftime(bucket_format), [0, 0])[0],
              'origin_bytes': data.get(start.strftime(bucket_format), [0, 0])[1]}
             for start in starts], unit)


def report(db, now=None):
    now = now or datetime.now(timezone.utc)
    result = {'generated_at': now.strftime('%Y-%m-%d %H:%M:%S UTC'), 'periods': {}}
    for name, hours in [('24h',24),('7d',168),('all',None)]:
        # Calendar-aligned grouping above must also include the entire current day
        # for the 7d view. For 24h, start from the earliest displayed hour.
        if name == '24h':
            start = now.replace(minute=0,second=0,microsecond=0)-timedelta(hours=23)
            cutoff = start.strftime('%Y-%m-%dT%H:00:00Z')
        elif name == '7d':
            start = now.replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=6)
            cutoff = start.strftime('%Y-%m-%dT%H:00:00Z')
        else:
            cutoff = None
        where = 'WHERE hour >= ?' if cutoff else ''
        params = (cutoff,) if cutoff else ()
        totals = db.execute(f'''SELECT COALESCE(SUM(requests),0),
          COALESCE(SUM(CASE WHEN status='HIT' THEN requests ELSE 0 END),0),
          COALESCE(SUM(served),0), COALESCE(SUM(origin),0), COALESCE(SUM(saved),0)
          FROM hourly {where}''', params).fetchone()
        domains = db.execute(f'''SELECT host,SUM(saved),SUM(CASE WHEN status='HIT' THEN requests ELSE 0 END)
          FROM hourly {where} GROUP BY host HAVING SUM(saved)>0 ORDER BY SUM(saved) DESC LIMIT 10''',params).fetchall()
        buckets, bucket_unit = chart_buckets(db, name, now)
        result['periods'][name] = {
          'requests': totals[0], 'hits': totals[1], 'served_bytes': totals[2],
          'origin_bytes': totals[3], 'saved_bytes': totals[4],
          'buckets': buckets, 'bucket_unit': bucket_unit, 'timezone': 'UTC',
          'domains': [{'host':x,'saved_bytes':y,'hits':z} for x,y,z in domains]
        }
    return result


def write_snapshot(data):
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    tmp = SNAPSHOT.with_suffix('.tmp')
    with tmp.open('w', encoding='utf-8') as fh:
        json.dump(data, fh, separators=(',',':'))
        fh.write('\n')
    os.chmod(tmp, 0o644)
    os.replace(tmp, SNAPSHOT)


def main():
    db = connect()
    while True:
        try:
            count = ingest(db)
            write_snapshot(report(db))
            if count:
                continue  # catch up without sleeping
        except (sqlite3.Error, OSError, ValueError) as exc:
            print('collector error:', exc, flush=True)
        time.sleep(POLL)


if __name__ == '__main__':
    main()
