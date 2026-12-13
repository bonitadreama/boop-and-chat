# SPDX-License-Identifier: GPL-3.0-only
import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from kitlink.saved import Saved
from test_connection import KEY,ID

class Storage(unittest.TestCase):
    def test_protect(self):
        with tempfile.TemporaryDirectory() as tmp:
            practice=Saved(Path(tmp),False)
            hardware=Saved(Path(tmp),True)
            sealed=practice.seal(ID,KEY)
            self.assertFalse(practice.path.exists())
            self.assertNotIn(KEY.encode(),sealed)
            self.assertNotIn(ID.encode(),sealed)
            practice.save(sealed)
            self.assertEqual(Saved(Path(tmp),False).read(),(ID,KEY))
            hardware.save(sealed)
            with self.assertRaises(ValueError):hardware.read()
            hardware.save(hardware.seal(ID,KEY+'z'))
            practice.forget()
            self.assertFalse(practice.path.exists())
            self.assertEqual(hardware.read(),(ID,KEY+'z'))
            hardware.path.write_bytes(b'corrupted')
            with self.assertRaises(OSError):hardware.read()

    def test_wizard(self):
        import tkinter as tk
        import wizard
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        with tempfile.TemporaryDirectory() as tmp,patch.object(wizard.engine,'HOME',Path(tmp)),patch('wizard.threading.Thread') as worker:
            w=wizard.Wizard(root,hidden=True)
            w.mode(False)
            w.tid.set(ID)
            w.next()
            self.assertFalse(w.remember.get())
            w.remember.set(True)
            w.key.set(KEY)
            w.start()
            self.assertFalse(w.key.get())
            self.assertFalse(w.saved.path.exists())
            w.events.put(('started','running'))
            w.events.put(('discovery','discovered'))
            w.tick()
            self.assertFalse(w.saved.path.exists())
            from unittest.mock import Mock
            w.live.endpoint=Mock()
            w.live.endpoint.allowed.is_set.return_value=False
            w.events.put(('practice','a'*32))
            w.tick()
            self.assertEqual(w.saved.read(),(ID,KEY))
            w.events.put(('end',''))
            w.tick()
            w.mode(False)
            w.reconnect()
            self.assertEqual(worker.call_args.kwargs['args'],(ID,KEY,None))
            w.events.put(('started','running'))
            w.tick()
            self.assertFalse(w.receipt)
            self.assertTrue(w.returning)
            w.events.put(('end',''))
            w.tick()
            with patch.object(wizard.messagebox,'askyesno',return_value=True):w.forget()
            self.assertFalse(w.saved.path.exists())
