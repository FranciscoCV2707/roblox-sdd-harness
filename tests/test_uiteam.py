import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from tools.rbx import art, gameplan as gp, uicompose, uidirection, uispec, uiteam as t, toolchain as tc


class Team(unittest.TestCase):
    def setUp(self):
        self.data=uicompose.arrange(uispec.generate("juego","Exploración",screens=["menu","hud","inventory"]),
                                    uidirection.direction("aventura"))
        self.offer={"layouts":{"inventory":"radial"}}

    def test_unique_and_safe(self):
        variants=t.distinct(self.data,3,[self.offer]*2,"inventory")
        self.assertEqual(len({uicompose.composition(i) for i in variants}),3)
        self.assertEqual(len({uicompose.contract(i) for i in variants}),1)
        self.assertTrue(all(v["screens"][1]==self.data["screens"][1] for v in variants))
        for invalid in ({"layouts":{"inventory":"unknown"}},dict(self.offer,script=1),{"layouts":{}}):
            with self.assertRaises(ValueError):
                t.apply(self.data,invalid,"inventory")

    def test_preview(self):
        with patch.object(t.native_client,"send") as call,patch.object(t.crew,"herdr") as launch:
            data=t.round_start(self.data,"prueba",4000,"inventory")
            self.assertEqual(len(data["jobs"]),2)
            self.assertNotIn("inspect-key",data["jobs"][0]["prompt"])
            call.assert_not_called()
            launch.assert_not_called()
        self.data["screens"][0]["title"]="private key"
        with self.assertRaises(ValueError):
            t.brief(self.data,"space")

    def test_offline_quota_and_one_use(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(tc,"ROOT",Path(tmp).resolve()),patch.object(gp,"require"), \
                patch.object(t.native_client,"send",return_value=dict(input_tokens=130,output_tokens=8,text=json.dumps(self.offer))) as send:
            row=dict(agent="codex",role="space",spec=self.data,budget=3000,screen="inventory",
                     expires=int(time.time())+140,plan=gp.digest({}))
            key=gp.digest(row)[:24]
            art.save(t.folder(key)/"request.json",row)
            t.worker(key)
            self.assertEqual(gp.read(t.folder(key)/"status.json")["offer"],self.offer)
            with self.assertRaises(FileExistsError):
                t.worker(key)
            self.assertEqual(send.call_count,1)
            row["expires"]=1
            key=gp.digest(row)[:24]
            art.save(t.folder(key)/"request.json",row)
            with self.assertRaises(ValueError):
                t.worker(key)
            self.assertEqual(send.call_count,1)

    def test_simulated_panels(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(tc,"ROOT",Path(tmp).resolve()),patch.object(gp,"require"), \
                patch.object(t.native_client,"check"),patch.object(t.crew,"limit",return_value=2), \
                patch.object(t.autopilot,"git",side_effect=["","ok","ok"]), \
                patch.object(t.native_client,"send",return_value=dict(input_tokens=50,output_tokens=8,text=json.dumps(self.offer))):
            def pane(session,*args):
                if args[:2]==("workspace","create"):
                    return '{"result":{"root_pane":{"pane_id":"p1"}}}'
                if args[:2]==("pane","run"):
                    t.worker(args[-1].split()[-1])
            with patch.object(t.crew,"herdr",side_effect=pane):
                info=t.round_start(self.data,"rbx",3000,"inventory",True)
                self.assertEqual(info["offers"],[self.offer,self.offer])
                self.assertEqual(len(set(info["tickets"])),2)
