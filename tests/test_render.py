import importlib.util, tempfile, unittest
from pathlib import Path
p = Path(__file__).resolve().parents[1] / 'scripts' / 'render-config.py'
spec = importlib.util.spec_from_file_location('render_config',p)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
class ValidateConfig(unittest.TestCase):
    def test_accepts_private_lan(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'.env';f.write_text('CACHE_IP=10.1.74.10\nDNS_FORWARDERS=1.1.1.1; 9.9.9.9;\n')
            self.assertEqual(mod.read_env(f)['DNS_BIND_IP'],'10.1.74.10')
            self.assertEqual(mod.read_env(f)['AGGRESSIVE_SHARED_CACHE_KEY'],'false')
    def test_rejects_injection_and_example_address(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'.env'
            for s in ['CACHE_IP=192.0.2.50','CACHE_IP=$(touch /tmp/hacked)','CACHE_IP=10.1.1.5\nMORE=hi','CACHE_IP=10.1.1.5\nDNS_FORWARDERS=1.1.1.1; bad;']:
                f.write_text(s+'\n')
                with self.assertRaises(ValueError): mod.read_env(f)
if __name__=='__main__': unittest.main()
