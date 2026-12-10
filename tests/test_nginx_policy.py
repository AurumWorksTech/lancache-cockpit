import unittest
from pathlib import Path

class CachePolicyTests(unittest.TestCase):
    def test_upstream_rules_have_expected_anchor(self):
        # Tests the intended transformation against a copy of upstream when present.
        path=Path(__file__).resolve().parents[1]/'upstream/etc/nginx/nginx.conf'
        if not path.exists(): self.skipTest('upstream checked out at deploy time')
        conf=path.read_text()
        self.assertIn('proxy_cache_key "$request_method|$uri|$slice_range";',conf)

if __name__=='__main__': unittest.main()
