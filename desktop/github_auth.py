"""Optional GitHub App device login. No files are uploaded by this module."""
import json
import math
import os
import re
import threading
import time
import urllib.parse
from pathlib import Path

from cloud import protect
from transfer import connect

DEVICE_URL = 'https://github.com/login/device/code'
TOKEN_URL = 'https://github.com/login/oauth/access_token'
USER_URL = 'https://api.github.com/user'
CLIENT_ID_RE = re.compile(r'(?:Iv23[A-Za-z0-9]{8,124}|Iv1\.[A-Za-z0-9.]{8,124})')
LOGIN_RE = re.compile(r'[A-Za-z0-9-]{1,39}')


class GitHubAuth:
    """Stores only the public App Client ID in JSON; OAuth tokens are DPAPI-wrapped."""

    def __init__(self, state, protector=None, windows_only=True):
        self.state = Path(state)
        self.config_path = self.state / 'github-config.json'
        self.credential_path = self.state / 'github.dpapi'
        self.protector = protector or protect
        self.windows_only = windows_only
        self.lock = threading.RLock()
        self.pending = None

    def _atomic_write(self, path, raw):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + '.pending')
        try:
            with tmp.open('wb') as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        finally:
            try:
                tmp.unlink()
            except FileNotFoundError:
                pass

    def _client_id(self):
        if not self.config_path.exists():
            return ''
        try:
            obj = json.loads(self.config_path.read_text(encoding='utf-8'))
            value = obj.get('client_id', '') if isinstance(obj, dict) else ''
        except Exception:
            raise ValueError('تنظیم GitHub خوانا نیست؛ ورود انجام نشد') from None
        if value and (not isinstance(value, str) or not CLIENT_ID_RE.fullmatch(value)):
            raise ValueError('Client ID ذخیره‌شده نامعتبر است')
        return value

    def configure(self, client_id):
        if not isinstance(client_id, str):
            raise ValueError('Client ID باید متن باشد')
        client_id = client_id.strip()
        if client_id and (not CLIENT_ID_RE.fullmatch(client_id) or client_id.startswith(('ghp_', 'github_pat_', 'gho_', 'ghu_', 'ghs_', 'ghr_'))):
            raise ValueError('فقط GitHub App Client ID را وارد کن؛ نه Client Secret، PAT یا توکن')
        previous = self._client_id()
        if self.credential_path.exists() and client_id != previous:
            raise ValueError('برای تغییر یا پاک‌کردن Client ID ابتدا اتصال محلی GitHub را قطع کن')
        self._atomic_write(self.config_path, (json.dumps({'client_id': client_id}, separators=(',', ':')) + '\n').encode())
        with self.lock:
            self.pending = None
        return self.status()

    def _read_credentials(self):
        if not self.credential_path.exists():
            return None
        try:
            raw = self.protector(self.credential_path.read_bytes(), True)
            obj = json.loads(raw.decode('utf-8'))
            if not isinstance(obj, dict) or obj.get('version') != 1:
                raise ValueError
            if not isinstance(obj.get('access_token'), str) or not 1 <= len(obj['access_token']) <= 8192:
                raise ValueError
            if not isinstance(obj.get('client_id'), str) or not CLIENT_ID_RE.fullmatch(obj['client_id']):
                raise ValueError
            if not isinstance(obj.get('login'), str) or not LOGIN_RE.fullmatch(obj['login']):
                raise ValueError
            for key in ('expires_at', 'refresh_expires_at'):
                value = obj.get(key)
                if value is not None and (type(value) not in (int, float) or not math.isfinite(value)):
                    raise ValueError
            refresh = obj.get('refresh_token')
            if refresh is not None and (not isinstance(refresh, str) or len(refresh) > 8192):
                raise ValueError
            return obj
        except Exception:
            raise ValueError('کلید GitHub با DPAPI باز نشد؛ برای امنیت دوباره وارد شو') from None

    def status(self):
        configured = bool(self._client_id())
        record = self._read_credentials() if self.credential_path.exists() else None
        with self.lock:
            pending = bool(self.pending and self.pending['expires_at'] > time.monotonic())
        expiry = record.get('expires_at') if record else None
        expired = bool(expiry and expiry <= time.time())
        return {
            'configured': configured,
            'client_id': self._client_id(),
            'connected': bool(record and not expired),
            'credentials_saved': bool(record),
            'login': record.get('login') if record else None,
            'expires_at': expiry,
            'expired': expired,
            'dpapi_available': os.name == 'nt',
            'device_flow_pending': pending,
            'uploads_enabled': False,
        }

    def start(self):
        if self.windows_only and os.name != 'nt':
            raise ValueError('ورود GitHub فقط در بستهٔ ویندوز با DPAPI فعال است')
        client_id = self._client_id()
        if not client_id:
            raise ValueError('ابتدا GitHub App Client ID را در تنظیمات ذخیره کن')
        if self.credential_path.exists():
            record = self._read_credentials()
            if not record.get('expires_at') or record['expires_at'] > time.time():
                raise ValueError('یک حساب GitHub از قبل متصل است؛ ابتدا آن را قطع کن')
        with self.lock:
            if self.pending and self.pending['expires_at'] > time.monotonic():
                raise ValueError('کد ورود قبلی هنوز معتبر است؛ همان را ادامه بده یا صبر کن منقضی شود')
        response = self._json_request(DEVICE_URL, 'POST', {'client_id': client_id, 'scope': 'offline_access'})
        code = response.get('device_code')
        user_code = response.get('user_code')
        verify_uri = response.get('verification_uri')
        try:
            parsed = urllib.parse.urlsplit(verify_uri)
            valid_uri = parsed.scheme == 'https' and parsed.hostname == 'github.com' and parsed.path == '/login/device' and not parsed.query and not parsed.fragment
        except Exception:
            valid_uri = False
        if not isinstance(code, str) or not 20 <= len(code) <= 1024 or not isinstance(user_code, str) or not re.fullmatch(r'[A-Z0-9-]{4,16}', user_code) or not valid_uri:
            raise ValueError('پاسخ Device Flow معتبر نبود؛ هیچ کلیدی ذخیره نشد')
        try:
            interval = max(5, min(60, int(response.get('interval', 5))))
            expires_in = max(60, min(1800, int(response.get('expires_in', 900))))
        except (TypeError, ValueError):
            raise ValueError('مهلت کد ورود نامعتبر بود') from None
        now = time.monotonic()
        with self.lock:
            self.pending = {
                'device_code': code,
                'client_id': client_id,
                'interval': interval,
                'expires_at': now + expires_in,
                'next_poll_at': now + interval,
            }
        return {'user_code': user_code, 'verification_uri': 'https://github.com/login/device', 'expires_in': expires_in, 'interval': interval}

    def poll(self):
        if self.windows_only and os.name != 'nt':
            raise ValueError('ورود GitHub فقط در بستهٔ ویندوز با DPAPI فعال است')
        with self.lock:
            pending = self.pending
            if not pending:
                raise ValueError('کد فعالی برای ورود وجود ندارد')
            now = time.monotonic()
            if now >= pending['expires_at']:
                self.pending = None
                return {'state': 'expired'}
            if now < pending['next_poll_at']:
                wait = max(1, int(pending['next_poll_at'] - now + 0.999))
                raise ValueError(f'برای حفظ محدودیت GitHub، {wait} ثانیه دیگر صبر کن')
            pending['next_poll_at'] = now + pending['interval']
            request = dict(pending)
        result = self._json_request(TOKEN_URL, 'POST', {
            'client_id': request['client_id'],
            'device_code': request['device_code'],
            'grant_type': 'urn:ietf:params:oauth:grant-type:device_code',
        })
        error = result.get('error')
        if error == 'authorization_pending':
            return {'state': 'pending', 'interval': request['interval']}
        if error == 'slow_down':
            with self.lock:
                if self.pending is pending:
                    pending['interval'] = min(120, pending['interval'] + 5)
                    pending['next_poll_at'] = time.monotonic() + pending['interval']
                    interval = pending['interval']
                else:
                    interval = request['interval']
            return {'state': 'pending', 'interval': interval}
        if error in {'access_denied', 'expired_token', 'incorrect_device_code'}:
            with self.lock:
                if self.pending is pending:
                    self.pending = None
            return {'state': 'denied' if error == 'access_denied' else 'expired'}
        access_token = result.get('access_token')
        if error or not isinstance(access_token, str) or not 1 <= len(access_token) <= 8192:
            with self.lock:
                if self.pending is pending:
                    self.pending = None
            raise ValueError('GitHub ورود را کامل نکرد؛ هیچ توکنی ذخیره نشد')
        # Fetch only the account name; never return or log the access token to the UI.
        try:
            profile = self._json_request(USER_URL, 'GET', token=access_token)
        except Exception:
            with self.lock:
                if self.pending is pending:
                    self.pending = None
            raise ValueError('پروفایل GitHub تأیید نشد؛ توکنی ذخیره نشد. مجوز Profile را بررسی کن.') from None
        login = profile.get('login')
        if not isinstance(login, str) or not LOGIN_RE.fullmatch(login):
            with self.lock:
                if self.pending is pending:
                    self.pending = None
            raise ValueError('حساب GitHub قابل‌تأیید نبود؛ کلیدی ذخیره نشد')
        try:
            expires_at = time.time() + int(result['expires_in']) if result.get('expires_in') is not None else None
            refresh_expires_at = time.time() + int(result['refresh_token_expires_in']) if result.get('refresh_token_expires_in') is not None else None
        except (TypeError, ValueError):
            raise ValueError('مهلت توکن GitHub نامعتبر بود؛ توکن ذخیره نشد') from None
        refresh_token = result.get('refresh_token')
        if refresh_token is not None and (not isinstance(refresh_token, str) or len(refresh_token) > 8192):
            raise ValueError('پاسخ Refresh Token نامعتبر بود؛ توکن ذخیره نشد')
        record = {
            'version': 1,
            'client_id': request['client_id'],
            'login': login,
            'access_token': access_token,
            'refresh_token': refresh_token,
            'expires_at': expires_at,
            'refresh_expires_at': refresh_expires_at,
            'saved_at': time.time(),
        }
        try:
            encrypted = self.protector(json.dumps(record, separators=(',', ':')).encode(), False)
        except Exception:
            with self.lock:
                if self.pending is pending:
                    self.pending = None
            raise ValueError('رمزنگاری DPAPI انجام نشد؛ توکن ذخیره نشد') from None
        if not isinstance(encrypted, bytes) or not encrypted:
            with self.lock:
                if self.pending is pending:
                    self.pending = None
            raise ValueError('رمزنگاری DPAPI انجام نشد؛ توکن ذخیره نشد')
        with self.lock:
            if self.pending is not pending:
                raise ValueError('درخواست ورود لغو شد؛ توکن ذخیره نشد')
            self._atomic_write(self.credential_path, encrypted)
            self.pending = None
        return {'state': 'authorized', 'login': login, 'expires_at': expires_at}

    def disconnect(self):
        with self.lock:
            self.pending = None
        try:
            self.credential_path.unlink()
        except FileNotFoundError:
            pass
        return {
            'connected': False,
            'note': 'کلید محلی پاک شد؛ برای لغو مجوز سمت GitHub نیز آن را از Settings → Applications لغو کن.',
        }

    @staticmethod
    def _json_request(url, method, values=None, token=None):
        body = urllib.parse.urlencode(values).encode('ascii') if values is not None else None
        headers = {'Accept': 'application/json', 'X-GitHub-Api-Version': '2022-11-28'}
        if body is not None:
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        if token:
            headers['Authorization'] = 'Bearer ' + token
        connection, response = connect(url, method, body, headers)
        try:
            raw = response.read(65537)
            if len(raw) > 65536:
                raise ValueError('پاسخ GitHub بزرگ‌تر از حد مجاز است')
            result = json.loads(raw.decode('utf-8'))
            if not isinstance(result, dict):
                raise ValueError('پاسخ GitHub نامعتبر بود')
            return result
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError('پاسخ GitHub خوانا نبود') from None
        finally:
            connection.close()
