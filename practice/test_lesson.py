"""Offline smoke tests. No tunnel, account or hardware required."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class Lesson(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Boop and Chat ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("lesson.py","practice.py"):
            shutil.copy(Path(__file__).with_name(name),self.root)
        self.log = self.root / "receipts.txt"

    def lesson(self,*args,lines=()):
        return subprocess.run([sys.executable,"-I",str(self.root/"lesson.py"),*args],
            input="".join(json.dumps(x)+"\n" for x in lines),capture_output=True,
            text=True,check=True,timeout=10).stdout.splitlines()

    def test_offline(self):
        data=json.loads(self.lesson("--practice")[-1])
        self.assertTrue(data["simulated"])
        self.assertFalse(data["hardware_connected"])
        self.assertRegex(data["receipt_id"],r"^[a-f0-9]{32}$")
        self.assertIn("SIMULATED  LOCAL  "+data["receipt_id"],self.log.read_text())

    def test_tool(self):
        call={"method":"tools/call","params":{"name":"practice_wink","arguments":{}}}
        lines=[dict(id=1,method="initialize"),dict(method="notifications/initialized"),
               dict(id=2,method="tools/list"),dict(call,id=3),dict(call,id=4)]
        replies=list(map(json.loads,self.lesson("--server",lines=lines)))
        self.assertEqual([x["id"] for x in replies],[1,2,3,4])
        self.assertEqual([t["name"] for t in replies[1]["result"]["tools"]],["practice_wink"])
        codes=[json.loads(x["result"]["content"][0]["text"])["receipt_id"] for x in replies[2:]]
        self.assertNotEqual(*codes)
        self.assertEqual([s.split("SIMULATED  TOOL  ")[1] for s in self.log.read_text().splitlines()],codes)

    def test_no_hardware(self):
        lines=[dict(id=1,method="tools/call",params={"name":"wink"}),
               dict(id=2,method="tools/call",params={"name":"practice_wink","arguments":{"seconds":1}})]
        for line in self.lesson("--server",lines=lines):
            self.assertIn("error",json.loads(line))
        self.assertFalse(self.log.exists())
