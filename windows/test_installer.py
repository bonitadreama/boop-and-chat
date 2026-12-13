# SPDX-License-Identifier: GPL-3.0-only
"""Offline integration checks. Do not access serial devices."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import engine as e


class FakeBoard:
    mac='fake:board'
    def __init__(self,table):
        self.flash=bytearray(b'\xa7'*e.FLASH)
        self.flash[0]=0xe9
        self.flash[e.TABLE:e.TABLE+len(table)]=table
        self.reads=self.writes=self.confirmations=0
        self.corrupt=self.bad_write=self.swap=False
    def confirm(self):
        self.confirmations+=1
        if self.swap and self.confirmations==3:raise e.Stop('swapped')
    def read(self,offset,n,progress):
        if n==e.FLASH:
            self.reads+=1
            progress(n,n,0)
            if self.corrupt and self.reads==2:self.flash[100]^=1
        return bytes(self.flash[offset:offset+n])
    def write(self,raw):
        if self.reads<2*(self.writes+1):raise AssertionError('Premature write')
        self.writes+=1
        self.flash[e.APP:e.APP+len(raw)]=raw
        if self.bad_write:self.flash[e.APP]^=1


class Installer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image,cls.table=e.assets()
    def setUp(self):
        self.d=tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.root=Path(self.d.name)
        self.b=FakeBoard(self.table)
    def install(self,**kw):
        return e.transfer(self.b,self.image,self.table,lambda *a:None,base=self.root,**kw)
    def test_restore(self):
        original=e.sha(self.b.flash)
        folder=self.install()
        self.assertNotEqual(e.sha(self.b.flash),original)
        self.assertFalse((folder/'pairing.json').exists())
        self.assertEqual(self.b.reads,2)
        second=self.install(restore=folder)
        self.assertNotEqual(folder,second)
        self.assertEqual(original,e.sha(self.b.flash))
        self.assertEqual(self.b.reads,4)
    def test_backup_mismatch(self):
        self.b.corrupt=True
        with self.assertRaises(e.Stop):self.install()
        self.assertEqual(self.b.writes,0)
    def test_changed_device(self):
        self.b.swap=True
        with self.assertRaises(e.Stop):self.install()
        self.assertEqual(self.b.writes,0)
    def test_bad_partition(self):
        self.b.flash[e.TABLE]^=1
        with self.assertRaises(e.Stop):self.install()
        self.assertEqual(self.b.writes,0)
    def test_bad_readback(self):
        self.b.bad_write=True
        with self.assertRaises(e.Stop):self.install()
        d=next(self.root.iterdir())
        self.assertFalse((d/'verified.txt').exists())
        self.assertTrue((d/'backup.json').exists())
    def test_other_board_or_tampered_backup(self):
        folder=self.install()
        self.b.mac='other'
        with self.assertRaises(e.Stop):self.install(restore=folder)
        self.b.mac='fake:board'
        (folder/'first.bin').write_bytes(b'damaged')
        with self.assertRaises(e.Stop):self.install(restore=folder)
        self.assertEqual(self.b.writes,1)
    def test_write_failure_on_disk(self):
        with patch.object(e,'save',side_effect=OSError('Disk full')):
            with self.assertRaises(OSError):self.install()
        self.assertEqual(self.b.writes,0)
    def test_customization(self):
        a,key=e.personalize(self.image,'My home','example password')
        b,key2=e.personalize(self.image,'My home','example password')
        self.assertNotEqual(key,key2)
        self.assertNotEqual(a,b)
        self.assertIn(key.encode(),a)
        self.assertNotIn(key.encode(),self.image)
        e.image_digest(a)
        with self.assertRaises(e.Stop):e.personalize(self.image,'ab','short')
        with self.assertRaises(e.Stop):e.personalize(self.image[:-1])
    def test_wrong_undo_order(self):
        path=self.install()
        self.b.flash[e.APP+400]^=1
        with self.assertRaisesRegex(e.Stop,'changed'):self.install(restore=path)
        self.assertEqual(self.b.writes,1)
    def test_port_count(self):
        for choices in ([],['a','b']):
            with self.assertRaises(e.Stop):e.unique(choices)
