# SPDX-License-Identifier: GPL-3.0-only
"""Stage only a blank, locally built application. Never accepts a flash dump."""
from pathlib import Path
from zipfile import ZipFile
import argparse
import hashlib
import sys

ROOT = Path(__file__).resolve().parents[1]
WIN = ROOT / 'windows'
sys.path.insert(0, str(WIN))
import engine
from kitlink.runtime import PINS

TABLE = '922bc52f1c5451bb6f8f12fc864696b5308283df69e54d3e82582459de044ade'
CLIENT = '20dc25781971fdb99e6fe60fcdd154f1f1b49f4159438f5f63bb0e5e685727b1'


def check(ok, message):
    if not ok:
        raise SystemExit(message)


def firmware():
    build = ROOT / 'firmware' / 'build'
    app = (build / 'boop-chat.bin').read_bytes()
    table = (build / 'partition_table' / 'partition-table.bin').read_bytes()
    engine.image_digest(app)
    check(app.count(engine.SLOT) == app.count(engine.MARK) == 1, 'Expected one empty setup slot')
    check(engine.sha(table) == TABLE, 'Unexpected partition layout. Stop here.')
    (WIN / 'demo.bin').write_bytes(app)
    (WIN / 'layout.bin').write_bytes(table)
    (WIN / 'fingerprints.py').write_text(
        f'IMAGE = "{engine.sha(app)}"\nPARTITIONS = "{TABLE}"\n', encoding='ascii')
    print('Verified blank firmware and partition layout.')


def client(archive):
    check(hashlib.sha256(archive.read_bytes()).hexdigest() == CLIENT,
          'Expected official tunnel-client v0.0.22 Windows amd64 ZIP. See docs/BUILD.md.')
    names = set(PINS) | {'LICENSE', 'NOTICE', 'cloudflared-manifest.json',
        'tunnel-client-v0.0.22-windows-amd64-licenses.txt',
        'tunnel-client-v0.0.22-windows-amd64.spdx.json'}
    with ZipFile(archive) as z:
        files = {Path(f).name:z.read(f) for f in z.namelist() if Path(f).name in names}
    check(files.keys() == names, 'Client or notices missing')
    for name, digest in PINS.items():
        check(engine.sha(files[name]) == digest, 'Client executable mismatch')
    folder = WIN/'official'
    folder.mkdir(exist_ok=True)
    check(not {p.name for p in folder.iterdir()} - names, 'Unexpected contents in windows/official')
    for name, data in files.items():
        (folder/name).write_bytes(data)
    print('Verified client and extracted companion files.')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--client', type=Path, help='Original official ZIP, without renaming or repacking its contents')
    args = p.parse_args()
    firmware()
    if args.client:
        client(args.client)
