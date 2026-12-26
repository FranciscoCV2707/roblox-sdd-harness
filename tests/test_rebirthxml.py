"""Comparar XML sin ejecutar código de la copia de Studio ni imprimirlo."""
import json
import unittest
from unittest.mock import patch

from tools.rbx import rebirthxml as xml


def model(*items):
    return ('<roblox version="4">' + "".join(items) + '</roblox>').encode()


def item(kind, name, props="", children=""):
    return (f'<Item class="{kind}"><Properties><string name="Name">{name}</string>'
            f'{props}</Properties>{children}</Item>')


def script(name, source="return 12", *, extra="", tag="ProtectedString"):
    return item("ModuleScript", name, f'<{tag} name="Source"><![CDATA[{source}]]></{tag}>' + extra)


class RebirthXML(unittest.TestCase):
    def test_rojo_and_studio_sources_are_only_in_explicit_export(self):
        secret = 'local priv = "abc_xyz"<"z" and true\nreturn priv'
        group = item("Folder", "Shared", children=script("Spawn", secret, tag="string"))
        data = model(item("ReplicatedStorage", "ReplicatedStorage", children=group), script("Other"))
        summary = xml.inspect(data)
        self.assertEqual((summary["instances"], summary["scripts"], summary["exportable"]), (4, 2, 2))
        self.assertEqual(summary["classes"]["ModuleScript"], 2)
        self.assertEqual(xml.scripts(data), {"ReplicatedStorage/Shared/Spawn": secret, "Other": "return 12"})
        self.assertNotIn("abc_xyz", json.dumps(summary))
        self.assertFalse(xml.compare(data, data)["changes"])
        self.assertFalse(xml.compare(data, data.replace(b"ProtectedString", b"string"))["changes"])

    def test_add_remove_edit_and_nested_properties(self):
        def part(x):
            return item("Part", "Display", f'<Vector3 name="Size"><X>{x}</X><Y>2</Y><Z>2</Z></Vector3>')
        before = model(part(1), script("Camera"), item("Folder", "Old"))
        after = model(part(2), script("Camera", "return 'private_value'"), script("Controls"))
        report = xml.compare(before, after)
        self.assertEqual([report[k] for k in ("added", "removed", "changed", "script_changes")], [1, 1, 2, 2])
        self.assertEqual({c["path"]: c["properties"] for c in report["changes"]},
                         {"Camera": ["Source"], "Controls": ["Source", "Name"], "Display": ["Size"], "Old": ["Name"]})
        self.assertNotIn("private_value", json.dumps(report))
        self.assertFalse(report["truncated"])
        self.assertTrue(any("scripts" in s for s in report["warnings"]))

    def test_studio_metadata_and_presentation_do_not_change_properties(self):
        raw = model(item("Folder", "Root", '<bool name="Enabled">true</bool>'))
        saved = (b'<?xml version="1.0" encoding="utf-8"?>'
                 b'<roblox xmlns:xmime="http://www.w3.org/2005/05/xmlmime" version="4">'
                 b'<External>null</External><Item class="Folder" referent="RBX123">'
                 b'<Properties>\n<bool name="Enabled">true</bool><string name="Name">Root</string>'
                 b'</Properties></Item></roblox>')
        self.assertFalse(xml.compare(raw, saved)["changes"])
        self.assertEqual(xml.compare(raw, raw.replace(b'Folder', b'Model'))["changes"][0]["properties"], ["@class"])

    def test_path_safety_includes_non_script_siblings_and_duplicate_ancestors(self):
        group = item("Folder", "Group", children=script("Good"))
        linked = '<Content name="LinkedSource"><url>rbxassetid://1</url></Content>'
        raw = model(group, group, script("Foo"), item("Part", "fOO"), script("aux"),
                    script("../secret"), script(".."), script("C:\\bad"), script("Case"),
                    script("Net", extra=linked), script("A/B"), script(""), script("Bad", ""))
        self.assertEqual(xml.scripts(raw), {"Case": "return 12"})
        self.assertGreaterEqual(len(xml.inspect(raw)["warnings"]), 2)
        self.assertEqual(xml.compare(raw, raw)["changed"], 0)

    def test_reject_unsafe_xml_and_malformed_hierarchy(self):
        raw = model(script("Panel"))
        for data in [b"", b"not a document", b"<roblox/>", raw[:-2], raw.decode().encode("utf-16"),
                     b'<!DOCTYPE roblox SYSTEM "file:///missing">' + raw,
                     b'<!DOCTYPE roblox [<!ENTITY inject "foo">]>' + raw.replace(b"Panel", b"&inject;"),
                     b'<?load data?>' + raw, model(item("Script", "Bad", '<string name="Name">X</string>')),
                     model("<Unexpected>" + script("Hidden") + "</Unexpected>"),
                     model(item("Folder", "X", "<string>value</string>"))]:
            with self.subTest(data=data[:48]), self.assertRaises(ValueError):
                xml.inspect(data)

    def test_input_limits_and_preview_prioritizes_scripts(self):
        sample = model(script("test"))
        for key in ("MAX_BYTES", "MAX_INSTANCES", "MAX_DEPTH", "MAX_NODES"):
            with self.subTest(key=key), patch.object(xml, key, 0), self.assertRaises(ValueError):
                xml.inspect(sample)
        with patch.object(xml, "MAX_CHANGES", 1), patch.object(xml, "MAX_PROPERTIES", 1):
            changes = xml.compare(model(item("Folder", "A")), model(script("Z"), script("Y")))
            self.assertEqual(changes["script_changes"], 2)
            self.assertTrue(changes["truncated"])
            self.assertEqual(len(changes["changes"]), 1)
            self.assertEqual(changes["changes"][0]["properties"], ["Source"])
