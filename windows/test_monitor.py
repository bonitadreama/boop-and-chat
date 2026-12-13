# SPDX-License-Identifier: GPL-3.0-only
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from monitor import recent


class MonitorTest(unittest.TestCase):
    def test_current_physical_only(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'events.sqlite'
            with closing(sqlite3.connect(db)) as con:
                con.execute('CREATE TABLE events(id INTEGER PRIMARY KEY,time REAL,kind TEXT,data TEXT)')
                for override in [{'x':0},{'x':184},{'x':367},{'x':368},{'simulated':True},
                                 {'source':'local'},{'boot_id':'other'},{'physical_touch':False}]:
                    item=dict(boot_id='current',source='waveshare-wifi',physical_touch=True,simulated=False,x=50)
                    item.update(override)
                    con.execute("INSERT INTO events(time,kind,data) VALUES (1,'TAP',?)",(json.dumps(item),))
                con.commit()
            self.assertEqual([s.split()[-1] for s in recent(db,'current')],['Right','Center','Left'])
            self.assertEqual(recent(db,'absent'),[])

