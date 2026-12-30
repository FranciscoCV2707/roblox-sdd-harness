"""Predicción estática de espacio y recorridos. La medición definitiva usa TextFits en el cliente."""
from . import uiqa

WIDTHS = dict(hud=254,grid=790,split=850,radial=850,rail=400,track=720,map=820,
              dialogue=760,tree=820,carousel=780,hotbar=980,panel=520)


def estimate(spec, page, device, scale):
    """Replica las decisiones de distribución de uiclient.layout con texto estimado."""
    w, h, dx, dy = uiqa.DEVICES[device]
    w, h = w - dx, h - dy
    mode = page["layout"]
    side = mode == "rail" and page["id"] == "hud"
    overlay = mode in ("hud", "hotbar") or side
    compact = w < 480 or h < 400
    touch = device not in ("monitor", "portatil", "tv")
    style = spec["style"]
    width, cap = min(w - 24, 254 if side else WIDTHS[mode]), h - 24
    if mode == "hotbar" and touch and w >= 640:
        width = min(width, w - 256)
    if overlay:
        width = min(width, w*h // 360)
        cap = min(cap, max(72, w*h // (5*width)))
    gap, pad = style["gap"], 8 if overlay else 16
    inner = width - 2*pad

    def text(value, size, room=inner):
        return uiqa._height(value, size, max(1, room), scale)

    sub = text(page["subtitle"], 15)
    title = max(30, text(page["title"], 24))
    if overlay:
        top = sub + 6 if page["subtitle"] else 0
    elif compact:
        top = title + 4 + (sub + 10 if page["subtitle"] else 8)
    else:
        top = max(110, text(spec["title"], 14, inner - 72) + title + sub + 26)

    rows = list(page["items"])
    cols = min(3, max(1, (inner + gap) // (186 + gap)))
    ring = mode == "radial" and cols == 3 and len(rows) <= 8
    tree = mode == "tree" and cols > 1
    split = mode == "split" and inner >= 480
    stack = mode == "carousel" or (mode == "split" and not split)
    tiles = mode in ("hotbar", "carousel", "grid")
    mapped = mode == "map" and cols > 1
    if mode == "hotbar":
        cols = max(1, min(6, (inner + gap) // ((120 if compact and w >= 480 else 148) + gap)))
    elif mode == "dialogue":
        cols = min(2, cols)
    elif not tiles and not tree and mode != "radial":
        cols = 1
    room = (inner - gap)//2 if split else (inner*56 + 99)//100 if mapped else inner
    if mode == "track":
        room -= 24
    cols = 3 if ring else min(len(rows), cols)
    paired = (compact and overlay and cols == 1 and
              [r["kind"] for r in rows] == ["meter", "meter", "button"])
    if paired:
        gap = 4
    cell = (room - gap*(cols - 1))//cols
    action = next((i for i, row in enumerate(rows) if row["kind"] in ("button", "toggle")), None)
    if overlay and action is not None:
        rows.insert(0, rows.pop(action))
        action = 0
    heights = []
    for i, row in enumerate(rows):
        small = (paired and i > 0) or (compact and mode == "hotbar" and row["kind"] == "meter")
        tile = tiles and not (compact and (cols == 1 or overlay)) and "icon" in row and row["kind"] != "toggle"
        left = 8 if small or tile else 46 if "icon" in row else 14
        right = 64 if row["kind"] == "toggle" else 8 if tile or small else 14
        tw = ((inner - gap)//2 if paired and i > 0 else cell) - left - right
        padding = 4 if small else 12 if overlay else dict(compact=12, regular=24, roomy=32)[style["density"]]
        needed = text(row["text"], 14 if overlay else 16, tw) + padding
        needed += (14 if row["kind"] == "meter" else 0) + (40 if tile else 0)
        heights.append(max(46 if overlay else 56, needed))

    sheet = inner - gap - room if split else cell if ring else inner
    tight = compact and stack
    caption = max(text(i["text"], 18, sheet - (68 if tight else 20)) for i in rows)
    detail = max(52, caption + 16) if tight else (126 if split else 60 if ring else 64) + 46 + caption
    start = pad + top + (detail + gap if stack else 0)
    pos, level, y = 0, 1, start
    first = None
    step = max(20, gap) if tree or mapped else gap
    while pos < len(rows):
        size = 2 if paired and pos == 1 else min(level, cols) if tree else cols
        band = max(heights[pos:pos+size])
        if action is not None and pos <= action < pos + size:
            first = y + heights[action]
        pos += size
        level += 1
        y += step + band
    canvas = y - step + pad
    if ring:
        canvas = start + 4*max(max(heights), (detail+1)//2) + 3*gap + pad
    elif split:
        canvas = max(canvas, start + detail + pad)
    collapsed = overlay and canvas > cap and top > 0
    if collapsed:
        canvas -= top
        if first is not None:
            first -= top
    height = min(cap, canvas)
    return dict(width=width, height=height, columns=cols, overflow=canvas-height, paired=paired,
                collapsed_subtitle=collapsed, compact=compact, overlay=overlay, touch=touch,
                first_action_visible=None if first is None or ring else first <= height,
                fraction=round(width*height/(w*h), 4))


def journeys(spec):
    pages={p["id"]:p for p in spec["screens"]}
    paths={spec["start"]:[]}
    queue=[spec["start"]]
    while queue:
        key=queue.pop(0)
        for item in pages[key]["items"]:
            if "to" in item and item["to"] not in paths:
                paths[item["to"]]=paths[key]+[item["id"]]
                queue.append(item["to"])
    return paths
