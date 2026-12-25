"""Usa el perfil y la cola de escritura de las campañas en cada servidor de una partida continua."""
from . import commercekit, commerceoffers, market13, gameplan as gp, toolchain as tc


def install(spec,cfg,out):
    tc.write(out/"src/server/Hooks.luau",gp.local(tc.ROOT,"tools/worldkit/Hooks.luau").read_bytes())
    tc.write(out/"src/server/Career.server.luau",gp.local(tc.ROOT,"tools/venue/Career.server.luau").read_bytes())
    ledger=dict(spec,mechanics=[],goals=[dict(id="win",kind="quest",count=1,reward=cfg["winReward"])])
    if spec["monetization"]=="free":
        return commercekit.install(ledger,out)
    ledger["store"]=market13.catalog(spec)
    result=commerceoffers.install(ledger,out)
    tc.write(out/"src/server/Style.server.luau",gp.local(tc.ROOT,"tools/venue/Style.server.luau").read_bytes())
    return result
