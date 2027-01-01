"""El candidato cambia con Luau. Los derivados válidos conservan la huella de su receta."""
from copy import deepcopy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import test_models28
import test_soundstage29
from tools.rbx import (artstage29, cache33, forge27, gameplan as gp, models28, preview29,
                       soundstage29, stages29, toolchain as tc)


class Media(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for ctx in (patch.object(tc, "ROOT", self.root),
                    patch.dict(os.environ, RBX_FRESH_MEDIA="0", HARNESS_FRESH="0")):
            ctx.start()
            self.addCleanup(ctx.stop)
        plan = test_models28.example()
        plan.update(artstage=dict(surfaces=[dict(id="Madera", style="wood", color="#A6846D", model="Farol")]),
                    soundstage=dict(previews={"abrir": "click"}), environment=dict(lighting="day"))
        self.s = dict(id="puesto", schema=7, plan=plan, assets={}, accepted={}, approval="a"*64, blender=False)

    def produce(self):
        state = self.s
        cache = cache33.Media(state)
        marker, _ = forge27.package(state, None, media=cache)
        path = f"build/games/{state['id']}/{marker[:16]}"
        root = self.root/path
        root.mkdir(parents=True)
        models = models28.produce(root, state["plan"], blender=state["blender"], cache=cache)
        reports = stages29.produce(root, state, cache)
        hashes = {p.relative_to(root).as_posix(): tc.file_sha(p) for p in root.rglob("*") if p.is_file()}
        info = dict(root=path, marker=marker, workshops=reports, models=models, hashes=hashes)
        cache.record(info)
        state.setdefault("builds", {})[marker] = info
        return info

    def test_one_model_changed_other_items_reused(self):
        plan = self.s["plan"]
        model = dict(deepcopy(plan["models"][0]), id="Otra", at=[9, 0, 4])
        plan["models"].append(model)
        first = self.produce()
        model["parts"][0]["color"] = "#DD2233"
        self.s["approval"] = "b"*64
        with patch.object(artstage29, "_textures", side_effect=AssertionError), \
             patch.object(soundstage29, "produce", side_effect=AssertionError), \
             patch.object(models28.sculpt, "generate", wraps=models28.sculpt.generate) as render:
            second = self.produce()
        self.assertEqual(render.call_count, 1)
        self.assertEqual(second["media_cache"]["reused"], ["art/Madera", "audio", "models/Farol"])
        self.assertEqual(second["media_cache"]["generated"], ["models/Otra"])
        self.assertEqual(second["media_cache"]["rechecked"], ["environment"])
        self.assertNotEqual(first["marker"], second["marker"])
        self.s["approval"] = "c"*64
        with patch.dict(os.environ, RBX_FRESH_MEDIA="1"):
            fresh = self.produce()
        self.assertEqual(fresh["media_cache"]["reused"], [])
        self.assertEqual(fresh["hashes"], second["hashes"])

    def test_selective_invalidation_linked_model_and_audio(self):
        first = self.produce()
        self.s["plan"]["models"][0]["parts"][0]["size"] = [1.1, .4, 1.4]
        second = self.produce()
        self.assertEqual(second["media_cache"]["reused"], ["audio"])
        self.s["plan"]["soundstage"]["previews"]["abrir"] = "door"
        third = self.produce()
        self.assertEqual(third["media_cache"]["generated"], ["audio"])
        self.assertNotEqual(third["hashes"]["audio/previews/abrir-1.wav"],
                            first["hashes"]["audio/previews/abrir-1.wav"])

    def test_corrupt_files_or_reports_never_imported(self):
        first = self.produce()
        old = self.root/first["root"]
        (old/"art/Madera/normal.png").write_bytes(b"changed")
        (old/"models/Farol/preview.png").unlink()
        first["workshops"]["soundstage"]["listened"] = True
        self.s["approval"] = "b"*64
        second = self.produce()
        self.assertFalse(second["media_cache"]["reused"])
        self.assertFalse(second["workshops"]["soundstage"]["listened"])
        self.assertEqual(first["hashes"], second["hashes"])

    def test_paths_local_build_scope_and_receipts(self):
        first = self.produce()
        label = "models/Farol"
        def restore():
            cache = cache33.Media(self.s)
            cache.prepare(self.s)
            return cache.restore(label, self.root/"output")
        with patch.dict(first, root="build/games/otro/" + first["marker"][:16]):
            self.assertIsNone(restore())
        with patch.dict(self.s, id="otra"):
            self.assertIsNone(restore())
        with patch.dict(self.s["plan"], model_profile="full"):
            self.assertIsNone(restore())
        with patch.object(tc, "VERSION", "changed"):
            self.assertIsNone(restore())
        with patch.dict(os.environ, HARNESS_FRESH="1"):
            self.assertIsNone(restore())
        with patch.dict(first["hashes"], {"models/Farol/model.glb": "0"*64}):
            self.assertIsNone(restore())
        out = self.root/first["root"]/label
        (out/"do-not-export.lua").write_bytes(b"foreign")
        self.assertTrue(restore())
        self.assertFalse((self.root/"output/do-not-export.lua").exists())

    def test_no_symlink_or_hardlink_to_other_project(self):
        first = self.produce()
        location = self.root/first["root"]/"models/Farol/model.glb"
        moved = self.root/"other.glb"
        location.rename(moved)
        for operation in ("symlink_to", "hardlink_to"):
            try:
                getattr(location, operation)(moved)
            except OSError:
                continue
            media = cache33.Media(self.s)
            media.prepare(self.s)
            self.assertIsNone(media.restore("models/Farol", self.root/"output"))
            self.assertFalse((self.root/"output").exists())
            location.unlink()

    def test_sample_permissions_and_original_bytes_rechecked(self):
        assets = self.s["assets"] = test_soundstage29.authorized()
        sample = self.root/"assets/soundstage/PasoA.wav"
        sample.parent.mkdir(parents=True)
        soundstage29.audiowave._write(sample, soundstage29.audiofx.synthesize("impact", 42, 0, "organic"))
        self.s["plan"]["soundstage"]["samples"] = dict(abrir=dict(alias="PasoA", sha256=tc.file_sha(sample)))
        old = self.produce()
        self.assertEqual(forge27.package(self.s, None)[0], old["marker"])
        assets["PasoA"]["permission"] = "Licencia revisada y confirmada."
        self.assertNotEqual(forge27.package(self.s, None)[0], old["marker"])
        assets["PasoA"]["permission"] = "?"
        with self.assertRaises(forge27.WorkshopError):
            forge27.package(self.s, None)
        assets["PasoA"]["permission"] = "Grabación propia de prueba"
        sample.write_bytes(b"replaced")
        with self.assertRaisesRegex(forge27.WorkshopError, "muestra"):
            forge27.package(self.s, None)

    def test_blender_worker_and_executable_bound_only_when_requested(self):
        plain = forge27.package(self.s, None)[0]
        self.s["blender"] = True
        with patch.object(cache33, "_blender", return_value="A"):
            first = forge27.package(self.s, None)[0]
        with patch.object(cache33, "_blender", return_value="B"):
            second = forge27.package(self.s, None)[0]
        self.assertEqual(len({plain, first, second}), 3)

    @unittest.skipUnless(tc.types_ready() and tc.resolve("rojo") and tc.resolve("luau-lsp"), "Requiere setup")
    def test_luau_edit_build_rechecks_compiled_candidate(self):
        self.s["plan"]["models"] = test_models28.example()["models"]
        first = forge27.build(self.s, None)
        self.s["builds"] = {first["marker"]: first}
        self.s["accepted"]["v2"] = dict(code={"src/server/Update.server.luau": "--!strict\nprint(2)\n"})
        with patch.object(models28.sculpt, "generate", side_effect=AssertionError), \
             patch.object(soundstage29, "produce", side_effect=AssertionError), \
             patch.object(artstage29, "_textures", side_effect=AssertionError):
            second = forge27.build(self.s, None)
        self.assertFalse(second["media_cache"]["generated"])
        self.assertEqual(set(first["media_cache"]["generated"]), set(second["media_cache"]["reused"]))
        self.assertNotEqual(first["place_sha256"], second["place_sha256"])
        forge27.audit(second)

    @unittest.skipUnless(tc.types_ready() and tc.resolve("rojo") and tc.resolve("luau-lsp"), "Requiere setup")
    def test_preview_caches_only_own_id(self):
        path = self.root/"scene.json"
        plan = self.s["plan"]
        tc.write(path, gp.encode(plan).encode())
        self.assertFalse(preview29.create("puesto", path.name)["media_cache"]["reused"])
        plan["environment"]["lighting"] = "mist"
        tc.write(path, gp.encode(plan).encode())
        old = preview29.create("puesto", path.name)
        self.assertFalse(old["media_cache"]["generated"])
        self.assertFalse(old["published"] or old["ready"])
