# SPDX-License-Identifier: GPL-3.0-only
"""Outbound-only LAN link to the authenticated Waveshare firmware."""
import ipaddress
import json
import math
import secrets
from .bridge_db import open_db
import threading
import time
import urllib.parse
import urllib.request

EXPRESSIONS = ('neutral', 'blink', 'suspicious', 'wink', 'happy', 'chompy',
               'side-eye', 'wide', 'soft', 'sleepy', 'booped', 'tink', 'thinking', 'chaos',
               'smug', 'curious', 'heart-eyes')


def expression_options(expression, seconds=3, gaze='center', side='left'):
    if expression not in EXPRESSIONS:
        raise ValueError('Unknown expression; run bridge.py faces')
    if type(seconds) not in (int, float) or not math.isfinite(seconds) or not 0.4 <= seconds <= 30:
        raise ValueError('Duration must be between 0.4 and 30 seconds')
    if gaze not in ('center', 'left', 'right', 'up', 'down') or side not in ('left', 'right'):
        raise ValueError('Invalid gaze or wink side')
    return {'expression': expression, 'duration_ms': round(seconds * 1000), 'gaze': gaze, 'side': side}


def validate_url(url):
    p = urllib.parse.urlparse(url)
    ip = ipaddress.ip_address(p.hostname or '')
    if p.scheme != 'http' or not ip.is_private or ip.is_loopback or ip.is_unspecified:
        raise ValueError('Use the board HTTP address on your private LAN')
    if p.username or p.password or p.query or p.fragment or p.path not in ('', '/'):
        raise ValueError('Expected http://BOARD-IP with no credentials or path')
    return url.rstrip('/')


class DeviceLink:
    def __init__(self, state, record):
        self.state, self.record = state, record
        self.lock = threading.Lock()
        self.last_seen = 0
        self.last_error = None
        self.boot_id = None
        self.device = None
        self.expression_state = {}
        self.stop = threading.Event()
        with open_db(state / 'bridge.sqlite') as db:
            db.execute('CREATE TABLE IF NOT EXISTS device_events '
                       '(boot TEXT, seq INTEGER, PRIMARY KEY(boot,seq))')

    def config(self):
        path = self.state / 'device.json'
        if not path.exists():
            return None
        cfg = json.loads(path.read_text(encoding='utf-8-sig'))
        if not cfg.get('url'):
            return None
        cfg['url'] = validate_url(cfg['url'])
        return cfg

    def request(self, cfg, path, data=None):
        request = urllib.request.Request(cfg['url'] + path,
            data=None if data is None else json.dumps(data).encode(),
            headers={'Authorization': 'Bearer ' + cfg['token'], 'Content-Type': 'application/json'})
        # No redirects: never forward the device key to another address.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args):
                return None
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        with opener.open(request, timeout=2) as response:
            raw = response.read(16385)
        if len(raw) > 16384:
            raise ValueError('Oversized board response')
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError('Invalid board response')
        return result

    def poll(self):
        cfg = self.config()
        if not cfg:
            return
        result = self.request(cfg, '/state')
        if result.get('device') != 'elias-eyes' or result.get('mac') != cfg['mac']:
            raise ValueError('Board identity mismatch')
        boot = result['boot_id']
        if not isinstance(boot, str) or len(boot) != 16:
            raise ValueError('Invalid boot identity')
        entries = result['events']
        if not isinstance(entries, list) or len(entries) > 32:
            raise ValueError('Invalid board event batch')
        with open_db(self.state / 'bridge.sqlite', timeout=10) as db:
            previous = db.execute('SELECT MAX(seq) FROM device_events WHERE boot=?', (boot,)).fetchone()[0] or 0
            oldest = result.get('oldest_seq', 0)
            if oldest > previous + 1:
                data = {'boot_id': boot, 'missing_from': previous + 1, 'missing_through': oldest - 1}
                db.execute('INSERT INTO events(time,kind,data) VALUES(?,?,?)',
                           (time.time(), 'DEVICE_EVENT_GAP', json.dumps(data)))
            for event in entries:
                if event.get('kind') not in ('ACK', 'TAP', 'FACE_STARTED', 'CANCELLED', 'EXPIRED', 'PICKUP',
                                             'SOUND_STARTED', 'SOUND_ACK', 'SOUND_FAILED', 'IMU_FAILED', 'AUDIO_FAILED') or type(event.get('seq')) is not int:
                    raise ValueError('Invalid device event')
                cur = db.execute('INSERT OR IGNORE INTO device_events VALUES(?,?)', (boot, event['seq']))
                if cur.rowcount:
                    data = dict(event, boot_id=boot, source='waveshare-wifi', simulated=False)
                    kind = data.pop('kind')
                    data['physical_touch'] = kind == 'TAP'
                    db.execute('INSERT INTO events(time,kind,data) VALUES(?,?,?)',
                               (time.time(), kind, json.dumps(data)))
        with self.lock:
            self.last_seen = time.monotonic()
            self.last_error = None
            self.boot_id = boot
            self.device = cfg['url']
            self.expression_state = {key: result.get(key) for key in
                                     ('protocol_version', 'expression', 'remaining_ms', 'touch_reaction', 'expressions', 'body', 'reaction_policy')}

    def run(self):
        while not self.stop.is_set():
            try:
                self.poll()
            except Exception as exc:
                # Store error type only: avoid leaking request credentials.
                with self.lock:
                    self.last_error = type(exc).__name__
            self.stop.wait(0.4)

    def status(self):
        with self.lock:
            return {'hardware_connected': bool(self.last_seen and time.monotonic() - self.last_seen < 4
                                                and self.last_error is None),
                    'device_url': self.device, 'boot_id': self.boot_id, 'device_error': self.last_error,
                    **self.expression_state}

    def face(self, expression, seconds=3, gaze='center', side='left'):
        options = expression_options(expression, seconds, gaze, side)
        self.poll()
        cfg = self.config()
        status = self.status()
        if not cfg or not status['hardware_connected']:
            raise ValueError('Waveshare is not connected; no expression sent')
        if status.get('protocol_version') not in (2, 3) or expression not in (status.get('expressions') or []):
            raise ValueError('Board firmware does not support this expression')
        command = secrets.token_hex(16)
        data = dict(options, command_id=command)
        self.record('FACE_SENT', dict(data, simulated=False))
        try:
            reply = self.request(cfg, '/expression', data)
            if reply.get('command_id') != command or reply.get('queued') is not True:
                raise ValueError('Board did not acknowledge queueing')
        except Exception:
            self.record('FACE_DELIVERY_UNKNOWN', {'command_id': command, 'simulated': False})
            raise ValueError('Delivery uncertain; inspect events before retrying') from None
        return dict(data, queued=True, simulated=False,
                    next='Read matching FACE_STARTED, then ACK (finished), CANCELLED (replaced), or EXPIRED')

    def sound(self, sound='bell', volume=65):
        if sound != 'bell' or type(volume) is not int or not 0 <= volume <= 70:
            raise ValueError('Choose bell with integer volume 0 to 70')
        self.poll()
        cfg = self.config()
        status = self.status()
        if not cfg or not status['hardware_connected'] or not (status.get('body') or {}).get('speaker_ready'):
            raise ValueError('Waveshare speaker is not ready; no sound sent')
        command = secrets.token_hex(16)
        data = {'command_id': command, 'sound': sound, 'volume': volume}
        self.record('SOUND_SENT', dict(data, simulated=False))
        try:
            reply = self.request(cfg, '/sound', data)
            if reply.get('command_id') != command or reply.get('queued') is not True:
                raise ValueError('Board did not acknowledge queueing')
        except Exception:
            self.record('SOUND_DELIVERY_UNKNOWN', {'command_id': command, 'simulated': False})
            raise ValueError('Delivery uncertain; inspect events before retrying') from None
        return dict(data, queued=True, simulated=False, next='Read SOUND_STARTED then SOUND_ACK or SOUND_FAILED')

    def tink(self):
        self.poll()  # Validate identity and connectivity immediately before sending.
        cfg = self.config()
        if not cfg or not self.status()['hardware_connected']:
            raise ValueError('Waveshare is not connected; no blink was sent')
        command = secrets.token_hex(16)
        self.record('TINK_SENT', {'command_id': command, 'simulated': False})
        try:
            reply = self.request(cfg, '/tink', {'command_id': command})
            if reply.get('command_id') != command or reply.get('queued') is not True:
                raise ValueError('Board did not acknowledge queueing')
        except Exception:
            self.record('TINK_DELIVERY_UNKNOWN', {'command_id': command, 'simulated': False})
            raise ValueError('Delivery uncertain; inspect events for ACK before retrying') from None
        return {'command_id': command, 'queued': True, 'simulated': False,
                'animation_complete': False, 'next': 'Read events for matching ACK'}

    def start(self):
        threading.Thread(target=self.run, daemon=True, name='waveshare-poll').start()
