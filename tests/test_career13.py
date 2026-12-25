import tempfile
import unittest
from pathlib import Path

from tools.rbx import career13, produce13, venue13, toolchain as tc


class Career(unittest.TestCase):
    def test_attach(self):
        for value in (True,False):
            with self.subTest(value=value),tempfile.TemporaryDirectory() as dirname:
                path=Path(dirname)
                plan=venue13.plan(dict(venue="tycoon",persistence=value))
                cfg=produce13.config_for(plan["spec"])
                produce13.generate(path,plan,cfg)
                result=career13.install(plan["spec"],cfg,path)
                self.assertEqual(result["persistence"],value)
                self.assertFalse(result["sales"])
                hooks=(path/"src/server/Hooks.luau").read_text(encoding="utf8")
                self.assertEqual("Progress_tycoon" in hooks,value)
                self.assertNotIn("GAMEKEY",hooks)
                self.assertNotIn("ROUTE_VERSION",hooks)

    def test_resume(self):
        if not tc.resolve("lune"):
            self.skipTest("Lune")
        for case in ("profile","campaign","receipt"):
            tc.run("lune","run","tools/commercekit/check-"+case+".luau",capture=True)

    def test_late_load_and_repeat(self):
        if not tc.resolve("lune"):
            self.skipTest("Lune")
        script=(tc.ROOT/"tools/venue/Career.server.luau").read_text(encoding="utf-8")
        script=script.replace('require(game:GetService("ReplicatedStorage").Shared.Config)',"{winReward=15}").replace("require(script.Parent.Hooks)","adapter")
        with tempfile.TemporaryDirectory() as t:
            file=Path(t)/"test.luau"
            file.write_text("""
local onJoin, onLeave, onWin
local joined={PlayerAdded={Connect=function(_,f) onJoin=f end},PlayerRemoving={Connect=function(_,f) onLeave=f end},GetPlayers=function() return {} end}
local game={GetService=function() return joined end}
local p={Parent=joined,TotalWins=4,VenueWins=1,GetAttribute=function(self,k)return self[k]end,SetAttribute=function(self,k,v)self[k]=v end,
  GetAttributeChangedSignal=function()return {Connect=function(_,f) onWin=f end}end}
local adapter={join=function()return true end,ready=function()return true end,leave=function(person) person.left=true end,
   progress=function(person,_,_,_,won,xp) assert(won and xp==15) person.TotalWins+=1 end}
"""+script+"""
onJoin(p)
assert(p.TotalWins==5 and p.CareerRank==3 and p.CareerNext==15)
onWin()
assert(p.TotalWins==5)
p.VenueWins=2
onWin()
assert(p.TotalWins==6)
onLeave(p)
assert(p.left)
""",encoding="utf8")
            tc.run("lune","run",str(file),capture=True)
