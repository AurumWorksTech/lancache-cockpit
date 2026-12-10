import importlib.util
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / 'collector' / 'collector.py'
spec = importlib.util.spec_from_file_location('collector', SRC)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

LOGS = [
'10.1.74.121 - - [03/Dec/2026:18:14:18 +0000] "GET /edgedl/x.crx3 HTTP/1.1" 200 482438 "-" "Chrome" "-" "edgedl.me.gvt1.com" sn="tlu.dl.delivery.mp.microsoft.com" rt=0.146 ua="34.104.35.123:80" us="200" ut="0.136" ul="482438" cs=MISS\n',
'10.1.74.119 - - [03/Dec/2026:18:14:28 +0000] "GET /edgedl/x.crx3 HTTP/1.1" 200 482438 "-" "Chrome" "-" "edgedl.me.gvt1.com" sn="tlu.dl.delivery.mp.microsoft.com" rt=0.058 ua="-" us="-" ut="-" ul="-" cs=HIT\n',
'10.1.48.102 - - [03/Dec/2026:18:14:59 +0000] "GET /filestreamingservice/files/a HTTP/1.1" 206 1120 "-" "Microsoft BITS/7.8" "-" "msedge.b.tlu.dl.delivery.mp.microsoft.com" sn="tlu.dl.delivery.mp.microsoft.com" rt=0.039 ua="23.210.73.204:80" us="206" ut="0.040" ul="3673" cs=MISS\n',
'HTTPS [03/Dec/2026:18:14:00 +0000] 10.1.1.1 TCP example.com:443 200\n',
]

class TestCollector(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(mod.parse(LOGS[0])[1:], ('edgedl.me.gvt1.com', 'MISS',482438,482438,0))
        self.assertEqual(mod.parse(LOGS[1])[1:], ('edgedl.me.gvt1.com', 'HIT',482438,0,482438))
        self.assertEqual(mod.parse(LOGS[2])[1:], ('msedge.b.tlu.dl.delivery.mp.microsoft.com','MISS',1120,3673,0))
        self.assertIsNone(mod.parse(LOGS[3]))
    def test_incremental_snapshot_and_rotation(self):
        with tempfile.TemporaryDirectory() as temp:
            tmp=Path(temp)
            mod.LOG_PATH=tmp/'access.log';mod.DB_PATH=tmp/'stats.sqlite3';mod.SNAPSHOT=tmp/'summary.json'
            mod.LOG_PATH.write_text(''.join(LOGS))
            db=mod.connect()
            self.assertEqual(mod.ingest(db),3)
            self.assertEqual(mod.ingest(db),0)
            now=datetime(2026,12,3,18,20,tzinfo=timezone.utc)
            stats=mod.report(db,now)['periods']['24h']
            self.assertEqual(stats['requests'],3)
            self.assertEqual(stats['hits'],1)
            self.assertEqual(stats['saved_bytes'],482438)
            self.assertEqual(stats['origin_bytes'],486111)
            self.assertEqual(stats['domains'][0]['host'],'edgedl.me.gvt1.com')
            mod.write_snapshot({'periods':{'24h':stats}})
            self.assertIn('482438',mod.SNAPSHOT.read_text())
            self.assertNotIn('10.1.74.',mod.SNAPSHOT.read_text())
            (tmp/'access.log').rename(tmp/'old.log')
            mod.LOG_PATH.write_text(LOGS[1])
            self.assertEqual(mod.ingest(db),1)
            self.assertEqual(mod.report(db,now)['periods']['24h']['hits'],2)
            db.close()

if __name__ == '__main__': unittest.main()
