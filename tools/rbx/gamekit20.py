"""Bounded, reproducible tactics lab. One-based cell IDs match Battle.luau."""
from collections import deque
from pathlib import Path
import random
import shutil
import tempfile

from . import gameplan, worldkit

TEMPLATES = Path(__file__).resolve().parents[1] / "gamekit20"
# Ground, wall, cap and sky. Team colours and symbols stay constant across biomes.
PALETTES = {
    "forest": ("56705A", "344341", "B4D48A", "CBE7DA"),
    "desert": ("D49E72", "824C3F", "FFCE7A", "F8E3BA"),
    "arctic": ("C6DEEA", "475E77", "F2FBFF", "CBD7F2"),
}
STYLES = tuple(PALETTES)


def _neighbors(i, n):
    x, z = (i - 1) % n, (i - 1) // n
    if x:
        yield i - 1
    if x < n-1:
        yield i + 1
    if z:
        yield i - n
    if z < n-1:
        yield i + n


def _distances(cells, edges, start):
    dist = [-1] * len(cells)
    dist[start-1] = 0
    queue = deque([start])
    while queue:
        i = queue.popleft()
        for j in edges[i-1]:
            if not cells[j-1] and dist[j-1] < 0:
                dist[j-1] = dist[i-1] + 1
                queue.append(j)
    return dist


def arena(seed, size, units, style):
    """Reject wall pairs that isolate *any* free tile, including the two spawn strips."""
    worldkit.integer(seed, 0, 2**31-1)
    worldkit.integer(size, 9, 31)
    worldkit.integer(units, 1, 10)
    if not size % 2 or style not in STYLES:
        raise ValueError("Tamaño impar de 9 a 31 y estilo forest, desert o arctic.")
    total = size * size
    edges = [list(_neighbors(i, size)) for i in range(1, total+1)]
    home = size * (size//2) + 1
    starts = sorted((z*size+x for x in (1, 2) for z in range(size)),
                    key=lambda i: ((i-1) % size, abs((i-1)//size - size//2)))[:units]
    candidates = [i for i in range(total//2) if 2 <= i % size < size-2]
    rng = random.Random(seed)
    rng.shuffle(candidates)
    cells = [0] * total
    # Block the direct spawn-to-spawn shot; cap wall count even at the largest size.
    cells[total//2] = 1
    for k in candidates:
        cells[k] = cells[-1-k] = 1
        if _distances(cells, edges, home).count(-1) != sum(cells):
            cells[k] = cells[-1-k] = 0
        if sum(cells) >= min(101, total//6):
            break
    dist = _distances(cells, edges, home)
    return dict(seed=seed, size=size, units=units, style=style, palette=list(PALETTES[style]),
                starts=starts+[total+1-i for i in starts], cells=cells, blueDist=dist, redDist=dist[::-1],
                cover=[int(any(cells[j-1] for j in row)) for row in edges],
                edges=[[j for j in row if not cells[j-1]] for row in edges])


def visible(cells, n, a, b):
    """Supercover line, including both touching neighbours at a corner."""
    z, x = divmod(a-1, n)
    v, u = divmod(b-1, n)
    dx, dz = abs(u-x), abs(v-z)
    sx, sz = (1 if x < u else -1), (n if z < v else -n)
    ix = iz = 0
    while ix < dx or iz < dz:
        cross = (2*ix+1)*dz - (2*iz+1)*dx
        if (cross <= 0 and cells[a+sx-1]) or (cross >= 0 and cells[a+sz-1]):
            return False
        if cross <= 0:
            a += sx
            ix += 1
        if cross >= 0:
            a += sz
            iz += 1
        if cells[a-1]:
            return False
    return True


def battle(board):
    """Discrete no-input reference for checking the exported Luau implementation."""
    n, units = board["size"], board["units"]
    pos, hp = board["starts"].copy(), [100]*(units*2)
    cover = board["cover"]
    shots = hits = 0
    winner = "draw"
    for tick in range(1, 121):
        for side in ((tick+board["seed"]) % 2, (tick+board["seed"]+1) % 2):
            focus = None
            dist = board["redDist" if side == 0 else "blueDist"]
            for i in range(side*units, (side+1)*units):
                if hp[i] <= 0:
                    continue
                a, target, best = pos[i], None, -1
                z, x = divmod(a-1, n)
                for j in range((1-side)*units, (2-side)*units):
                    if hp[j] <= 0:
                        continue
                    b = pos[j]
                    v, u = divmod(b-1, n)
                    d = abs(u-x) + abs(v-z)
                    score = 160 - hp[j] - 3*d + 25*(j == focus) - 8*cover[b-1]
                    if d <= 10 and score > best and visible(board["cells"], n, a, b):
                        target, best = j, score
                if target is not None:
                    focus = target
                    shots += 1
                    if (board["seed"] + tick*7 + (i % units)*3) % 5:
                        hits += 1
                        hp[target] -= 34 - 8*cover[pos[target]-1]
                    continue
                # Prefer forward cover. A teammate owns its cell until it moves or dies.
                step, best = a, -10**6
                for b in board["edges"][a-1]:
                    if dist[b-1] > dist[a-1] or any(h > 0 and p == b for p, h in zip(pos, hp)):
                        continue
                    score = -4*dist[b-1] + 3*cover[b-1]
                    if score > best:
                        step, best = b, score
                pos[i] = step
            if max(hp[:units]) <= 0 or max(hp[units:]) <= 0:
                winner = "blue" if side == 0 else "red"
                break
            if any(hp[i] > 0 and dist[pos[i]-1] == 0 for i in range(side*units, (side+1)*units)):
                winner = "blue" if side == 0 else "red"
                break
        if winner != "draw":
            break
    return dict(winner=winner, ticks=tick, shots=shots, hits=hits, blue_alive=sum(h > 0 for h in hp[:units]),
                red_alive=sum(h > 0 for h in hp[units:]))


def report(board):
    free = board["cells"].count(0)
    metrics = battle(board)
    metrics.update(reachable_pct=round(100 * (len(board["cells"])-board["blueDist"].count(-1)) / free, 2),
                   cover_pct=round(100 * sum(c and not w for c, w in zip(board["cover"], board["cells"])) / free, 2),
                   path_length=board["redDist"][board["starts"][0]-1],
                   parts_estimate=3 + 2*sum(board["cells"]) + 6*board["units"])
    return {**{k: board[k] for k in ("seed", "size", "units", "style")}, "metrics": metrics,
            "studio_verified": False, "simulation": "bot_vs_bot"}


def simulate(*, seed: int, size: int, units: int, style: str):
    return report(arena(seed, size, units, style))


def export(out: Path, *, seed: int, size: int, units: int, style: str):
    path = Path(out).absolute()
    if ".." in path.parts or path.resolve() != path or path.exists() or path.is_symlink():
        raise ValueError("Usa un destino nuevo sin enlaces ni referencias al directorio superior.")
    board = arena(seed, size, units, style)
    result = report(board)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        stage = Path(tmp)/"arena"
        for folder, names in (("src/client", ["Controls.client"]), ("src/server", ["Arena.server", "Battle"]),
                              ("tests/luau", ["run"]), ("src/shared", [])):
            (stage/folder).mkdir(parents=True)
            for name in names:
                file = name+".luau"
                shutil.copyfile(gameplan.local(TEMPLATES, file), stage/folder/file)
        for name, val in (("src/shared/Config", board), ("tests/luau/Expected", result["metrics"])):
            (stage/(name+".luau")).write_bytes(("return " + worldkit._literal(val) + "\n").encode())
        project = {**worldkit.PROJECT, "name": "Arena20"}
        (stage/"default.project.json").write_bytes(gameplan.encode(project).encode())
        (stage/"simulation.json").write_bytes(gameplan.encode(result).encode())
        if path.exists() or path.is_symlink():
            raise ValueError("El destino ya existe.")
        stage.rename(path)
    return dict(result, project="default.project.json", tests="tests/luau/run.luau")
