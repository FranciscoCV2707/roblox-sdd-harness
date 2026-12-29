"""Cobertura dinámica, cinco donantes y aislamiento de controles previos."""
import argparse
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.rbx import board16, govern15, parts16, score16, selection19, toolchain as tc, variants16 as v


def xml(name, value):
    return (f'<roblox version="4"><Item class="Folder"><Properties>'
            f'<string name="Name">{name}</string><string name="Tag">{value}</string>'
            f'</Properties></Item></roblox>').encode()


class Slots(unittest.TestCase):
    def setUp(self):
        self.parser = argparse.ArgumentParser()
        v.register(self.parser.add_subparsers())

    def command(self, *args):
        return self.parser.parse_args(["variants", "generate", "seis", *args])

    def test_counts_and_compatibility(self):
        for count in (3, 4, 5, 6):
            self.assertEqual(len(v.active_slots(self.command("--count", str(count)))[0]), count)
        self.assertEqual(len(v.active_slots(self.command("--four"))[0]), 4)
        self.assertEqual(len(v.active_slots(self.command("--f-place", "F.rbxlx"))[0]), 6)
        for tier, count in zip(("ultraeco", "eco", "balanceado", "rendimiento"), range(3, 7)):
            with patch.object(govern15, "automatic", return_value=tier):
                self.assertEqual(len(v.active_slots(self.command("--count", "auto"))[0]), count)
        with self.assertRaises(ValueError):
            v.active_slots(self.command("--count", "4", "--f-design", "extra.json"))

    def test_five_distinct_donors(self):
        base = xml("base", "untouched")
        picks = {}
        for slot in "bcdef":
            raw = xml(slot, slot.upper())
            picks[slot] = (raw, parts16.index(raw)[slot]["sha256"])
        result = parts16.index(parts16.merge(base, picks))
        self.assertEqual(set(result), set("bcdef") | {"base"})
        self.assertEqual(result["base"], parts16.index(base)["base"])
        extra = xml("g", "extra")
        with self.assertRaises(ValueError):
            parts16.merge(base, dict(picks, g=(extra, parts16.index(extra)["g"]["sha256"])))

    def test_six_inputs_and_explicit_contract(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            inputs = []
            for slot in "abcdef":
                path = tc.ROOT / (slot + ".rbxlx")
                path.write_bytes(xml("Lugar", slot))
                inputs.extend(["--place" if slot == "a" else "--" + slot + "-place", str(path)])
            status = v.run(self.command(*inputs, "--title", "Seis", "--private", "--no-extra-cost"))
            self.assertEqual(list(status["variants"]), list("abcdef"))
            self.assertFalse(status["billing"] or status["sent"])
            state = v.load(v.home("seis"))
            state["slots"].pop("d")
            v.save(v.home("seis"), state)
            with self.assertRaises(ValueError):
                v.load(v.home("seis"))

    def test_six_way_selection_and_fallback(self):
        rows = {s: dict(sha256=s * 64, quality=10*i, eligible=True) for i, s in enumerate("abcdef")}
        row = dict(score16.rank(rows), blocked={k: [] for k in rows})
        self.assertEqual(row["winner"], "f")
        self.assertEqual([k for k,_ in selection19.options({"ui":row}, ["ui"])], list("fedcba"))
        html = board16.render(dict(variants=rows, components={"ui":row}, selection={"ui":"f"}), {})
        self.assertIn("Selección F", html)
        self.assertEqual(html.count("<meter "), 6)
