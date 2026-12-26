"""Fusión de instancias XML con referencias lógicas y huellas de subárbol."""
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from tools.rbx import parts16 as parts, rebirthxml as xml


def place(*children, table=""):
    return ('<roblox version="4">' + "".join(children) + table + '</roblox>').encode()


def item(name, ref=None, props="", children="", kind="Folder"):
    ident = "" if ref is None else f' referent="{ref}"'
    return (f'<Item class="{kind}"{ident}><Properties><string name="Name">{name}</string>'
            f'{props}</Properties>{children}</Item>')


def pointer(key):
    return f'<Ref name="Value">{key}</Ref>'


def script(name, text="return 1", ref=None):
    return item(name, ref, f'<ProtectedString name="Source"><![CDATA[{text}]]></ProtectedString>',
                kind="ModuleScript")


def choice(raw, path):
    return raw, parts.index(raw)[path]["sha256"]


class Parts(unittest.TestCase):
    def test_identical_subtrees_despite_ids_and_serialization(self):
        def pair(a, b, target):
            return place(item("Grupo", a, pointer(target), script("A", ref=b)))
        source = pair("41", "42", "42")
        same = pair("X", "Y", "Y").replace(b"ProtectedString", b"string").replace(b"</Properties><", b"</Properties>\n<")
        changed = pair("X", "Y", "X")
        rows = parts.index(source)
        self.assertEqual(rows, parts.index(same))
        self.assertNotEqual(rows["Grupo"], parts.index(changed)["Grupo"])
        self.assertEqual((rows["Grupo"]["instances"], rows["Grupo"]["scripts"]), (2, 1))
        self.assertEqual(parts.merge(source, {"Grupo": choice(same, "Grupo")}), source)
        self.assertEqual(parts.merge(source, {}), source)

    def test_missing_referents_and_new_scripts_are_supported(self):
        base = place(item("Shared", children=script("A")), item("Preservar"))
        other = place(item("Shared", children=script("A", "return 2") + script("B", "return 3")))
        picks = {key: choice(other, key) for key in ("Shared/B", "Shared/A")}
        result = parts.merge(base, picks)
        self.assertEqual(parts.merge(base, dict(reversed(list(picks.items())))), result)
        self.assertEqual(xml.scripts(result), {"Shared/A": "return 2", "Shared/B": "return 3"})
        self.assertEqual(parts.index(result)["Preservar"], parts.index(base)["Preservar"])
        self.assertEqual(xml.scripts(base), {"Shared/A": "return 1"})

    def test_rewrites_both_directions_and_distinct_variants(self):
        base = place(item("Base", "1", pointer("2")), item("Mapa", "2"), item("Luz", "3"))
        # Todos los ID del candidato colisionan con otras piezas del lugar de origen.
        first = place(item("Base", "3"), item("Mapa", "1", pointer("2"),
                                          item("Pieza", "2", pointer("3"))))
        second = place(item("Mapa", "3"), item("Luz", "1", pointer("3")))
        result = parts.merge(base, {"Mapa": choice(first, "Mapa"), "Luz": choice(second, "Luz")})
        root = ET.fromstring(result)
        main, area, light = root.findall("Item")
        piece = area.find("Item")
        self.assertNotIn(piece.get("referent"), {"1", "2", "3"})
        self.assertEqual(area.findtext("Properties/Ref"), piece.get("referent"))
        self.assertEqual(piece.findtext("Properties/Ref"), main.get("referent"))
        self.assertEqual(main.findtext("Properties/Ref"), area.get("referent"))
        self.assertEqual(light.findtext("Properties/Ref"), area.get("referent"))
        self.assertEqual(parts.index(base)["Base"], parts.index(result)["Base"])

    def test_cross_variant_dependency_on_new_piece(self):
        base = place(item("Base", "1"))
        a = place(item("A", "2", pointer("1")), item("B", "1"))
        b = place(item("B", "2", pointer("null")))
        with self.assertRaises(ValueError):
            parts.merge(base, {"A": choice(a, "A")})
        result = parts.merge(base, {"A": choice(a, "A"), "B": choice(b, "B")})
        root = ET.fromstring(result)
        self.assertEqual(root[1].findtext("Properties/Ref"), root[2].get("referent"))

    def test_cannot_drop_an_external_target(self):
        base = place(item("Base", "1", pointer("3")), item("Grupo", "2", children=item("Hijo", "3")))
        after = place(item("Grupo", "1", children=item("Otro", "3")))
        with self.assertRaises(ValueError):
            parts.merge(base, {"Grupo": choice(after, "Grupo")})

    def test_conflicts_ambiguous_paths_and_stale_selection(self):
        base = place(item("Root", children=item("X") + item("x") + item("a/b") + item("B")))
        donor = place(item("Root", children=script("B") + item("X")))
        self.assertEqual(set(parts.index(base)), {"Root", "Root/B"})
        for picks in ({"Root": (donor, "invalid")}, {"Root": choice(donor, "Root")},
                      {"Root/B": choice(donor, "Root/B")}, {"Root/X": choice(donor, "Root/X")},
                      {"Root": choice(base, "Root"), "Root/B": choice(base, "Root/B")},
                      {"a/b": (base, "")}, {"root": (base, "")}, {"Root": (base,)},
                      {"Missing": choice(base, "Root")}, {"A": (base, ""), "a": (base, "")}):
            with self.subTest(paths=list(picks)), self.assertRaises(ValueError):
                parts.merge(base, picks)

    def test_ambiguous_names_can_move_as_one_indivisible_group(self):
        base = place(item("Room", children=item("Wall")))
        source = place(item("Room", children=item("Block", "x", pointer("y")) + item("Block", "y")))
        result = parts.merge(base, {"Room": choice(source, "Room")})
        self.assertEqual(parts.index(result), parts.index(source))
        self.assertEqual(set(parts.index(result)), {"Room"})

    def test_shared_strings_require_matching_payload(self):
        def table(data):
            return f'<SharedStrings><SharedString md5="X">{data}</SharedString></SharedStrings>'
        shared = '<SharedString name="MeshData">X</SharedString>'
        donor = place(item("A", props=shared), table=table("abc"))
        for raw in (place(item("A")), place(item("A"), table=table("xyz"))):
            with self.assertRaises(ValueError):
                parts.merge(raw, {"A": choice(donor, "A")})
        base = place(item("A"), table=table("abc"))
        result = parts.merge(base, {"A": choice(donor, "A")})
        self.assertEqual(parts.index(result), parts.index(donor))

    def test_invalid_input_and_bounds(self):
        for raw in (b"broken", b'<!DOCTYPE roblox>' + place(item("A")),
                    place(item("A", "dup"), item("B", "dup")), place(item("A", props=pointer("absent"))),
                    place(item("N", props='<SharedString name="Data">key</SharedString>'))):
            with self.assertRaises(ValueError):
                parts.index(raw)
        base, donor = place(item("A")), place(item("B"))
        picks = {"B": choice(donor, "B")}
        with patch.object(xml, "MAX_BYTES", max(len(base), len(donor))), self.assertRaises(ValueError):
            parts.merge(base, picks)
        with patch.object(xml, "MAX_INSTANCES", 1), self.assertRaises(ValueError):
            parts.merge(base, picks)
        with patch.object(parts, "MAX_DONORS", 0), self.assertRaises(ValueError):
            parts.merge(base, picks)
