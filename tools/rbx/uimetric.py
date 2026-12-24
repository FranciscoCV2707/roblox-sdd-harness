"""Predicción estática de espacio y recorridos. La medición definitiva usa TextFits en el cliente."""
from . import uiqa

WIDTHS = dict(hud=254,grid=790,split=850,radial=850,rail=400,track=720,map=820,
              dialogue=760,tree=820,carousel=780,hotbar=980,panel=520)


def estimate(spec, page, device, scale):
    w,h,dx,dy = uiqa.DEVICES[device]
    mode = page["layout"]
    side = mode=="rail" and page["id"]=="hud"
    overlay = mode in ("hud","hotbar") or side
    style = spec["style"]
    width = min(w-dx-24,254 if side else WIDTHS[mode])
    if mode=="hotbar" and device in ("horizontal","tablet") and w-dx>=640:
        width=min(width,w-dx-256)
    gap = style["gap"]
    pad = 8 if overlay else 16
    inner = width-2*pad
    def text(value,size,room=inner):
        return uiqa._height(value,size,max(1,room),scale)
    top = max(110,text(spec["title"],14)+max(30,text(page["title"],24))+text(page["subtitle"],15)+26)
    if overlay:
        top = text(page["subtitle"],15)+6 if page["subtitle"] else 0
    rows = page["items"]
    cols = min(3,max(1,(inner+gap)//(186+gap)))
    ring = mode=="radial" and cols==3 and len(rows)<=8
    tree = mode=="tree" and cols>1
    split = mode=="split" and inner>=480
    stack = mode=="carousel" or (mode=="split" and not split)
    tile = mode in ("hotbar","carousel","grid")
    if mode=="hotbar":
        cols = max(1,min(6,(inner+gap)//(148+gap)))
    elif mode=="dialogue":
        cols = min(2,cols)
    elif not tile and not tree and mode!="radial":
        cols = 1
    room = (inner-gap)//2 if split else (inner*56+99)//100 if mode=="map" and inner>=372+gap else inner
    if mode=="track":
        room -= 24
    cols = 3 if ring else min(len(rows),cols)
    cell = (room-gap*(cols-1))//cols
    heights = []
    action_at = None
    for row in rows:
        tw = cell-28-(32 if "icon" in row and not tile else 0)-(50 if row["kind"]=="toggle" else 0)
        padding = 12 if overlay else dict(compact=12,regular=24,roomy=32)[style["density"]]
        needed = text(row["text"],14 if overlay else 16,tw)+padding
        if row["kind"]=="meter":
            needed += 14
        if action_at is None and row["kind"] in ("button","toggle"):
            action_at = len(heights)
        heights.append(max(46 if overlay else 56,needed+(40 if tile else 0)))
    detail = (126 if split else 60 if ring else 64)+46+max(text(i["text"],18,(room if split else cell if ring else inner)-20) for i in rows)
    start = pad+top+(detail+gap if stack else 0)
    pos,level,y = 0,1,start
    first = None
    step = max(20,gap) if tree or mode=="map" and room<inner else gap
    while pos<len(rows):
        size = min(level,cols) if tree else cols
        y += max(heights[pos:pos+size])
        if action_at is not None and pos<=action_at<pos+size:
            first=y
        pos += size
        level += 1
        y += step
    canvas = y-step+pad
    if ring:
        canvas = start+4*max(max(heights),(detail+1)//2)+3*gap+pad
    elif split:
        canvas = max(canvas,start+detail+pad)
    height = min(h-dy-24,canvas)
    return dict(width=width,height=height,columns=cols,overflow=canvas-height,
                first_action_visible=None if first is None or ring else first<=height,
                fraction=round(width*height/((w-dx)*(h-dy)),3))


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
