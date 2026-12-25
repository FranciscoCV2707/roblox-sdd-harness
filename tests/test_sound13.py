import unittest
from unittest.mock import patch
from tools.rbx import sound13


class Audio(unittest.TestCase):
    def test_no_ids(self):
        with patch.object(sound13.audiorights,"examine") as reread:
            self.assertFalse(any(sound13.verified(dict(silent=True)).values()))
            reread.assert_not_called()

    def test_authorized_ids(self):
        take=dict(silent=False,id="demo",take="main",export_sha256="a")
        record=dict(passed=True,export_sha256="a",ids={key:"rbxassetid://"+str(i+1)
            for i,key in enumerate(["base","lead","victory","warning"])})
        with patch.object(sound13.audiorights,"examine", return_value=(None,None,record)):
            self.assertEqual(sound13.verified(take),dict(music=1,action=2,win=3,lose=4))
            record["passed"]=False
            with self.assertRaises(ValueError):
                sound13.verified(take)
