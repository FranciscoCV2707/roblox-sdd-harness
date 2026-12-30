"""Medidas agregadas del PlayerGui de una copia local durante Play. Sin texto ni rutas de nodos."""
from html import escape


# Se añade al mismo comando de cliente que verifica la cámara y la huella de la copia.
# GetInsetArea y AbsolutePosition usan coordenadas relativas a CoreUISafeInsets.
PROBE = """
local function measure()
    assert(run:IsRunning() and run:IsClient())
    local player = assert(game:GetService("Players").LocalPlayer)
    local gui = assert(player:FindFirstChildOfClass("PlayerGui"))
    local service = game:GetService("GuiService")
    local full = service:GetInsetArea(Enum.ScreenInsets.None)
    local safe = service:GetInsetArea(Enum.ScreenInsets.CoreUISafeInsets)
    local width, height = full.Max.X-full.Min.X, full.Max.Y-full.Min.Y
    assert(width > 0 and height > 0 and safe.Max.X > safe.Min.X and safe.Max.Y > safe.Min.Y)
    local m = {width=math.round(width), height=math.round(height), objects=0, controls=0, texts=0,
        text_unfit=0, text_clipped=0, overlaps=0, tiny=0, outside=0, unsafe=0, partial=false}
    local hits, grid = {}, {}
    local occupied, visited = 0, 0

    -- Unión aproximada de los rectángulos visibles, sin contar dos veces una celda.
    local function cover(x, y, r, b)
        local x1 = math.ceil(32*(x-full.Min.X)/width - 0.5)
        local x2 = math.ceil(32*(r-full.Min.X)/width - 0.5) - 1
        local y1 = math.ceil(18*(y-full.Min.Y)/height - 0.5)
        local y2 = math.ceil(18*(b-full.Min.Y)/height - 0.5) - 1
        for j = y1, y2 do
            for i = x1, x2 do
                local k = j*32+i
                if not grid[k] then
                    grid[k] = true
                    occupied += 1
                end
            end
        end
    end

    local function inspect(o, left, top, right, bottom)
        local p, s = o.AbsolutePosition, o.AbsoluteSize
        local x, y = math.max(left, p.X), math.max(top, p.Y)
        local r, b = math.min(right, p.X+s.X), math.min(bottom, p.Y+s.Y)
        -- Un elemento desplazado completamente fuera de una lista no está en pantalla.
        if r <= x or b <= y then return end
        local control = o.Interactable and ((o:IsA("GuiButton") and o.Active)
            or (o:IsA("TextBox") and o.TextEditable))
        local text = (o:IsA("TextLabel") or o:IsA("TextButton") or o:IsA("TextBox"))
            and o.TextTransparency < 1 and o.TextBounds.X > 0
        local image = (o:IsA("ImageLabel") or o:IsA("ImageButton")) and o.ImageTransparency < 1
        if not (control or text or image or o.BackgroundTransparency < 1) then return end
        m.objects += 1
        if (control or text) and (x < full.Min.X or y < full.Min.Y or r > full.Max.X or b > full.Max.Y) then
            m.outside += 1
        end
        x, y = math.max(x, full.Min.X), math.max(y, full.Min.Y)
        r, b = math.min(r, full.Max.X), math.min(b, full.Max.Y)
        if r <= x or b <= y then return end
        cover(x, y, r, b)
        if text then
            m.texts += 1
            if not o.TextFits then m.text_unfit += 1 end
            if o.TextBounds.X > r-x+1 or o.TextBounds.Y > b-y+1 then m.text_clipped += 1 end
        end
        if control then
            m.controls += 1
            if math.min(r-x, b-y) < 44 then m.tiny += 1 end
            if x < safe.Min.X or y < safe.Min.Y or r > safe.Max.X or b > safe.Max.Y then
                m.unsafe += 1
            end
            if #hits >= 256 then m.partial = true return end
            for _, h in hits do
                if math.min(r,h[3])-math.max(x,h[1]) > 1 and math.min(b,h[4])-math.max(y,h[2]) > 1 then
                    m.overlaps += 1
                end
            end
            table.insert(hits, {x,y,r,b})
        end
    end

    local function walk(parent, depth, inScreen, left, top, right, bottom)
        if depth > 64 then m.partial = true return end
        for _, o in parent:GetChildren() do
            visited += 1
            if visited > 4096 then m.partial = true return end
            if o:IsA("ScreenGui") then
                if o.Enabled then walk(o, depth+1, true, left, top, right, bottom) end
            elseif inScreen and o:IsA("GuiObject") then
                if not o.Visible or (o:IsA("CanvasGroup") and o.GroupTransparency >= 1) then continue end
                inspect(o, left, top, right, bottom)
                if o.ClipsDescendants or o:IsA("ScrollingFrame") or o:IsA("CanvasGroup") then
                    local p, s = o.AbsolutePosition, o.AbsoluteSize
                    walk(o, depth+1, true, math.max(left,p.X), math.max(top,p.Y),
                        math.min(right,p.X+s.X), math.min(bottom,p.Y+s.Y))
                else
                    walk(o, depth+1, true, left, top, right, bottom)
                end
            elseif o:IsA("Folder") then
                walk(o, depth+1, inScreen, left, top, right, bottom)
            end
        end
    end
    walk(gui, 0, false, -math.huge, -math.huge, math.huge, math.huge)
    m.coverage_pct = math.round(100*occupied/(32*18))
    return m
end
local ok, layout = pcall(measure)
return result({framed=true, layout=if ok then layout else nil})
"""

ISSUES = {
    "text_unfit": ("textos sin espacio", "Amplía las etiquetas o permite varias líneas."),
    "text_clipped": ("posibles recortes", "Comprueba el área visible y el recorte de contenedores."),
    "tiny": ("controles menores de 44 px", "Deja al menos 44 × 44 px de área táctil visible."),
    "overlaps": ("pares superpuestos", "Separa controles y comprueba qué acción recibe el toque."),
    "outside": ("elementos fuera de pantalla", "Revisa el anclaje y los márgenes de textos y controles."),
    "unsafe": ("controles fuera del área segura", "Ubica los controles dentro de CoreUISafeInsets."),
}
COUNTS = ("objects", "controls", "texts", *ISSUES)


def analyze(data):
    """Aceptar exclusivamente el esquema acotado. Una toma parcial nunca equivale a cero problemas."""
    if (not isinstance(data, dict) or set(data) != {*COUNTS, "width", "height", "coverage_pct", "partial"}
            or type(data["partial"]) is not bool
            or any(type(n) is not int or not 0 <= n <= 32768 for k, n in data.items() if k != "partial")
            or min(data["width"], data["height"]) < 1 or data["coverage_pct"] > 100
            or data["objects"] > 4096 or max(data["controls"], data["texts"], data["outside"]) > data["objects"]
            or max(data["text_unfit"], data["text_clipped"]) > data["texts"]
            or max(data["tiny"], data["unsafe"]) > data["controls"]
            or data["overlaps"] > min(data["controls"], 256) * (min(data["controls"], 256)-1) // 2
            or (data["controls"] > 256 and not data["partial"])):
        return dict(status="unavailable", recommendations=["Sin medición válida de PlayerGui. Revisa el cliente en Play."])
    tips = [tip for key, (_, tip) in ISSUES.items() if data[key]]
    if data["coverage_pct"] >= 60:
        tips.append("Comprueba si la interfaz oculta la acción durante la partida.")
    if data["partial"]:
        status = "partial"
        tips.append("Muestra limitada por tamaño o profundidad. Revisa el resto de la interfaz en Studio.")
    elif not data["objects"]:
        status = "empty"
        tips.append("No se observaron elementos de interfaz. Comprueba el momento de la captura.")
    else:
        status = "review" if tips else "observed"
    return dict(status=status, metrics=data, recommendations=tips)


def summary(report):
    result = {}
    for screen in ("desktop", "mobile"):
        rows = [report["captures"][s][screen]["layout"] for s in report["slots"]]
        result[screen] = dict(
            states={k: sum(row["status"] == k for row in rows)
                    for k in ("observed", "review", "partial", "empty", "unavailable")},
            affected_slots={k: [s for s, row in zip(report["slots"], rows) if row.get("metrics", {}).get(k)]
                            for k in ISSUES})
    return result


def render(row):
    m = row.get("metrics")
    details = ""
    if m:
        parts = [f'{m["width"]} × {m["height"]} px', f'{m["controls"]} controles', f'{m["texts"]} textos',
                 f'cobertura ≈ {m["coverage_pct"]} %']
        alerts = [f"{m[key]} {label}" for key, (label, _) in ISSUES.items() if m[key]]
        details = "<p>" + escape(" · ".join(parts)) + "</p>"
        if alerts:
            details += "<strong>" + escape(" · ".join(alerts)) + "</strong>"
    tips = row["recommendations"]
    if tips:
        return details + "<ul>" + "".join(f"<li>{escape(tip)}</li>" for tip in tips) + "</ul>"
    return details + "<p>Sin alertas de distribución en esta muestra.</p>"
