"""UTC time bucket regression tests for Cockpit traffic chart."""
import importlib.util
import sqlite3
import unittest
from datetime import datetime, timezone
from pathlib import Path

src=Path(__file__).resolve().parents[1]/'collector'/'collector.py'
spec=importlib.util.spec_from_file_location('chartcollector', src)
collector=importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)

class TestChart(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.executescript('''CREATE TABLE hourly(hour TEXT,host TEXT,status TEXT,requests INTEGER,
           served INTEGER,origin INTEGER,saved INTEGER);''')
        self.now=datetime(2026,12,10,21,59,tzinfo=timezone.utc)
    def tearDown(self):self.db.close()
    def add(self,hour,saved,origin):
        self.db.execute('INSERT INTO hourly VALUES(?,?,?,?,?,?,?)',(hour,'example.org','HIT',1,saved,origin,saved))
    def test_hourly_24_buckets_zero_filled(self):
        self.add('2026-12-10T21:00:00Z',100,40)
        s=collector.report(self.db,self.now)['periods']['24h']
        self.assertEqual(len(s['buckets']),24)
        self.assertEqual(s['buckets'][-1]['label'],'21:00')
        self.assertEqual(s['buckets'][-1]['saved_bytes'],100)
        self.assertEqual(s['buckets'][-2]['saved_bytes'],0)
        self.assertEqual(s['bucket_unit'],'hour')
        self.assertEqual(s['saved_bytes'],100)
    def test_week_daily_aggregation(self):
        self.add('2026-12-09T10:00:00Z',100,10)
        self.add('2026-12-09T13:00:00Z',200,20)
        s=collector.report(self.db,self.now)['periods']['7d']
        self.assertEqual(len(s['buckets']),7)
        self.assertEqual(s['bucket_unit'],'day')
        self.assertEqual(s['buckets'][-2]['saved_bytes'],300)
        self.assertEqual(s['buckets'][-2]['origin_bytes'],30)
    def test_all_month_aggregation(self):
        self.add('2026-11-30T10:00:00Z',100,10)
        self.add('2026-12-01T13:00:00Z',200,20)
        s=collector.report(self.db,self.now)['periods']['all']
        self.assertEqual([b['label'] for b in s['buckets']],['Nov 2026','Dec 2026'])
        self.assertEqual([b['saved_bytes'] for b in s['buckets']],[100,200])
    def test_empty_data(self):
        data=collector.report(self.db,self.now)['periods']
        self.assertEqual(len(data['24h']['buckets']),24)
        self.assertEqual(len(data['7d']['buckets']),7)
        self.assertEqual(data['all']['buckets'],[])
    def test_old_history_excluded_from_recent(self):
        self.add('2026-11-01T12:00:00Z',900,90)
        self.assertEqual(collector.report(self.db,self.now)['periods']['24h']['saved_bytes'],0)
        self.assertEqual(collector.report(self.db,self.now)['periods']['7d']['saved_bytes'],0)
        self.assertEqual(collector.report(self.db,self.now)['periods']['all']['saved_bytes'],900)

if __name__ == '__main__':unittest.main()
