import hashlib
import io
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import desktop_updates as updates


DATA = b'MZ' + b'new HALO build' * 100
DIGEST = hashlib.sha256(DATA).hexdigest()
URL = 'https://github.com/Adhyan-25/halo-adaptive-runtime/releases/download/desktop-v0.4.0/HALO.exe'


def release(version='0.4.0'):
    return {'tag_name': 'desktop-v' + version, 'draft': False, 'prerelease': False,
            'assets': [{'name': 'HALO.exe', 'browser_download_url': URL,
                        'size': len(DATA), 'digest': 'sha256:' + DIGEST}]}


class Response(io.BytesIO):
    def geturl(self):
        return 'https://release-assets.githubusercontent.com/test/HALO.exe'


class UpdateTests(unittest.TestCase):
    def test_selects_new_version_numerically(self):
        self.assertTrue(updates.release_info(release('0.10.0'), '0.3.0')['available'])
        self.assertFalse(updates.release_info(release('0.3.0'), '0.3.0')['available'])
        self.assertFalse(updates.release_info(release('0.2.0'), '0.3.0')['available'])

    def test_rejects_untrusted_url_and_unverified_asset(self):
        for field, value in [('browser_download_url', 'https://evil.example/HALO.exe'),
                             ('browser_download_url', URL.replace('https:', 'http:')),
                             ('digest', None), ('size', 500_000_000)]:
            payload = release()
            payload['assets'][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                updates.release_info(payload, '0.3.0')

    def test_rejects_draft_and_prerelease(self):
        for field in ['draft', 'prerelease']:
            payload = release()
            payload[field] = True
            with self.assertRaises(ValueError):
                updates.release_info(payload, '0.3.0')

    def test_download_verifies_bytes_and_size(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'HALO.exe'
            with patch.object(updates, 'urlopen', return_value=Response(DATA)):
                updates.download_release(updates.release_info(release(), '0.3.0'), target)
            self.assertEqual(target.read_bytes(), DATA)

    def test_corrupt_or_truncated_download_is_not_kept(self):
        for content in [b'MZwrong', DATA[:-1], b'MZ' + b'x' * (len(DATA) - 2)]:
            with tempfile.TemporaryDirectory() as folder:
                target = Path(folder) / 'HALO.exe'
                with patch.object(updates, 'urlopen', return_value=Response(content)):
                    with self.assertRaises(ValueError):
                        updates.download_release(updates.release_info(release(), '0.3.0'), target)
                self.assertFalse(target.exists())

    def test_replacement_keeps_backup_and_retries_file_lock(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            target, staged, backup = [folder / name for name in ['HALO.exe', 'new.exe', 'old.bak']]
            target.write_bytes(b'old HALO')
            staged.write_bytes(DATA)
            real_replace = updates.os.replace
            attempts = []
            def replace(source, destination):
                attempts.append(1)
                if len(attempts) == 1:
                    raise PermissionError('one-file parent is still exiting')
                real_replace(source, destination)
            with patch.object(updates.os, 'replace', side_effect=replace), patch.object(updates.time, 'sleep'):
                updates.install_staged(staged, target, backup, DIGEST, attempts=3)
            self.assertEqual(target.read_bytes(), DATA)
            self.assertEqual(backup.read_bytes(), b'old HALO')
            self.assertEqual(len(attempts), 2)

    def test_failed_replacement_preserves_old_executable(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            target, staged, backup = [folder / name for name in ['HALO.exe', 'new.exe', 'old.bak']]
            target.write_bytes(b'old HALO')
            staged.write_bytes(DATA)
            with patch.object(updates.os, 'replace', side_effect=PermissionError), patch.object(updates.time, 'sleep'):
                with self.assertRaises(PermissionError):
                    updates.install_staged(staged, target, backup, DIGEST, attempts=2)
            self.assertEqual(target.read_bytes(), b'old HALO')

    def wait_for_state(self, manager, state):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if manager.snapshot()['state'] == state:
                return manager.snapshot()
            time.sleep(.01)
        self.fail('Update manager did not reach ' + state)

    def test_background_check_reports_up_to_date(self):
        with tempfile.TemporaryDirectory() as folder:
            manager = updates.UpdateManager('0.4.0', None, Path(folder), lambda: None)
            with patch.object(updates, 'urlopen', return_value=Response(json.dumps(release()).encode())):
                manager.check()
                state = self.wait_for_state(manager, 'up_to_date')
            self.assertEqual(state['current_version'], '0.4.0')
            self.assertIsNotNone(state['checked_at'])

    def test_concurrent_checks_share_one_request(self):
        with tempfile.TemporaryDirectory() as folder:
            entered, release_request = threading.Event(), threading.Event()
            def open_response(*args, **kwargs):
                entered.set()
                release_request.wait(2)
                return Response(json.dumps(release()).encode())
            manager = updates.UpdateManager('0.3.0', None, Path(folder), lambda: None)
            with patch.object(updates, 'urlopen', side_effect=open_response) as opener:
                manager.check()
                self.assertTrue(entered.wait(2))
                self.assertEqual(manager.check()['state'], 'checking')
                self.assertEqual(opener.call_count, 1)
                release_request.set()
                self.wait_for_state(manager, 'available')

    def test_failed_download_keeps_app_open_and_old_file(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            target = folder / 'HALO.exe'
            target.write_bytes(b'old HALO')
            close = unittest.mock.Mock()
            manager = updates.UpdateManager('0.3.0', target, folder / 'Updates', close)
            manager.release = updates.release_info(release(), '0.3.0')
            manager.set_state(state='available')
            with patch.object(updates, 'urlopen', return_value=Response(b'corrupt')), patch.object(updates.logging, 'exception'):
                manager._install(manager.release)
            close.assert_not_called()
            self.assertEqual(target.read_bytes(), b'old HALO')
            self.assertEqual(manager.snapshot()['state'], 'available')
            self.assertIsNotNone(manager.snapshot()['error'])

    def test_failed_restart_restores_previous_binary(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            cache = folder / 'Updates' / 'attempt'
            cache.mkdir(parents=True)
            target = folder / 'HALO.exe'
            target.write_bytes(b'old HALO')
            (cache / 'HALO.exe').write_bytes(DATA)
            config = cache / 'update.json'
            config.write_text(json.dumps({'target': str(target), 'sha256': DIGEST, 'pid': 123}))
            with patch.object(updates, 'wait_for_process'), patch.object(updates.logging, 'exception'):
                with patch.object(updates.subprocess, 'Popen', side_effect=[OSError('cannot start'), unittest.mock.Mock()]):
                    updates.apply_update(config)
            self.assertEqual(target.read_bytes(), b'old HALO')
            self.assertTrue((folder / 'Updates' / 'last-error.txt').exists())


if __name__ == '__main__':
    unittest.main()
