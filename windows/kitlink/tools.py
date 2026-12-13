# SPDX-License-Identifier: GPL-3.0-only
"""Per-session device tools. The wizard supplies a private event store and a limited local adapter."""
import json
import hashlib
from contextlib import closing
import math
import os
from pathlib import Path
import sqlite3
import sys
import time
import urllib.request

from . import sketch_tools
from contextvars import ContextVar
session = ContextVar('session')

def bridge(action, **params):
    return session.get().bridge(action, **params)

TOOL = {
    'name': 'wink', 'title': 'Wink on the Waveshare',
    'description': 'Use when asked to wink with the connected physical device, including during a call. Sends one three-second left wink and waits for the matching physical-board acknowledgement. check_only verifies connectivity without a wink. No speech generation.',
    'inputSchema': {'type': 'object', 'properties': {'check_only': {'type': 'boolean', 'default': False}}, 'additionalProperties': False},
    'annotations': {'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False},
}
EXPRESSIONS = ('neutral', 'blink', 'suspicious', 'wink', 'happy', 'chompy',
    'side-eye', 'wide', 'soft', 'sleepy', 'booped', 'tink', 'thinking', 'chaos',
    'smug', 'curious', 'heart-eyes')
EXPRESS_TOOL = {
    'name': 'express', 'title': 'Choose the connected device expression',
    'description': 'Choose a physical Waveshare face during text or voice chat. Available faces include happy, chompy, side-eye, sleepy, smug, curious and heart-eyes. Only sends this explicit choice; sensors never choose faces or speech. Tink also requests a bell, but USB call audio takes priority and visual completion does not prove bell playback. Waits for the matching board completion; never automatically retry an uncertain result.',
    'inputSchema': {'type': 'object', 'required': ['expression'], 'properties': {
        'expression': {'type': 'string', 'enum': list(EXPRESSIONS)},
        'seconds': {'type': 'number', 'minimum': 0.4, 'maximum': 30, 'default': 3},
        'gaze': {'type': 'string', 'enum': ['center','left','right','up','down'], 'default':'center'},
        'side': {'type': 'string', 'enum': ['left','right'], 'default':'left', 'description':'Wink eye, from viewer perspective.'}
    }, 'additionalProperties': False},
    'annotations': {'readOnlyHint': False, 'destructiveHint': False, 'idempotentHint': False, 'openWorldHint': False},
}
CATALOG_TOOL = {
    'name': 'list_expressions', 'title': 'Check the connected device and available faces',
    'description': 'Read connection status and faces supported by the connected Waveshare. Does not move the eyes or produce audio. Does not prove a voice call is active.',
    'inputSchema': {'type':'object','properties':{},'additionalProperties':False},
    'annotations': {'readOnlyHint':True,'destructiveHint':False,'idempotentHint':True,'openWorldHint':False},
}


INBOX_TOOL = {
    'name':'sensor_inbox', 'title':'Read recent Waveshare taps and pickups',
    'description': ('Read physical taps in order from the viewer’s left, center or right, and motion-inferred pickups. '
        'For a secret knock call mark=true BEFORE saying ready, then pass the returned cursor after the user taps. '
        'Without a cursor returns a replayable 30-second window. Use next_cursor for subsequent reads. '
        'Ages measure bridge receipt, including possible reconnect backlog. Never guess missing events. '
        'No automatic reaction. You can separately choose express or wink when invited.'),
    'inputSchema': {'type':'object','additionalProperties':False,'properties':{
        'mark':{'type':'boolean','default':False,'description':'Return a starting cursor without past events.'},
        'cursor':{'type':'string','maxLength':64,'description':'Copy the previous next_cursor unchanged.'}}},
    'annotations': {'readOnlyHint':True,'destructiveHint':False,'idempotentHint':True,'openWorldHint':False}
}


WAIT_TOOL = {
    'name':'wait_for_touch', 'title':'Wait for a silent Waveshare boop',
    'description': ('During an agreed silent boop game, say ready and immediately call once. '
        'Wait for a new physical screen tap without another spoken prompt. Only state=touched '
        'reports a tap. Pickups do not count. You may then choose a separate expression if invited. '
        'On timeout or interruption stop, never guess or loop. No background listening or automatic faces.'),
    'inputSchema':{'type':'object','additionalProperties':False,'properties':{
        'seconds':{'type':'integer','minimum':1,'maximum':20,'default':12}}},
    'annotations':{'readOnlyHint':True,'destructiveHint':False,'idempotentHint':False,'openWorldHint':False}
}


def wait_for_touch(args):
    if not isinstance(args,dict) or set(args)-{'seconds'}:
        raise ValueError('Only seconds is supported')
    seconds = args.get('seconds',12)
    if type(seconds) is not int or not 1 <= seconds <= 20:
        raise ValueError('Expected 1 to 20 seconds')
    window = sensor_inbox({'mark':True})
    if not window['complete']:
        return {'state':window['state'],'events':[]}
    deadline = time.monotonic() + seconds
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return {'state':'timeout','events':[]}
        time.sleep(min(0.25,remaining))
        window = sensor_inbox({'cursor':window['next_cursor']})
        if not window['complete']:
            return {'state':window['state'],'events':[]}
        taps = [e for e in window['events'] if e['kind']=='TAP']
        if taps:
            return {'state':'touched','events':taps,'next_cursor':window['next_cursor']}


def sensor_inbox(args):
    if not isinstance(args,dict) or set(args)-{'mark','cursor'} or type(args.get('mark',False)) is not bool:
        raise ValueError('Invalid inbox arguments')
    mark = args.get('mark',False)
    cursor = args.get('cursor')
    if 'cursor' in args and (mark or not isinstance(cursor,str) or not 1 <= len(cursor) <= 64):
        raise ValueError('Invalid cursor')
    status = bridge('status')
    boot = status.get('boot_id')
    if status.get('hardware_connected') is not True or not boot:
        return {'state':'offline','events':[],'complete':False}
    epoch = hashlib.sha256((status['instance'] + '/' + boot).encode()).hexdigest()[:16]
    now = time.time()
    after = 0
    reset = {'state':'mark_again','complete':False,'events':[]}
    if cursor:
        parts = cursor.split('.')
        if len(parts)!=3 or parts[0]!=epoch or not all(p.isascii() and p.isdigit() for p in parts[1:]):
            return reset
        after, stamp = map(int,parts[1:])
        if not 0 <= now-stamp <= 120:
            return reset
    path = (session.get().db).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(path,uri=True,timeout=2)) as db:
        db.execute('BEGIN')
        end = db.execute('SELECT COALESCE(MAX(id),0) FROM events').fetchone()[0]
        now = time.time()
        if after > end:
            return reset
        rows = [] if mark else db.execute(
            """SELECT id,time,kind,data FROM events WHERE id>? AND time>=? AND time<=?
               AND kind IN ('TAP','PICKUP','DEVICE_EVENT_GAP') ORDER BY id DESC LIMIT 33""",
            (after, now-(120 if cursor else 30), now)).fetchall()
    events = []
    incomplete = len(rows)>32
    for eid, received, kind, raw in reversed(rows[:32]):
        data = json.loads(raw)
        if data.get('boot_id') != boot:
            continue
        if kind=='DEVICE_EVENT_GAP':
            incomplete=True
            continue
        if data.get('source')!='waveshare-wifi' or data.get('simulated') is not False:
            continue
        event={'id':eid,'kind':kind,'received_seconds_ago':round(now-received,1)}
        if kind=='TAP':
            x=data.get('x')
            if data.get('physical_touch') is not True or type(x)!=int or not 0<=x<368:
                incomplete=True
                continue
            event['side']=('left','center','right')[x*3//368]
        else:
            event['inferred']=True
        events.append(event)
    current = bridge('status')
    if (current.get('hardware_connected') is not True or current.get('boot_id')!=boot
            or current.get('instance')!=status['instance']):
        return reset
    return {'state':'marked' if mark else 'partial' if incomplete else 'ok',
            'complete':not incomplete, 'events':events,'next_cursor':f'{epoch}.{end}.{int(now)}',
            'cursor_valid_seconds':120,'window':'since_cursor' if cursor else 'mark' if mark else 'recent_30s'}


def event_cursor():
    # A read-only cursor avoids matching an earlier wink or paging old history.
    path = (session.get().db).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(path, uri=True)) as db:
        return db.execute('SELECT COALESCE(MAX(id),0) FROM events').fetchone()[0]


def send_face(expression, seconds, gaze, side, status):
    cursor = event_cursor()
    command = bridge('face', expression=expression, seconds=seconds, gaze=gaze, side=side)
    command_id = command['command_id']
    deadline = time.monotonic() + seconds + 4
    while time.monotonic() < deadline:
        for event in bridge('events', after=cursor)['events']:
            cursor = max(cursor, event['id'])
            if event.get('command_id') != command_id:
                continue
            if event['kind'] in ('ACK', 'CANCELLED', 'EXPIRED'):
                completed = (event['kind'] == 'ACK' and event.get('simulated') is False
                    and event.get('source') == 'waveshare-wifi'
                    and event.get('boot_id') == status.get('boot_id')
                    and event.get('expression') == expression)
                return {'command_id': command_id, 'expression': expression, 'animation_complete': completed,
                        'outcome': event['kind'], 'ack_event_id': event['id'] if completed else None,
                        'boot_id': event.get('boot_id')}
        time.sleep(.2)
    return {'command_id': command_id, 'expression': expression, 'animation_complete': False,
            'outcome': 'acknowledgement_timeout', 'do_not_retry_automatically': True}


def wink(args):
    if not isinstance(args, dict) or set(args) - {'check_only'} or type(args.get('check_only', False)) is not bool:
        raise ValueError('Expected only optional boolean check_only')
    status = bridge('status')
    connected = status.get('hardware_connected') is True
    if args.get('check_only') or not connected:
        return {'hardware_connected': connected, 'wink_sent': False,
                'animation_complete': False, 'boot_id': status.get('boot_id')}
    return send_face('wink',3,'center','left',status)


def express(args):
    if not isinstance(args,dict) or set(args)-{'expression','seconds','gaze','side'}:
        raise ValueError('Invalid expression arguments')
    expression=args.get('expression'); seconds=args.get('seconds',3)
    gaze=args.get('gaze','center'); side=args.get('side','left')
    if expression not in EXPRESSIONS or type(seconds) not in (int,float) or not math.isfinite(seconds) or not .4<=seconds<=30:
        raise ValueError('Invalid expression or duration')
    if gaze not in ('center','left','right','up','down') or side not in ('left','right'):
        raise ValueError('Invalid gaze or wink side')
    status=bridge('status')
    if status.get('hardware_connected') is not True:
        return {'hardware_connected':False,'animation_complete':False,'expression_sent':False}
    if expression not in (status.get('expressions') or []):
        return {'hardware_connected':True,'animation_complete':False,'expression_sent':False,'outcome':'unsupported_expression'}
    return send_face(expression,seconds,gaze,side,status)


def list_expressions(args):
    if not isinstance(args,dict) or args:raise ValueError('Expected no arguments')
    status=bridge('status'); connected=status.get('hardware_connected') is True
    return {'hardware_connected':connected,'boot_id':status.get('boot_id'),
        'expressions':[n for n in EXPRESSIONS if n in (status.get('expressions') or [])] if connected else [],
        'seconds':{'min':.4,'max':30,'default':3},'reaction_policy':'explicit_chat_commands_only',
        'idle':'static closed-eye status artwork; not a chosen reaction',
        'audio':'Existing call audio is separate; this tool does not generate speech.'}


def exchange(name,args):
    endpoint=session.get()
    if not endpoint.allowed.is_set() or endpoint.closed.is_set():raise ValueError
    return sketch_tools.exchange(name,args,endpoint.device,endpoint.bridge("status"))

def dispatch(message):
    if not isinstance(message, dict) or 'id' not in message:
        return None
    method = message.get('method'); params = message.get('params') or {}
    result = {}
    if method == 'initialize':
        requested = params.get('protocolVersion')
        version = requested if requested in ('2024-11-05', '2025-03-26', '2025-06-18', '2025-11-25') else '2025-06-18'
        result = {'protocolVersion': version, 'capabilities': {'tools': {}},
                  'serverInfo': {'name': 'boop-and-chat', 'version': '0.4.0'}}
    elif method == 'tools/list':
        result = {'tools': [TOOL, EXPRESS_TOOL, CATALOG_TOOL, INBOX_TOOL, WAIT_TOOL, sketch_tools.READ, sketch_tools.WRITE]}
    elif method == 'tools/call':
        try:
            handler = {'wink':wink,'express':express,'list_expressions':list_expressions,
                       'sensor_inbox':sensor_inbox,'wait_for_touch':wait_for_touch,
                       'read_drawing':lambda args:exchange('read_drawing',args),
                       'draw_reply':lambda args:exchange('draw_reply',args)}.get(params.get('name'))
            if handler is None:
                raise ValueError('Unknown tool')
            data = handler(params.get('arguments', {}))
            result = {'content': [{'type': 'text', 'text': json.dumps(data)}], 'isError': False}
        except Exception as exc:
            # Do not expose tokens, filesystem contents or credential-bearing URLs.
            result = {'content': [{'type': 'text', 'text': json.dumps({
                'error': type(exc).__name__, 'animation_complete': False,
                'do_not_retry_automatically': True,
                'message': 'Body request could not be verified. Check the PC bridge and its events before retrying.'})}], 'isError': True}
    elif method != 'ping':
        return {'jsonrpc': '2.0', 'id': message['id'], 'error': {'code': -32601, 'message': 'Method not found'}}
    return {'jsonrpc': '2.0', 'id': message['id'], 'result': result}
