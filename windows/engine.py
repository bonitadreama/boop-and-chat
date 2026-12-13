# SPDX-License-Identifier: GPL-3.0-only
"""Boop & Chat. Only this module owns the serial link. No network calls."""
import hashlib
import json
import os
import secrets
import shutil
import struct
from datetime import datetime, timezone
from pathlib import Path

FLASH, APP, SIZE = 16 << 20, 0x200000, 8 << 20
TABLE = 0x8000
MARK = b"BCSETUP2026V2!!\0"
SLOT = MARK + bytes(33+65+65)
HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("LOCALAPPDATA",Path.home())) / "Boop and Chat"
BACKUPS = HOME / "Backups"


class Stop(Exception):
    """Only show our own messages in the UI."""


def require(test, message):
    if not test:
        raise Stop(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, data):
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    require(path.read_bytes()==data,"Could not verify a saved file. Check disk space.")


def image_digest(raw, update=False):
    """ESP-IDF unsigned ESP32-S3 image. Validate segment bounds, XOR and appended digest."""
    bad="Invalid app image. Download the installer again."
    require(56<len(raw)<=SIZE and raw[0]==0xe9 and raw[12:14]==b'\x09\0' and raw[23]==1,bad)
    require(1<=raw[1]<=16,bad)
    pos,check=24,0xef
    for _ in range(raw[1]):
        require(pos+8<len(raw),bad)
        n=struct.unpack_from('<I',raw,pos+4)[0]
        pos+=8
        require(pos+n<=len(raw)-33,bad)
        for b in raw[pos:pos+n]:
            check^=b
        pos+=n
    require((pos//16+1)*16==len(raw)-32,bad)
    if update:
        raw[-33]=check
        raw[-32:]=hashlib.sha256(raw[:-32]).digest()
    require(raw[-33]==check and raw[-32:]==hashlib.sha256(raw[:-32]).digest(),bad)


def personalize(template,ssid='',password=''):
    image_digest(template)
    require(template.count(SLOT)==1,'Setup template missing or ambiguous.')
    raw=bytearray(template)
    name,pw=ssid.encode(),password.encode()
    require(len(name)<=31 and b'\0' not in name,'Use a Wi-Fi name up to 31 bytes long.')
    require((not name and not pw) or (name and 8<=len(pw)<=63 and b'\0' not in pw),
            'Use a password-protected 2.4 GHz network with an 8–63 byte password.')
    token=secrets.token_hex(32) if name else ''
    idx=template.index(SLOT)+len(MARK)
    raw[idx:idx+163]=struct.pack('33s65s65s',name,pw,token.encode())
    image_digest(raw,True)
    return bytes(raw),token


def assets():
    from fingerprints import IMAGE, PARTITIONS
    app=(HERE/'demo.bin').read_bytes()
    table=(HERE/'layout.bin').read_bytes()
    require(sha(app)==IMAGE and sha(table)==PARTITIONS and len(table)==3072,'Installer integrity check failed.')
    image_digest(app)
    return app,table


def candidates():
    from serial.tools.list_ports import comports
    return [p for p in comports() if (p.vid,p.pid)==(0x303a,0x1001)]


def unique(ports):
    require(len(ports)==1, 'Unplug other ESP boards.' if ports else 'Hold BOOT while plugging in a USB data cable, then release BOOT.')
    return ports[0]


class Board:
    def __init__(self,expected):
        import esptool
        self.esp=None
        port=unique(candidates())
        require((port.device,port.serial_number)==expected,'USB device changed. Check the board again.')
        try:
            e=self.esp=esptool.detect_chip(port.device,connect_attempts=3)
            require(e.CHIP_NAME=='ESP32-S3' and not e.secure_download_mode,'Unsupported chip or restricted board.')
            info=e.get_security_info()
            require(info['chip_id']==9 and info['flags']==0 and info['flash_crypt_cnt']==0 and
                    not e.get_secure_boot_enabled() and not e.get_flash_encryption_enabled(),
                    'Security settings differ. No changes made. Do not disable security.')
            require(e.get_psram_cap()==1,'This installer requires the 8 MB PSRAM variant.')
            self.mac=bytes(e.read_mac()).hex(':')
            require(self.mac==str(port.serial_number).lower(),'The USB serial and chip identity disagree.')
            self.esp=esptool.run_stub(e)
            self.esp.change_baud(460800)
            esptool.attach_flash(self.esp)
            require(esptool.cmds.detect_flash_size(self.esp)=='16MB','Expected 16 MB flash.')
            self.esp.flash_set_parameters(FLASH)
        except Exception:
            self.close()
            raise

    def close(self):
        if self.esp:self.esp._port.close()

    def read(self,offset,n,progress):
        return self.esp.read_flash(offset,n,progress)

    def write(self,data):
        import esptool
        require(0<len(data)<=SIZE and len(data)%4096==0,'Invalid app range.')
        esptool.write_flash(self.esp,[(APP,data)],compress=True,no_progress=True)

    def confirm(self):
        require(bytes(self.esp.read_mac()).hex(':')==self.mac,'The board identity changed.')


def verified(folder,mac,table):
    try:
        meta=json.loads((folder/'backup.json').read_text())
        require(meta['board']==mac,'That backup belongs to a different board.')
        first=(folder/'first.bin').read_bytes()
        require(len(first)==FLASH and sha(first)==meta['sha256'] and first==(folder/'second.bin').read_bytes(),
                'The two backup files must be intact and identical.')
        require(first[TABLE:TABLE+len(table)]==table,'Backup layout differs.')
        n=meta['app_bytes']
        require(type(n)==int and 0<n<=SIZE and n%4096==0,'Invalid recovery range.')
        return first,n
    except (OSError,KeyError,TypeError,ValueError) as exc:
        raise Stop('Choose the original backup.json beside both complete flash files.') from exc


def upgrade(template,original,previous,mac,table):
    """Carry data only from a matching, verified install made on this board."""
    _,n=verified(previous,mac,table)
    try:
        meta=json.loads((previous/'backup.json').read_text())
        prior=original[APP:APP+n]
        require((previous/'verified.txt').read_text()=='Readback matched '+sha(prior)
                and sha(prior)==meta['new_app_sha256'],
                'Choose the verified backup made when you installed the current app.')
        require(prior.count(MARK)==1 and template.count(SLOT)==1,'Incompatible app settings.')
        pos=prior.index(MARK)
        slot=prior[pos:pos+len(SLOT)]
        ssid,pw,key=struct.unpack('33s65s65s',slot[len(MARK):])
        values=[v.rstrip(b'\0').decode('utf8') for v in (ssid,pw,key)]
        if slot==SLOT:
            return personalize(template)
        name,password,token=values
        require(len(token)==64 and all(c in '0123456789abcdef' for c in token)
                and 1<=len(name.encode())<=31 and 8<=len(password.encode())<=63
                and all('\0' not in v for v in values),'Invalid previous settings.')
        pair=json.loads((previous/'pairing.json').read_text())
        require(pair==dict(mac=mac,token=token),'Pairing file does not match the installed app.')
        image_digest(template)
        result=bytearray(template.replace(SLOT,slot,1))
        image_digest(result,True)
        return bytes(result),token
    except (OSError,ValueError,TypeError,KeyError,struct.error) as exc:
        raise Stop('Cannot verify this installation. Select its original backup folder.') from exc


def transfer(board,template,table,report,*,ssid='',password='',restore=None,update=None,base=BACKUPS):
    require(update is None or (restore is None and not ssid and not password),'Choose one operation.')
    if restore is None:
        image,token=personalize(template,ssid,password)
        data=image+b'\xff'*(-len(image)%4096)
    else:
        old,n=verified(restore,board.mac,table)
        data,token=old[APP:APP+n],''
    require(0<len(data)<=SIZE and len(data)%4096==0,'Invalid app length.')
    require(board.read(TABLE,len(table),None)==table,'Different partition map. This version cannot safely install on this board.')
    base.mkdir(exist_ok=True,parents=True)
    require(shutil.disk_usage(base).free>64<<20,'Free at least 64 MB for this backup.')
    folder=base/(datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-')+secrets.token_hex(4))
    folder.mkdir()
    digest=None
    for i,file in enumerate(['first.bin','second.bin']):
        board.confirm()
        def progress(done,total,offset):
            if done==total or done%131072==0:
                report(f'Backing up • pass {i+1} of 2',int(40*i+40*done/total))
        report(f'Backing up • pass {i+1} of 2',i*40)
        raw=board.read(0,FLASH,progress)
        require(len(raw)==FLASH,'Incomplete read. No write attempted.')
        save(folder/file,raw)
        require(raw[TABLE:TABLE+len(table)]==table and raw[0]==0xe9,'Unexpected flash layout. No changes made.')
        if i:require(sha(raw)==digest,'Backup reads differ. No changes made. Try a different data cable.')
        digest=sha(raw)
    if update is not None:
        image,token=upgrade(template,raw,update,board.mac,table)
        data=image+b'\xff'*(-len(image)%4096)
    meta=dict(board=board.mac,sha256=digest,app_bytes=len(data),new_app_sha256=sha(data),
              operation='update' if update else 'restore' if restore else 'install')
    save(folder/'backup.json',json.dumps(meta,indent=2).encode())
    if token:
        save(folder/'pairing.json',json.dumps(dict(mac=board.mac,token=token)).encode())
    original,_=verified(folder,board.mac,table)
    if restore is not None:
        require(original[:TABLE]==old[:TABLE],'Bootloader differs from this backup. Restore stopped.')
        if (restore/'verified.txt').exists():
            prior=json.loads((restore/'backup.json').read_text())
            require(sha(original[APP:APP+len(data)])==prior.get('new_app_sha256'),
                    'The installed app changed. Choose the backup for the most recent installation.')
    board.confirm()
    require(original==raw,'Backup changed during validation.')
    report('Writing app • keep USB connected',82)
    board.write(data)
    report('Reading back the installed app',92)
    check=board.read(APP,len(data),None)
    require(check==data,'Readback failed. Keep the backup and use Restore before normal startup.')
    save(folder/'verified.txt',('Readback matched '+sha(check)).encode())
    report('Verified • reconnect without BOOT',100)
    return folder
