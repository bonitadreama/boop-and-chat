# SPDX-License-Identifier: GPL-3.0-only
"""Exercise offline entry paths without connecting to a device or account."""
from unittest import TestCase
from unittest.mock import patch
import tkinter as tk
import setup_app, wizard

class Landing(TestCase):
    def setUp(self):
        self.root=tk.Tk()
        self.root.withdraw()
        for name in ('Board','candidates'):
            m=patch.object(setup_app.e,name,side_effect=AssertionError('Unexpected device access'))
            self.addCleanup(m.stop)
            setattr(self,name,m.start())
        self.ui=setup_app.Window(self.root)

    def tearDown(self):
        self.root.update_idletasks()
        self.root.destroy()

    def test_offline(self):
        with patch.object(self.root,'state',return_value='normal'):
            self.ui.wink()
            self.ui.wink()
            self.ui.poll()
            self.ui.studio()
        self.assertIn('local wink',self.ui.hint['text'])
        self.assertEqual([self.ui.eyes.type(i) for i in self.ui.eyes.find_all()],["line","oval","oval","oval","line"])
        self.assertFalse(self.ui.card.winfo_manager())
        self.candidates.assert_not_called()
        self.Board.assert_not_called()

    def test_signin_shows_wizard_without_connecting(self):
        with patch.object(wizard.sys,'frozen',True,create=True), \
             patch.object(wizard.signin,'current',return_value=None), \
             patch.object(wizard.signin,'configure') as save, \
             patch.object(wizard,'Connection') as connect:
            w=wizard.Wizard(self.root,hidden=True)
            box=next(c for c in w.body.winfo_children() if isinstance(c,tk.Checkbutton))
            save.assert_not_called()
            box.invoke()
            save.assert_called_once_with(True)
            box.invoke()
            save.assert_called_with(False)
            connect.assert_not_called()
            self.candidates.assert_not_called()
            w.win.destroy()

    def test_locked_without_device_and_clear_fields(self):
        self.ui.install_page()
        self.ui.online.set(True)
        self.ui.wifi()
        self.ui.inputs[1].insert(0,'dummy')
        self.ui.confirm.set(True)
        self.ui.enable()
        self.assertEqual(self.ui.action['state'],'disabled')
        self.ui.home()
        self.assertFalse(self.ui.confirm.get())
        self.assertFalse(self.ui.online.get())
        self.assertEqual(self.ui.inputs[1].get(),'')
        self.assertTrue(self.ui.welcome.winfo_manager())
        self.Board.assert_not_called()

    def test_viewport_and_busy(self):
        self.ui.install_page()
        self.ui.busy=True
        self.ui.home()
        self.assertTrue(self.ui.card.winfo_manager())
        canvas=self.ui.shell.master
        with patch.object(self.root,'winfo_screenheight',return_value=720):
            self.ui.shell.event_generate('<Configure>',width=550,height=890)
            self.assertLessEqual(int(canvas['height']),595)
            self.assertEqual(canvas['scrollregion'].split()[-1],'890')

    def test_invalid_input_stays_local(self):
        w=wizard.Wizard(self.root,hidden=True)
        w.title='Practice'
        w.manual()
        w.tid.set('bad')
        w.next()
        self.assertEqual(w.step,2)
        self.assertTrue(w.label.get())
        self.assertIsNone(w.live)
        self.Board.assert_not_called()
