import base64
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import parse_qs
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import github_auth


class FakeResponse:
    def __init__(self, value):
        self.data = json.dumps(value).encode()

    def read(self, size=-1):
        return self.data if size < 0 else self.data[:size]


class FakeConnection:
    def close(self):
        pass


def test_protector(data, decrypt=False):
    if decrypt:
        if not data.startswith(b'TEST:'):
            raise ValueError('bad test envelope')
        return base64.b64decode(data[5:])
    return b'TEST:' + base64.b64encode(data)


class GitHubAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.auth = github_auth.GitHubAuth(self.root, protector=test_protector, windows_only=False)
        self.auth.configure('Iv23f8doAlphaNumer1c')
        self.requests = []
        self.token_responses = []

        def connect(url, method='GET', body=None, headers=None):
            self.requests.append((url, method, body, headers or {}))
            if url == github_auth.DEVICE_URL:
                payload = {'device_code': 'D' * 40, 'user_code': 'ABCD-EFGH', 'verification_uri': 'https://github.com/login/device', 'interval': 5, 'expires_in': 900}
            elif url == github_auth.TOKEN_URL:
                payload = self.token_responses.pop(0) if self.token_responses else {'error': 'authorization_pending'}
            elif url == github_auth.USER_URL:
                payload = {'login': 'studio-owner'}
            else:
                raise AssertionError('Unexpected URL')
            return FakeConnection(), FakeResponse(payload)

        self.connect_patch = patch.object(github_auth, 'connect', side_effect=connect)
        self.connect_patch.start()
        self.addCleanup(self.connect_patch.stop)

    def tearDown(self):
        self.temp.cleanup()

    def start_and_ready_to_poll(self):
        result = self.auth.start()
        self.assertNotIn('device_code', result)
        self.assertEqual(result['user_code'], 'ABCD-EFGH')
        self.assertEqual(result['verification_uri'], 'https://github.com/login/device')
        self.auth.pending['next_poll_at'] = time.monotonic() - 1
        return result

    def test_missing_id_and_unsafe_client_id_fail_closed(self):
        self.auth.configure('')
        with self.assertRaises(ValueError):
            self.auth.start()
        with self.assertRaises(ValueError):
            self.auth.configure('ghp_NOT_A_CLIENT_ID')
        self.assertFalse(self.auth.credential_path.exists())

    def test_device_code_never_reaches_ui_and_polls_at_server_interval(self):
        result = self.auth.start()
        self.assertNotIn('device_code', result)
        self.assertEqual(self.auth.pending['interval'], 5)
        with self.assertRaisesRegex(ValueError, 'ثانیه دیگر'):
            self.auth.poll()
        url, method, body, _ = self.requests[0]
        self.assertEqual((url, method), (github_auth.DEVICE_URL, 'POST'))
        self.assertEqual(parse_qs(body.decode())['scope'], ['offline_access'])

    def test_pending_then_authorized_stores_only_encrypted_token(self):
        self.start_and_ready_to_poll()
        self.token_responses = [
            {'error': 'authorization_pending'},
            {'access_token': 'access-token-secret-value', 'refresh_token': 'refresh-token-secret-value', 'expires_in': 28800, 'refresh_token_expires_in': 15897600},
        ]
        first = self.auth.poll()
        self.assertEqual(first['state'], 'pending')
        self.auth.pending['next_poll_at'] = time.monotonic() - 1
        result = self.auth.poll()
        self.assertEqual(result['state'], 'authorized')
        self.assertEqual(result['login'], 'studio-owner')
        self.assertNotIn('access_token', result)
        self.assertNotIn('refresh_token', result)
        raw = self.auth.credential_path.read_bytes()
        self.assertNotIn(b'access-token-secret-value', raw)
        self.assertNotIn(b'refresh-token-secret-value', raw)
        status = self.auth.status()
        self.assertTrue(status['connected'])
        self.assertEqual(status['login'], 'studio-owner')
        self.assertNotIn('access_token', status)
        with self.assertRaisesRegex(ValueError, 'ابتدا اتصال محلی GitHub را قطع کن'):
            self.auth.configure('Iv23anotherclientid123')
        saved = self.auth._read_credentials()
        self.assertEqual(saved['access_token'], 'access-token-secret-value')
        self.assertEqual(saved['refresh_token'], 'refresh-token-secret-value')

    def test_slow_down_increases_interval_and_denial_clears_pending(self):
        self.start_and_ready_to_poll()
        self.token_responses = [{'error': 'slow_down'}]
        result = self.auth.poll()
        self.assertEqual(result, {'state': 'pending', 'interval': 10})
        self.auth.pending['next_poll_at'] = time.monotonic() - 1
        self.token_responses = [{'error': 'access_denied'}]
        self.assertEqual(self.auth.poll()['state'], 'denied')
        self.assertIsNone(self.auth.pending)

    def test_disconnecting_during_profile_lookup_cannot_restore_token(self):
        self.start_and_ready_to_poll()
        self.token_responses = [{'access_token': 'access-token-secret-value', 'expires_in': 3600}]
        original_connect = github_auth.connect

        def disconnect_during_user_lookup(url, method='GET', body=None, headers=None):
            if url == github_auth.USER_URL:
                self.auth.disconnect()
            return original_connect(url, method, body, headers)

        with patch.object(github_auth, 'connect', side_effect=disconnect_during_user_lookup):
            with self.assertRaisesRegex(ValueError, 'لغو شد'):
                self.auth.poll()
        self.assertFalse(self.auth.credential_path.exists())

    @unittest.skipIf(os.name == 'nt', 'This negative case applies only outside Windows.')
    def test_default_non_windows_login_is_blocked(self):
        auth = github_auth.GitHubAuth(self.root / 'windows-only')
        auth.configure('Iv23f8doAlphaNumer1c')
        with self.assertRaisesRegex(ValueError, 'فقط در بستهٔ ویندوز'):
            auth.start()

    @unittest.skipUnless(os.name == 'nt', 'Windows Device Flow test runs on the Windows CI runner.')
    def test_windows_device_flow_starts_without_saving_credentials(self):
        result = self.auth.start()
        self.assertNotIn('device_code', result)
        self.assertEqual(result['user_code'], 'ABCD-EFGH')
        self.assertTrue(self.auth.status()['device_flow_pending'])
        self.assertFalse(self.auth.credential_path.exists())
        self.assertEqual(self.requests[0][0], github_auth.DEVICE_URL)

    def test_logout_removes_local_token_but_keeps_public_client_id(self):
        self.start_and_ready_to_poll()
        self.token_responses = [{'access_token': 'access-token-secret-value', 'expires_in': 3600}]
        self.auth.poll()
        result = self.auth.disconnect()
        self.assertFalse(self.auth.credential_path.exists())
        self.assertIn('Settings', result['note'])
        self.assertEqual(self.auth._client_id(), 'Iv23f8doAlphaNumer1c')
        self.assertFalse(self.auth.status()['connected'])


if __name__ == '__main__':
    unittest.main()
