# SPDX-License-Identifier: GPL-3.0-only
"""Use a fake registry throughout. Never change the tester's login settings."""
from unittest import TestCase
from unittest.mock import patch
import signin

class Startup(TestCase):
    def setUp(self):
        self.reg=self.enterContext(patch.object(signin,'winreg',autospec=True))
        self.enterContext(patch.object(signin.sys,'frozen',True,create=True))
        self.enterContext(patch.object(signin.sys,'executable',r'C:\My Apps\BoopAndChat.exe'))
        self.reg.QueryValueEx.side_effect=FileNotFoundError()

    def test_opt_in_and_remove(self):
        self.assertIsNone(signin.current())
        signin.configure(False)
        self.reg.CreateKeyEx.assert_not_called()
        signin.configure(True)
        line=r'"C:\My Apps\BoopAndChat.exe" --open-wizard'
        self.reg.CreateKeyEx.assert_called_once_with(self.reg.HKEY_CURRENT_USER,signin.KEY,0,self.reg.KEY_SET_VALUE)
        key=self.reg.CreateKeyEx.return_value.__enter__.return_value
        self.reg.SetValueEx.assert_called_once_with(key,signin.NAME,0,self.reg.REG_SZ,line)
        self.reg.QueryValueEx.side_effect=None
        self.reg.QueryValueEx.return_value=(line,self.reg.REG_SZ)
        signin.configure(True)
        signin.configure(False)
        self.reg.DeleteValue.assert_called_once_with(key,signin.NAME)
        self.assertEqual(self.reg.SetValueEx.call_count,1)

    def test_leave_other_copy_alone(self):
        self.reg.QueryValueEx.side_effect=None
        self.reg.QueryValueEx.return_value=('other',self.reg.REG_SZ)
        for enabled in (True,False):
            with self.assertRaises(ValueError): signin.configure(enabled)
        self.reg.CreateKeyEx.assert_not_called()

    def test_source_cannot_register_python(self):
        with patch.object(signin.sys,'frozen',False):
            with self.assertRaises(ValueError): signin.configure(True)
        self.reg.CreateKeyEx.assert_not_called()
