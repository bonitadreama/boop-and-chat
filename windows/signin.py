# SPDX-License-Identifier: GPL-3.0-only
"""Optional per-user Windows launcher. No connection details are stored here."""
import sys
from pathlib import Path
import winreg

KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
NAME = 'BoopAndChatWizard'
FLAG = '--open-wizard'

def command():
    if not getattr(sys, 'frozen', False):
        raise ValueError('Use the packaged Windows app for sign-in launch.')
    path = Path(sys.executable)
    if not path.is_absolute() or '"' in str(path):
        raise ValueError('Choose an installed copy with a full path.')
    line = f'"{path}" {FLAG}'
    if len(line.encode('utf-16-le')) > 518:
        raise ValueError('Move the app to a shorter path first.')
    return line

def current():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as key:
            return winreg.QueryValueEx(key, NAME)[0]
    except FileNotFoundError:
        return None

def configure(enabled):
    line = command()
    old = current()
    if old is not None and old != line:
        raise ValueError('Another copy owns this setting. Turn it off there first.')
    if enabled == (old is not None):
        return
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, line)
        else:
            winreg.DeleteValue(key, NAME)
