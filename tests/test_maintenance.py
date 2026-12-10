"""Offline validation of host update/reboot scheduling invariants."""
from pathlib import Path
import re
import unittest

BASE = Path(__file__).resolve().parent.parent / 'maintenance'


class MaintenanceTests(unittest.TestCase):
    def test_eastern_timezone_and_times(self):
        for name, time in [('lancache-host-update', '00:15:00'),
                           ('lancache-host-reboot', '01:00:00')]:
            config = (BASE / f'{name}.timer').read_text()
            self.assertIn(f'OnCalendar=*-*-* {time} America/New_York', config)
            self.assertIn('Persistent=false', config)
            self.assertIn('RandomizedDelaySec=0', config)

    def test_reboot_is_conditional_and_guarded(self):
        script = (BASE / 'reboot-if-needed.sh').read_text()
        self.assertIn('TZ=America/New_York', script)
        self.assertIn('dnf needs-restarting -r', script)
        self.assertIn("grep -qi 'reboot is required'", script)
        self.assertIn('flock -n 9', script)
        self.assertIn('/usr/bin/systemctl reboot', script)

    def test_update_and_reboot_share_lock(self):
        for name in ['update-host.sh', 'reboot-if-needed.sh']:
            script = (BASE / name).read_text()
            self.assertIn('/run/lancache-host-maintenance.lock', script)
            self.assertIn('flock -n 9', script)

    def test_installer_refuses_competing_timers(self):
        installer = (BASE.parent / 'install-auto-updates.sh').read_text()
        self.assertIn('dnf-automatic.timer', installer)
        self.assertIn('dnf-automatic-install.timer', installer)
        self.assertIn('dnf5-automatic.timer', installer)
        self.assertIn('dnf-plugins-core', installer)

if __name__ == '__main__':
    unittest.main()
