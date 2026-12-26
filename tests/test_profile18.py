"""Sesiones de ProfileStore con un doble determinista, sin descargas ni claves de Roblox."""
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from tools.rbx import packages18, toolchain as tc

TEMPLATES = tc.ROOT / "tools/integrations18"
FIXTURE = r'''
local Session = require("./ProfileSession")
local function signal()
    local s = {}
    function s:Connect(fn)
        self.fn = fn
        return { Disconnect = function() self.fn = nil end }
    end
    function s:Fire(...)
        if self.fn then self.fn(...) end
    end
    return s
end
local players = { PlayerAdded = signal(), PlayerRemoving = signal() }
local function player(id)
    local p = { Parent = players, UserId = id, signals = {} }
    function p:GetAttributeChangedSignal(name)
        if not self.signals[name] then self.signals[name] = signal() end
        return self.signals[name]
    end
    function p:GetAttribute(name) return self[name] end
    function p:SetAttribute(name,value)
        self[name] = value
        if self.signals[name] then self.signals[name]:Fire() end
    end
    return p
end
local clock = 0
local settings = {
    key = "arena-1", studio = false, universe = 81, live = false,
    winsAttribute = "VenueWins", score = function(p) return p.points end,
    now = function() return clock end,
}
local calls = {}
local provider = {}
local rows = {}
local response
function provider.New(name, template)
    assert(name == "H18_V1_arena-1")
    assert(template.schema == 1 and template.wins == 0 and template.best == 0)
    local function store(mode)
        return { StartSessionAsync = function(_,key,params)
            local rowKey = mode .. "/" .. key
            local p = {
                mode = mode, key = key, Cancel = params.Cancel, Steal = params.Steal,
                active = true, OnSessionEnd = signal(), releases = 0,
                Data = table.clone(rows[rowKey] or template),
            }
            function p:IsActive() return self.active end
            function p:AddUserId(id) self.owner = id end
            function p:EndSession()
                assert(self.active, "doble cierre")
                self.active = false
                self.releases += 1
                rows[rowKey] = table.clone(self.Data)
                self.OnSessionEnd:Fire()
            end
            table.insert(calls,p)
            if response then return response(p) end
            return p
        end }
    end
    local live = store("live")
    live.Mock = store("mock")
    return live
end
'''


class Profile18(unittest.TestCase):
    def exercise(self, code, *, official=False):
        if not tc.resolve("lune"):
            self.skipTest("Se necesita Lune")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            shutil.copy(TEMPLATES / "ProfileSession.luau", root)
            if official:
                raw = packages18.sources(["ProfileStore"])["ProfileStore"]["ProfileStore.luau"]
                (root / "ProfileStore.luau").write_bytes(SERVICES.encode() + raw)
            test = root / "sim.luau"
            test.write_text(FIXTURE + code + '\nprint("session ok")\n', encoding="utf-8")
            self.assertIn("session ok", tc.run("lune", "run", str(test), capture=True, timeout=20))

    def test_mock_by_default_even_with_api_enabled_in_studio(self):
        self.exercise(r'''
for _,test in {{false,false,20,"mock"}, {true,true,20,"mock"}, {true,false,0,"mock"}, {true,false,20,"live"}} do
    settings.live, settings.studio, settings.universe = test[1], test[2], test[3]
    local manager = Session.new(provider, players, settings)
    local p = player(83)
    manager.join(p)
    assert(p.HarnessProfileMode == test[4] and p.HarnessProfileStatus == "ready")
    local profile = calls[#calls]
    assert(profile.mode == test[4] and profile.key == "player_83")
    assert(profile.owner == 83 and not profile.Steal)
    manager.close()
    assert(profile.releases == 1)
end
for _,key in {"", "../demo", "x:y", string.rep("x",41)} do
    settings.key = key
    assert(not pcall(Session.new, provider, players, settings))
end
''')

    def test_wins_deduplicated_by_player_across_rejoins(self):
        self.exercise(r'''
local manager = Session.new(provider, players, settings)
local a,b = player(5),player(6)
manager.join(a)
manager.join(a)
manager.join(b)
assert(#calls == 2)
a.points = 72
a:SetAttribute("VenueWins",1)
a:SetAttribute("VenueWins",1)
for _,n in {0,-1,0.25,math.huge,0/0,"9",true} do a:SetAttribute("VenueWins",n) end
assert(a.HarnessProfileWins == 1 and b.HarnessProfileWins == 0)
a.points = 31
a:SetAttribute("VenueWins",3)
assert(a.HarnessProfileWins == 3 and a.HarnessProfileBest == 72)
a.VenueWins = 4 -- PlayerRemoving antes de la entrega de la señal
manager.leave(a)
assert(not a.signals.VenueWins.fn and not calls[1].OnSessionEnd.fn)
a:SetAttribute("VenueWins",10)
local back = player(5)
manager.join(back)
assert(back.HarnessProfileWins == 4 and back.HarnessProfileBest == 72)
back.points = 91
back:SetAttribute("VenueWins",1)
assert(back.HarnessProfileWins == 5 and back.HarnessProfileBest == 91)
manager.close()
manager.close()
assert(calls[1].releases == 1 and calls[2].releases == 1 and calls[3].releases == 1)
''')

    def test_unavailable_or_malformed_profile_never_replaced_with_defaults(self):
        self.exercise(r'''
for _,case in {"busy", "exception", "future", "bad", "inactive", "timeout"} do
    local manager = Session.new(provider, players, settings)
    local p = player(#calls + 1)
    response = function(profile)
        if case == "busy" then return nil end
        if case == "exception" then error("sin servicio") end
        if case == "future" then profile.Data = {schema = 2, wins = 70} end
        if case == "bad" then profile.Data.wins = -3 end
        if case == "inactive" then profile.active = false end
        if case == "timeout" then clock += 46 end
        return profile
    end
    manager.join(p)
    p:SetAttribute("VenueWins", 42)
    assert(p.HarnessProfileStatus == "failed" and p.HarnessProfileWins == nil)
    local profile = calls[#calls]
    if case == "future" then assert(profile.Data.schema == 2 and profile.Data.wins == 70) end
    if case == "bad" then assert(profile.Data.wins == -3) end
    if case == "timeout" then assert(profile.releases == 1 and profile.Cancel()) end
    if case == "busy" or case == "exception" or case == "inactive" then assert(profile.releases == 0) end
    assert(not p.signals.VenueWins.fn)
end
''')

    def test_session_cancel_on_disconnect_shutdown_and_late_response(self):
        self.exercise(r'''
for i,action in {"early", "disconnect", "shutdown"} do
    local manager = Session.new(provider, players, settings)
    local p = player(15+i)
    response = function(profile)
        coroutine.yield()
        return profile
    end
    local thread = coroutine.create(manager.join)
    assert(coroutine.resume(thread,p))
    local profile = calls[#calls]
    assert(p.HarnessProfileStatus == "loading" and not profile.Cancel())
    p.points = 42
    p:SetAttribute("VenueWins",1)
    p.points = 16
    if action == "disconnect" then manager.leave(p) end
    if action == "shutdown" then manager.close() end
    assert(coroutine.resume(thread))
    if action == "early" then
        assert(p.HarnessProfileWins == 1 and p.HarnessProfileBest == 42)
        profile.active = false
        profile.OnSessionEnd:Fire()
        p:SetAttribute("VenueWins",3)
        assert(profile.Data.wins == 1 and not p.signals.VenueWins.fn)
        assert(p.HarnessProfileStatus == "failed" and profile.releases == 0)
        local attempts = #calls
        manager.join(p)
        assert(#calls == attempts, "PlayerAdded retrasado no puede duplicar victorias")
    else
        assert(profile.Cancel() and p.HarnessProfileStatus == "closed")
        assert(profile.releases == 1 and profile.Data.wins == 0 and p.HarnessProfileWins == nil)
    end
end
''')

    def test_runtime_in_both_project_families(self):
        runtime = (TEMPLATES / "ProfileRuntime.server.luau").read_text(encoding="utf-8")
        self.assertIn('local key = "HARNESS_GAME_ID"', runtime)
        self.assertIn("local live = false", runtime)
        self.exercise(r'''
local venue = {GetAttribute = function(_,key) assert(key == "Score") return 62 end}
local workspace = {FindFirstChild = function(_,key) assert(key == "Venue") return venue end}
local script = {Parent = {ProfileSession = Session}}
local require = function(v) return v end
local config = {}
local services = {
    Players = players,
    RunService = {IsStudio = function() return true end},
    ServerScriptService = {Packages = {ProfileStore = provider}},
    ReplicatedStorage = {Shared = {Config = config}},
}
local game = {GameId = 14}
function game:GetService(name) return services[name] end
function game:BindToClose(fn) self.close = fn end
local task = {spawn = function(fn,p) fn(p) end}
for i=1,2 do
    config.venue = if i == 1 then "restaurant" else nil
    local existing = player(91+i)
    function players:GetPlayers() return {existing} end
''' + runtime.replace('"HARNESS_GAME_ID"', '"arena-1"') + r'''
    local p = player(41+i)
    players.PlayerAdded:Fire(p)
    assert(existing.HarnessProfileStatus == "ready" and p.HarnessProfileStatus == "ready")
    p:SetAttribute("Won",true)
    assert(p.HarnessProfileWins == 0)
    p:SetAttribute("HarnessCampaignBest",128)
    p:SetAttribute(if i == 1 then "VenueWins" else "HarnessCampaignWins",1)
    assert(p.HarnessProfileBest == (if i == 1 then 62 else 128))
    assert(p.HarnessProfileWins == 1)
    players.PlayerRemoving:Fire(p)
    game.close()
    assert(p.HarnessProfileStatus == "closed" and existing.HarnessProfileStatus == "closed")
end
''')

    @unittest.skipUnless(os.environ.get("RBX_TEST_PROFILESTORE") == "1", "Paquete local de ProfileStore opcional")
    def test_verified_official_package_with_local_services(self):
        self.exercise(r'''
local official = require("./ProfileStore")
settings.live, settings.studio = true,true
local manager = Session.new(official,players,settings)
local a,b = player(41), player(42)
manager.join(a)
manager.join(b)
assert(a.HarnessProfileStatus == "ready" and b.HarnessProfileStatus == "ready")
assert(a.HarnessProfileMode == "mock")
a.points = 44
a:SetAttribute("VenueWins",2)
b.points = 18
b:SetAttribute("VenueWins",1)
assert(a.HarnessProfileWins == 2 and b.HarnessProfileWins == 1)
manager.leave(a)
local task = require("@lune/task")
task.wait(0.1)
local c = player(41)
manager.join(c)
assert(c.HarnessProfileWins == 2 and c.HarnessProfileBest == 44)
manager.close()
task.wait(0.1)
''', official=True)


# Solo el proveedor fijado y verificado puede ejecutarse con esta prueba opcional.
# Son servicios locales mínimos de Lune. Se rechaza la sonda de acceso a datos del paquete original.
SERVICES = r'''
local task = require("@lune/task")
local script = {Name = "ProfileStore"}
local Instance = {new=function() return { SetExperimentalFeatures=function() end } end}
local services = {
    RunService = {Heartbeat = {Connect=function() end}, IsStudio=function() return true end},
    DataStoreService = {GetDataStore=function() error("403 - sin acceso de red") end},
    HttpService = {GenerateGUID=function() return "id" end},
    MessagingService = {},
}
local game = {PlaceId=0, JobId="test", GetService=function(_,s) return services[s] end, BindToClose=function() end}
'''
