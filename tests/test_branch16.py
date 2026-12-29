"""Git privado de variantes. Las únicas escrituras de Git ocurren en un directorio temporal."""
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import branch16 as git


def xml(label):
    return (f'<roblox version="4"><Item class="Folder"><Properties><string name="Name">{label}'
            '</string></Properties></Item></roblox>').encode()


BASE = xml("Inicio")
GAMES = {"a": BASE, "b": xml("Playa"), "c": xml("Bosque")}


@unittest.skipUnless(shutil.which("git"), "Historial opcional sin Git instalado")
class Branches(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = self.root / "Juego de montaña" / ".agent-team/variants/nivel"

    def test_common_base_versions_and_unchanged_branches(self):
        saved = git.record(self.folder, BASE, GAMES)
        self.assertEqual(git.record(self.folder, BASE, GAMES), saved)
        self.assertEqual(saved["base"], saved["branches"]["a"])
        work = git.record(self.folder, BASE, {"b": xml("Parque"), "final": GAMES["c"]})
        self.assertEqual(work["branches"]["c"], saved["branches"]["c"])
        self.assertEqual(git.history(self.folder, "b"),
                         [work["branches"]["b"], saved["branches"]["b"], saved["base"]])
        self.assertEqual(git.read(self.folder, "b", saved["branches"]["b"]), GAMES["b"])
        self.assertEqual(git.read(self.folder, "final", work["branches"]["final"]), GAMES["c"])
        repo = Path(work["repo"])
        self.assertEqual(git._git(repo, "ls-tree", "--name-only", "a").splitlines(),
                         [b"Huella.json", b"Juego.rbxlx"])
        self.assertFalse((self.folder / ".git").exists())
        self.assertEqual(git._git(repo, "remote"), b"")

    def test_scope_and_incompatible_base(self):
        initial = git.record(self.folder, BASE, GAMES)
        for value in ("HEAD", "--all", initial["base"][:12], initial["branches"]["c"], "0" * 40):
            with self.assertRaises(ValueError):
                git.read(self.folder, "b", value)
        for name in ("no", "../b", "a^", "final"):
            with self.assertRaises(ValueError):
                git.history(self.folder, name)
        with self.assertRaises(ValueError):
            git.record(self.folder, xml("distinto"), {"a": GAMES["b"]})
        self.assertEqual(git.record(self.folder, BASE, GAMES), initial)

    def test_failed_transaction_has_no_partial_branch_updates(self):
        before = git.record(self.folder, BASE, GAMES)
        newer = git.record(self.folder, BASE, {"c": xml("Monte")})
        old = dict(before["branches"], base=before["base"])
        with patch.object(git, "_heads", return_value=old), self.assertRaises(ValueError):
            git.record(self.folder, BASE, {"a": GAMES["b"], "final": xml("Pista")})
        self.assertEqual(git.history(self.folder, "a"), [before["base"]])
        self.assertEqual(git.history(self.folder, "c")[0], newer["branches"]["c"])
        with self.assertRaises(ValueError):
            git.history(self.folder, "final")

    def test_reject_inconsistent_receipt(self):
        saved = git.record(self.folder, BASE, GAMES)
        repo = Path(saved["repo"])
        commit = saved["branches"]["b"]
        place = git._git(repo, "rev-parse", commit + ":Juego.rbxlx").strip()
        wrong = git._git(repo, "rev-parse", "c:Huella.json").strip()
        tree = git._git(repo, "mktree", data=b"100644 blob " + wrong + b"\tHuella.json\n100644 blob "
                        + place + b"\tJuego.rbxlx\n").decode().strip()
        modified = git._git(repo, "commit-tree", tree, "-p", commit, "-m", "Prueba").decode().strip()
        git._git(repo, "update-ref", "refs/heads/b", modified, commit)
        with self.assertRaisesRegex(ValueError, "huella"):
            git.read(self.folder, "b", modified)

    def test_no_inherited_settings_or_hooks(self):
        bad = self.root / "config-no-valida"
        bad.write_text("esto no es config", encoding="utf8")
        with patch.dict(os.environ, GIT_CONFIG_GLOBAL=str(bad), GIT_DIR=str(self.root / "otro"),
                        GIT_CONFIG_COUNT="3", GIT_OBJECT_DIRECTORY=str(self.root / "objetos")):
            repo = Path(git.record(self.folder, BASE, GAMES)["repo"])
            self.assertFalse((self.root / "objetos").exists())
            hook = repo / "hooks/reference-transaction"
            hook.parent.mkdir()
            hook.write_bytes(b"#!/bin/sh\nexit 1\n")
            hook.chmod(0o755)
            git.record(self.folder, BASE, {"final": xml("Otra")})
            (repo / "config").write_bytes(git.CONFIG + b"[include]\n path = invalid\n")
            with self.assertRaises(ValueError):
                git.history(self.folder, "a")

    def test_extra_branches_retain_their_history(self):
        saved = git.record(self.folder, BASE, {**GAMES, "d": xml("Sol"), "e": xml("Ritmo"), "f": xml("Valor")})
        for key in "ef":
            self.assertEqual(git.history(self.folder, key), [saved["branches"][key], saved["base"]])

    def test_bounds_and_invalid_branches(self):
        for choices in ({}, {"g": BASE}, {"../escape": BASE}, {"a": b""}, {"b": 4}):
            with self.assertRaises(ValueError):
                git.record(self.folder, BASE, choices)
        with patch.object(git.rebirthxml, "MAX_BYTES", 2), self.assertRaises(ValueError):
            git.record(self.folder, BASE, GAMES)
        self.assertFalse(self.folder.exists())

    def test_no_symlinks(self):
        repo = Path(git.record(self.folder, BASE, GAMES)["repo"])
        try:
            (repo / "objects/link").symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest("El entorno de pruebas no admite enlaces simbólicos.")
        with self.assertRaises(ValueError):
            git.history(self.folder, "a")
