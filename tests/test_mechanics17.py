"""Efectos de la terna, límites y compatibilidad de las reglas anteriores."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import mechanics17 as rules, toolchain as tc, worldkit


def sources(family):
    group = "venue" if family == "venue" else "worldkit"
    return {rules.RULES: rules._template(group + "/Rules.luau")}


def spec():
    return dict(title="Ruta", seed=73, players=3, cooperative=True, reset_seconds=8,
                palette=dict.fromkeys(("sky", "ground", "accent", "secondary", "ink"), "113355"),
                goals=[dict(id=f"g{n}", kind=kind, count=3, reward=8, label="Prueba")
                       for n, kind in enumerate(worldkit.KINDS)])


class Mechanics(unittest.TestCase):
    def test_foreign_script_or_unknown_style_does_not_run(self):
        with patch.object(tc, "run", side_effect=AssertionError):
            for family, slot in (("venue", "a"), ("campaign", "b"), ("tycoon", "a"), ("venue", "d")):
                with self.assertRaises(ValueError):
                    rules.render(family, slot, {rules.RULES: 'error("código ajeno")'}, {})
            with patch.dict(rules.TEMPLATES, {"venue/Rules.luau": "0"*64}):
                with self.assertRaisesRegex(ValueError, "Cambiaron"):
                    rules._compile("venue", "a", {})

    def test_six_different_server_modules_only(self):
        for family in ("venue", "campaign"):
            base = sources(family)
            outputs = {rules._compile(family, slot, base) for slot in "abcdef"}
            self.assertEqual(len(outputs), 6)
            self.assertNotIn(base[rules.RULES], outputs)
            self.assertEqual(base, sources(family))


@unittest.skipUnless(tc.resolve("lune"), "Se necesita Lune para ensayar las reglas de la terna.")
class RuleSimulation(unittest.TestCase):
    def run_script(self, folder, text):
        entry = folder / "run.luau"
        entry.write_text(text, encoding="utf8")
        return tc.run("lune", "run", str(entry), capture=True, timeout=20)

    def test_venue_profiles_use_the_requested_game_and_seed(self):
        for kind, target in (("restaurant", 1), ("tycoon", 6), ("horror", 5)):
            cfg = dict(venue=kind, target=target, seed=321, difficulty="hard")
            counts = []
            for slot in "abcdef":
                result, report = rules.render("venue", slot, sources("venue"), cfg)
                self.assertEqual(set(result), {rules.RULES})
                self.assertTrue(0 < report["score"] <= 100)
                row = report["metrics"]
                self.assertTrue(row["simulated"])
                self.assertEqual(row["sessions"], 256)
                self.assertEqual(row["seed"], cfg["seed"])
                self.assertTrue(0 < row["wins"] <= row["sessions"])
                counts.append(row["activations"])
            self.assertGreater(len(set(counts)), 1)

    def test_venue_bonus_after_valid_actions_only(self):
        script = """local r = require("./Rules")
local s = r.new("restaurant", 2, "normal", 3)
local t = r.new("tycoon", 4, "normal", 3)
local h = r.new("horror", 5, "normal", 3)
assert(r.act(s, "table", 1, 0))
assert(r.act(t, "rack", 1, 0))
assert(r.act(h, "fuse", 1, 0))
assert(not r.act(s, "table", 1, 0))
assert(not r.act(t, "rack", 1, 1))
assert(not r.act(h, "fuse", 1, 1))
assert(s.boosts == 0 and t.boosts == 0 and h.boosts == 0)
if r.variantRule == "a" then
    assert(r.act(s, "table", 1, 1) and r.act(s, "stove", 1, 2))
    assert(s.tables[1].changeAt == 4 and s.boosts == 2)
    local capacity = t.capacity
    assert(r.act(t, "rack", 2, 5) and t.capacity > capacity)
    assert(r.act(h, "fuse", 2, 3) and not r.strike(h, 12))
elseif r.variantRule == "b" then
    local deadline = s.tables[1].deadline
    assert(r.act(s, "table", 1, 8) and s.tables[1].deadline > deadline)
    assert(r.act(t, "rack", 2, 40) and t.racks[1] == "active" and t.heat[1] == 0)
    assert(r.strike(h, 9) and r.act(h, "fuse", 2, 10) and h.score == h.startHealth)
else
    assert(r.act(s, "table", 1, 1) and s.boosts == 0)
    local deadline = s.tables[1].deadline
    assert(r.act(s, "table", 2, 2) and s.tables[1].deadline > deadline)
    assert(r.act(t, "rack", 2, 12) and t.heat[1] == 2)
    assert(r.act(h, "fuse", 2, 8) and not r.strike(h, 12))
end
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for slot in "abc":
                text = rules._compile("venue", slot, sources("venue"))
                (root / "Rules.luau").write_text(text, encoding="utf8")
                self.run_script(root, script)
                original = (tc.ROOT / "tools/venue/check.luau").read_text(encoding="utf8")
                self.assertIn("ok - venue", self.run_script(root, original))

    def test_campaign_real_objectives_and_legacy_cases(self):
        cfg = spec()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Config.luau").write_text("return " + worldkit._literal(worldkit.normalize(cfg)),
                                               encoding="utf8")
            for slot in "abcdef":
                update, report = rules.render("campaign", slot, sources("campaign"), cfg)
                self.assertEqual(report["metrics"]["actions"], 32 * len(cfg["goals"]) * 3)
                self.assertEqual(report["metrics"]["wins"], 32)
                self.assertGreater(report["metrics"]["activations"], 0)
                (root / "Rules.luau").write_text(update[rules.RULES], encoding="utf8")
                for path in ("tools/worldkit/run.luau", "tools/production/Bots.luau"):
                    original = (tc.ROOT / path).read_text(encoding="utf8")
                    script = original.replace("../../src/server/", "./").replace("../../src/shared/", "./")
                    self.assertIn("ok 1", self.run_script(root, script))

    def test_campaign_character_effects_are_consumed_once(self):
        # Dobles locales. El comportamiento real de Humanoid se comprueba en Studio.
        fake = """
local human = { Health = 50, MaxHealth = 70, WalkSpeed = 10, Parent = true }
function human:GetAttribute(key) return self[key] end
function human:SetAttribute(key,value) self[key] = value end
local character = { Humanoid = human }
function character:FindFirstChildOfClass(name) return self[name] end
local finish, shield = nil, nil
local task = { delay = function(t,f) assert(t == 3) finish = f end }
local Instance = { new = function(cls) assert(cls == "ForceField") return {} end }
local game = { GetService = function(_, key)
    assert(key == "Debris")
    return { AddItem = function(_, item, t) assert(t == 4) shield = item end }
end }
"""
        test = """
local s = Rules.new(1)
local goal = { kind="collect", count=3, reward=15, cost=0, grant=0 }
local cfg = { goals={goal,goal}, reset_seconds=4 }
assert(Rules.act(s, cfg, 1, 1))
if Rules.variantRule ~= "c" then
    assert(not s.charged)
    assert(Rules.act(s, cfg, 1, if Rules.variantRule == "a" then 6 else 9))
end
assert(s.charged)
Rules.assist(s, character)
assert(not s.charged)
Rules.assist(s, character)
if Rules.variantRule == "a" then
    assert(human.WalkSpeed == 16 and finish)
    assert(Rules.act(s,cfg,1,7))
    Rules.assist(s, character)
    assert(human.WalkSpeed == 16)
    finish()
    assert(human.WalkSpeed == 10)
elseif Rules.variantRule == "b" then
    assert(human.Health == 70)
else
    assert(shield and shield.Parent == character)
end
assert(s.inventory == 0 and not s.won)
"""
        with tempfile.TemporaryDirectory() as tmp:
            for slot in "abc":
                src = rules._compile("campaign", slot, sources("campaign"))
                self.run_script(Path(tmp), fake + src.removesuffix("return Rules\n") + test)

    def test_rhythm_window_and_single_shared_reserve(self):
        script = """
local rules = require("./Rules")
local s = rules.new("tycoon", 4, "normal", 1)
assert(rules.act(s, "rack", 1, 0))
local initial = s.capacity
assert(not rules.act(s, "rack", 1, 1) and s.boosts == 0)
assert(rules.act(s, "rack", 2, 2))
assert(s.boosts == 1 and s.heat[1] == 0)
assert(rules.act(s, "tech", 1, 14))
assert(rules.act(s, "upgrade", 1, 31))
assert(rules.act(s, "rack", 3, 37))
assert(not rules.act(s, "rack", 3, 38))
if rules.variantRule == "e" then
    assert(s.boosts == 2 and s.capacity == initial)
    assert(rules.act(s, "rack", 4, 38) and s.boosts == 2)
else
    assert(s.boosts == 1 and s.capacity == initial + 12)
    assert(rules.act(s, "rack", 4, 40) and s.boosts == 1)
end
assert(s.status == "won")
"""
        with tempfile.TemporaryDirectory() as tmp:
            for slot in "ef":
                (Path(tmp) / "Rules.luau").write_text(rules._compile("venue", slot, sources("venue")), encoding="utf8")
                self.run_script(Path(tmp), script)

    def test_campaign_delayed_bonuses_cannot_stack_or_revive(self):
        setup = """
local deferred = {}
local task = {delay = function(dt, fn) assert(not deferred[dt]); deferred[dt] = fn end}
local h = {Health = 50, MaxHealth = 100, Parent = true}
function h:GetAttribute(name) return self[name] end
function h:SetAttribute(name, value) self[name] = value end
local avatar = {FindFirstChildOfClass = function() return h end}
"""
        body = """
local s = Rules.new(1)
local goal = {kind = "collect", count = 2, cost = 0, grant = 2, reward = 5}
local cfg = {goals = {goal, goal}, reset_seconds = 5}
assert(Rules.act(s, cfg, 1, 1) and not s.charged)
assert(Rules.act(s, cfg, 1, 4) and s.charged)
Rules.assist(s, avatar)
assert(not s.charged)
assert(Rules.act(s, cfg, 2, 5))
assert(Rules.act(s, cfg, 2, 7) and s.charged)
Rules.assist(s, avatar)
assert(s.won and s.inventory == 4 and s.score == 10)
if Rules.variantRule == "e" then
    assert(h.VariantRegen)
    deferred[1]()
    assert(h.Health == 56)
    h.Health = 0
    deferred[2]()
    assert(h.Health == 0)
    h.Health = 50
    assert(Rules.reset(s, s.restart))
    deferred[3]()
    assert(h.Health == 50 and not h.VariantRegen)
else
    assert(h.VariantArmor and h.MaxHealth == 115 and h.Health == 65)
    deferred[5]()
    assert(not h.VariantArmor and h.MaxHealth == 100)
    deferred = {}
    s.charged = true
    Rules.assist(s, avatar)
    h.MaxHealth = 140
    deferred[5]()
    assert(h.MaxHealth == 140)
end
"""
        with tempfile.TemporaryDirectory() as tmp:
            for slot in "ef":
                code = rules._compile("campaign", slot, sources("campaign"))
                self.run_script(Path(tmp), setup + code.removesuffix("return Rules\n") + body)
