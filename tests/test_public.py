from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import demo
import incremental
import install_fingerprint


class PublicBuildTests(unittest.TestCase):
    def test_demo_never_scans_session_files(self):
        with patch('pathlib.Path.open', side_effect=AssertionError('unexpected file access')):
            data = demo.demo_report()
        self.assertEqual(data['meta']['mode'], 'demo')
        self.assertEqual(len({r['taskId'] for r in data['records']}), 12)
        self.assertTrue(data['supplement']['review'])
        self.assertFalse(any(r['model']=='codex-auto-review' for r in data['records']))

    def test_optional_installer_refuses_unverified_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / 'vendor'
            with self.assertRaises(ValueError):
                install_fingerprint.install(b'bad archive', dest)
            self.assertFalse(dest.exists())

    def test_clean_home(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.dict('os.environ', CODEX_HOME=d+'/empty', XDG_CACHE_HOME=d+'/cache'):
                data = incremental.report()
            self.assertEqual(data['records'], [])
            self.assertIsNone(data['quota'])
            self.assertFalse(data['supplement']['background'])
            self.assertTrue(list(Path(d,'cache','codex-lens').glob('*/ledger-v3.sqlite')))

    @unittest.skipUnless(sys.platform.startswith('linux'), 'Linux application menu')
    def test_desktop_entry_uses_selected_checkout(self):
        import shortcut
        entry = shortcut.desktop_entry(Path('/tmp/demo folder/50%'))
        self.assertIn('Exec="/tmp/demo folder/50%%/launch"', entry)
        self.assertIn('StartupWMClass=CodexLens', entry)
        with self.assertRaises(ValueError):
            shortcut.desktop_entry(Path('/tmp/one\nTwo'))
