"""El audio de escritorio y el que se reproduce en el lugar son rutas independientes."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import (audioexternal, audiofx, audioqa, audiowave, dispatch27, forge27,
                       fusion16, gameplan as gp, gameproduction, soundstage29 as s, toolchain as tc)


def authorized():
    return {name: dict(id=i, kind="audio", permission="Grabación propia de prueba")
            for i, name in enumerate(("PasoA", "PasoB", "Zona", "Base", "Pulso"), 1)}


def live():
    return dict(soundstage=dict(events={"paso": ["PasoA", "PasoB"], "aire": ["Zona"]},
                                layers={"base": "Base", "pulse": "Pulso"}, initial="menu", bpm=120))


class SoundstageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def test_optional_and_private(self):
        dispatch27._privacy(dispatch27._task(s.GUIDE, "a"*32))
        self.assertEqual(s.sources({}), {})
        self.assertFalse(s.produce(self.root, {})["runtime"])
        self.assertFalse((self.root/"audio").exists())
        code = s.sources(live(), authorized())[s.SCRIPT]
        self.assertNotIn("Grabación propia", code)
        self.assertNotIn("rbxassetid://1", code)
        self.assertIn('assets["PasoA"]', code)
        self.assertIn('bus.Name = "GameAudio"', code)

    def test_invalid_recipe_or_raw_ids(self):
        for data in ({}, {"previews": {"a": "unknown"}}, {"events": {"a": [123]}},
                     {"events": {"../fx": ["PasoA"]}}, {"events": {"end": ["PasoA"]*2}},
                     {"events": {"paso": ["PasoC"]}}, {"layers": {"base": "123"}},
                     {"previews": {"con": "door"}}, {"bpm": True, "soundfont": True},
                     {"soundfont": "true"}, {"soundfont": True, "provider": "external"},
                     {"layers": {"base": "Base", "pulse": "Base"}}, {"events": {"a": ["PasoA"]}, "initial": []},
                     {"previews": {str(i): "wind" for i in range(18)}}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                s.produce(self.root, dict(soundstage=data), authorized())
        for asset in (dict(kind="mesh"), dict(id=0), dict(permission=""), dict(id=True)):
            assets = authorized()
            assets["PasoA"].update(asset)
            with self.assertRaises(ValueError):
                s.sources(live(), assets)
        self.assertFalse((self.root/"audio").exists())

    def test_wav_and_editable_bridges_are_local_only(self):
        plan = dict(soundstage=dict(previews={"pisar": "step", "golpe": "impact"}, soundfont=True, bpm=94))
        self.assertFalse(s.sources(plan))
        with patch.object(audioexternal, "_score", side_effect=AssertionError), \
                patch.object(tc, "fetch", side_effect=AssertionError):
            report = s.produce(self.root, plan)
            (self.root/"copy").mkdir()
            self.assertEqual(report, s.produce(self.root/"copy", plan))
        self.assertFalse(report["runtime"] or report["listened"] or report["published"])
        self.assertEqual(report, gp.read(self.root/"audio/report.json"))
        for row in report["previews"].values():
            self.assertEqual(len({f["sha256"] for f in row["files"]}), 2)
            for info in row["files"]:
                path = self.root/"audio"/info["path"]
                self.assertEqual(tc.file_sha(path), info["sha256"])
                self.assertTrue(audioqa.inspect(path, False)["passed"])
        song = gp.read(self.root/"audio/music-skill/song.json")
        self.assertEqual(song["clock"]["tempo"], [[0, 94]])
        self.assertTrue(all(t["engine"] == "soundfont" and not t["notes"] for t in song["tracks"]))
        fx = gp.read(self.root/"audio/sfx-skill/project.json")
        self.assertEqual([s["id"] for s in fx["sounds"]], ["golpe", "pisar"])
        with self.assertRaises(ValueError):
            s.produce(self.root, plan)

    def test_sample_requires_approved_alias_and_pinned_wav(self):
        wav = self.root/"assets/soundstage/PasoA.wav"
        wav.parent.mkdir(parents=True)
        audiowave._write(wav, audiofx.synthesize("impact", 42, 0, "organic"))
        sample = dict(alias="PasoA", sha256=tc.file_sha(wav))
        plan = dict(soundstage=dict(previews={"paso": "step"}, samples={"paso": sample}))
        with patch.object(tc, "ROOT", self.root):
            with self.assertRaises(ValueError):
                s.sources(plan)
            report = s.produce(self.root, plan, authorized())
            row = report["previews"]["paso"]
            self.assertEqual(row["sample"], sample)
            path = self.root/"audio"/row["files"][0]["path"]
            self.assertGreater(len(audioqa._read(path)), len(audiofx.synthesize("step", 42, 0, "organic")))
            wav.write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "huella"):
                s.sources(plan, authorized())

    def test_preview_failure_is_atomic(self):
        with patch.object(audioqa, "inspect", return_value={"passed": False}), self.assertRaises(ValueError):
            s.produce(self.root, dict(soundstage=dict(previews={"puerta": "door"})))
        self.assertFalse((self.root/"audio").exists())

    @unittest.skipUnless(tc.types_ready() and all(tc.resolve(t) for t in ("rojo", "luau-lsp", "lune")), "setup")
    def test_compile_and_inspect_generated_game(self):
        assets = authorized()
        code = {**s.sources(live(), assets), "src/server/Test.server.luau": "--!strict\nprint(0)"}
        state = dict(id="escena", approval="e"*64, assets=assets, plan={}, accepted=dict(test=dict(code=code)))
        _, files = forge27.package(state, None)
        for key, value in files.items():
            tc.write(self.root/key, value.encode())
        gameproduction.analyze(self.root)
        path = self.root/"Juego.rbxlx"
        tc.run("rojo", "build", str(self.root/"default.project.json"), "-o", str(path), capture=True)
        evidence = fusion16.check(path.read_bytes())
        self.assertEqual(evidence["compiled"], 3)
        self.assertFalse(evidence["executed"])

    @unittest.skipUnless(tc.resolve("lune"), "setup")
    def test_runtime_with_mock_services(self):
        script = self.root/"audio.luau"
        # Probar el adaptador del cliente y el mezclador juntos. Las voces son dobles de prueba.
        script.write_text("""local function signal()
    local connection = {}
    function connection:Connect(fn) self.fn = fn return self end
    function connection:Disconnect() self.fn = nil end
    return connection
end
local sounds, bus = {}, nil
local Instance = {}
function Instance.new(kind)
    local obj = {IsLoaded=true,TimeLength=8,TimePosition=0,IsPlaying=false}
    function obj:Destroy() self.dead=true end
    function obj:Play() self.IsPlaying=true end
    if kind == "Sound" then table.insert(sounds,obj)
    else bus=obj obj.Event=signal() end
    return obj
end
local workspace = {}
local part = {IsA=function(_,n) return n=="BasePart" end, IsDescendantOf=function(_,v) return v==workspace end}
local typeof = function(v) return if v==part then "Instance" else type(v) end
local script = {Destroying=signal()}
local signals = {SoundService={FindFirstChild=function() return nil end},RunService={Heartbeat=signal()},
    ReplicatedStorage={Shared={Assets={PasoA="rbxassetid://1",PasoB="rbxassetid://2",Zona="rbxassetid://3",
    Base="rbxassetid://4",Pulso="rbxassetid://5"}}}}
local game = {GetService=function(_,name) return signals[name] end}
local require = function(value) return value end
local clock=0
local os = {clock=function() return clock end}
do
""" + s.sources(live(), authorized())[s.SCRIPT] + """
end
local update=signals.RunService.Heartbeat.fn
update(1)
assert(#sounds==2 and sounds[1].IsPlaying and sounds[2].Volume==0)
local send=bus.Event.fn
send("state","action")
update(1)
assert(sounds[2].Volume>0)
send("play","paso",part)
assert(sounds[3].Parent==part and sounds[3].SoundId=="rbxassetid://1")
send("play","paso")
assert(#sounds==3)
clock=1
send("play","paso")
assert(sounds[4].SoundId=="rbxassetid://2")
send("play","unknown")
send("play","paso.1")
assert(#sounds==4)
send("loop","aire")
update(1)
send("loop","aire")
assert(#sounds==5 and sounds[5].Looped)
send("stop","aire")
update(1)
assert(sounds[5].dead)
send("volume",0,1,1)
assert(sounds[1].Volume==0)
script.Destroying.fn()
assert(bus.dead and not bus.Event.fn and not signals.RunService.Heartbeat.fn)
for _,s in sounds do assert(s.dead) end
""", encoding="utf-8")
        tc.run("lune", "run", str(script), capture=True)
