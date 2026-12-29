"""Reglas de servidor para las variantes locales. Solo Lune y plantillas propias intervienen en el ensayo."""
import json
from pathlib import Path
import tempfile

from . import gameplan as gp, toolchain as tc, worldkit


RULES = "src/server/Rules.luau"
# Huellas de texto con saltos LF. Ni los scripts importados ni una caché de
# compilación modificada pueden decidir qué código se ejecuta en Lune.
TEMPLATES = {
    "worldkit/Rules.luau": "4f971274595fa54217d514dd869f5ee567c4eef0f483cdf536e30fc128f8db02",
    "venue/Rules.luau": "f3faa53c77bcdf51c7fb3acda0ebebf3cae431c253382ffcdcf6779ede7afac9",
    "venue/Balance.luau": "738e00d6c965ce39f3d75072004cdca7838cd24762aa7eae6d1bb8b38662d6b6",
}
NAMES = {"a": "Racha", "b": "Rescate", "c": "Relevos", "d": "Pulso",
         "e": "Compás", "f": "Reserva"}
TRIGGERS = {
    "a": "s.previous ~= 0 and now - s.actionAt <= 5",
    "b": "s.previous ~= 0 and now - s.actionAt >= 8",
    "c": "station ~= s.previous",
    "d": "s.pulse % 3 == 0",
    "e": "s.previous ~= 0 and now - s.actionAt >= 2 and now - s.actionAt <= 6",
}
FIELDS = """	previous: number,
	actionAt: number,
	boosts: number,
"""
INITIAL = """		previous = 0,
		actionAt = 0,
		boosts = 0,
"""
# Los bonos se calculan después de una acción válida, jamás al recibir un intento rechazado.
VENUE = {
    "a": """
	if s.kind == "restaurant" then
		local order = s.tables[i]
		if order.stage == "cooking" then
			order.changeAt -= 1
		elseif order.stage == "empty" then
			s.score += 4
		else
			order.deadline += 2
		end
	elseif s.kind == "tycoon" then
		if s.tech then
			s.score += 3
		else
			s.capacity += 5
		end
	else
		s.strikeAt = math.max(s.strikeAt, now + 10)
	end""",
    "b": """
	if s.kind == "restaurant" then
		for _, order in s.tables do
			if order.stage == "ordered" or order.stage == "cooking" or order.stage == "ready" then
				order.deadline += 6
			end
		end
	elseif s.kind == "tycoon" then
		for j, status in s.racks do
			if status == "hot" then
				s.racks[j] = "active"
			end
			s.heat[j] = 0
		end
		if s.tech then
			s.score += 4
		end
	else
		s.score = math.min(s.startHealth, s.score + 1)
	end""",
    "c": """
	if s.kind == "restaurant" then
		for j, order in s.tables do
			if i ~= j and order.stage ~= "empty" then
				order.deadline += 3
			end
		end
		if verb == "stove" then
			s.tables[i].changeAt -= 0.75
		end
	elseif s.kind == "tycoon" then
		for j, status in s.racks do
			if i ~= j and status == "active" then
				s.heat[j] = math.max(0, s.heat[j] - 10)
			end
		end
		if s.upgrade then
			s.score += 2
		end
	else
		if s.progress >= 2 then
			s.strikeAt = math.max(s.strikeAt, now + 6)
		end
	end""",
    "d": """
	-- Tope de quince segundos por partida incluso si se repiten las reparaciones.
	s.endsAt += 5""",
    "e": """
	if s.kind == "restaurant" then
		-- El equipo puede coordinar el ritmo para adelantar varias comandas.
		for _, ticket in s.tables do
			if ticket.stage == "cooking" then
				ticket.changeAt = math.max(now, ticket.changeAt - 0.8)
			elseif ticket.stage == "seated" or ticket.stage == "ordered" then
				ticket.deadline += 2
			end
		end
	elseif s.kind == "tycoon" then
		if s.tech then
			s.score += if s.upgrade then 4 else 2
		else
			for j, status in s.racks do
				if status == "active" then
					s.heat[j] = math.max(0, s.heat[j] - 5)
				end
			end
		end
	else
		s.strikeAt = math.max(s.strikeAt, now + 7)
	end""",
    "f": """
	-- Una sola reserva compartida al llegar a la mitad de la meta.
	if s.kind == "restaurant" then
		s.missed = math.max(0, s.missed - 1)
		s.patience += 6
		for _, ticket in s.tables do
			if ticket.stage ~= "empty" then
				ticket.deadline += 6
			end
		end
	elseif s.kind == "tycoon" then
		s.capacity += 12
		for j, status in s.racks do
			if status == "hot" then
				s.racks[j] = "active"
			end
			s.heat[j] = 0
		end
	else
		s.score = math.min(s.startHealth, s.score + 1)
		s.strikeAt = math.max(s.strikeAt, now + 12)
	end""",
}
ASSIST = {
    "a": """
	local previous = human.WalkSpeed
	if previous <= 0 or previous > 18 or human:GetAttribute("VariantSprint") then
		return
	end
	local boosted = previous + 6
	human:SetAttribute("VariantSprint", true)
	human.WalkSpeed = boosted
	task.delay(3, function()
		human:SetAttribute("VariantSprint", nil)
		if human.Parent and human.WalkSpeed == boosted then
			human.WalkSpeed = previous
		end
	end)""",
    "b": """
	human.Health = math.min(human.MaxHealth, human.Health + 24)""",
    "c": """
	if character:FindFirstChildOfClass("ForceField") then
		return
	end
	local shield = Instance.new("ForceField")
	shield.Name = "RelayShield"
	shield.Parent = character
	game:GetService("Debris"):AddItem(shield, 4)""",
    "d": """
	if human:GetAttribute("VariantJump") then
		return
	end
	local power = human.UseJumpPower
	local previous = if power then human.JumpPower else human.JumpHeight
	if previous <= 0 or previous > (if power then 60 else 10) then
		return
	end
	local boosted = previous * (if power then 1.2 else 1.44)
	human:SetAttribute("VariantJump", true)
	if power then
		human.JumpPower = boosted
	else
		human.JumpHeight = boosted
	end
	task.delay(4, function()
		human:SetAttribute("VariantJump", nil)
		if human.Parent then
			if power and math.abs(human.JumpPower - boosted) < 0.001 then
				human.JumpPower = previous
			elseif not power and math.abs(human.JumpHeight - boosted) < 0.001 then
				human.JumpHeight = previous
			end
		end
	end)""",
    "e": """
	if human:GetAttribute("VariantRegen") then
		return
	end
	local round = s.round
	human:SetAttribute("VariantRegen", true)
	for step = 1, 3 do
		task.delay(step, function()
			if human.Parent and human.Health > 0 and s.round == round then
				human.Health = math.min(human.MaxHealth, human.Health + 6)
			end
			if step == 3 then
				human:SetAttribute("VariantRegen", nil)
			end
		end)
	end""",
    "f": """
	local previous = human.MaxHealth
	if human:GetAttribute("VariantArmor") or previous <= 0 or previous > 1000 then
		return
	end
	local armored = previous + 15
	human:SetAttribute("VariantArmor", true)
	human.MaxHealth = armored
	human.Health = math.min(armored, human.Health + 15)
	task.delay(5, function()
		human:SetAttribute("VariantArmor", nil)
		if human.Parent and human.MaxHealth == armored then
			human.MaxHealth = previous
			human.Health = math.min(previous, human.Health)
		end
	end)""",
}


def _template(name):
    src = gp.local(tc.ROOT, "tools/" + name).read_text(encoding="utf8")
    if tc.sha(src.encode("utf8")) != TEMPLATES[name]:
        raise ValueError("Cambiaron las reglas o el simulador local. Revisa su código antes del ensayo.")
    return src


def _once(text, anchor, value):
    if text.count(anchor) != 1:
        raise ValueError("La plantilla de reglas cambió. Revisa la integración de variantes.")
    return text.replace(anchor, value)


def _compile(family, slot, sources):
    if family not in ("venue", "campaign") or slot not in NAMES:
        raise ValueError("Familia o estilo de reglas desconocido.")
    folder = "venue" if family == "venue" else "worldkit"
    src = _template(f"{folder}/Rules.luau")
    if src != sources.get(RULES):
        raise ValueError("Solo se ensayan las reglas originales del generador local.")
    src = _once(src, "local Rules = {}", f'local Rules = {{ variantRule = "{slot}" }}')
    if slot == "f":
        predicate = ('s.boosts == 0 and (s.progress >= math.ceil(s.target / 2) or (s.target == 1 and verb == "stove"))'
                     if family == "venue" else "s.count + 1 == goal.count")
    else:
        predicate = TRIGGERS[slot]
    # Las tres primeras plantillas mantienen sus huellas para probar proyectos anteriores.
    pulse = slot == "d"
    fields = FIELDS + ("\tpulse: number,\n" if pulse else "")
    initial = INITIAL + ("\t\tpulse = 0,\n" if pulse else "")
    advance = "\ts.pulse += 1\n" if pulse else ""
    if family == "venue":
        if pulse:
            predicate += " and s.boosts < 3"
        src = _once(src, "\tkind: string,", fields + "\tstartHealth: number,\n\tkind: string,")
        src = _once(src, "\t\tkind = kind,", initial + """\t\tstartHealth = if hard then 3 elseif easy then 6 else 4,
\t\tkind = kind,""")
        # Una mesa y su cocina son estaciones diferentes. Cambiar de verbo para sentar
        # en la misma mesa no es un relevo. La primera acción inicia el contador.
        effect = f"""local function bonus(s: Session, verb: string, i: number, now: number)
	local station = i + (if verb == "stove" then 10 elseif verb == "tech" or verb == "panel" then 20
		elseif verb == "upgrade" or verb == "exit" then 30 else 0)
{advance}	local ready = {predicate}
	local first = s.previous == 0
	s.previous, s.actionAt = station, now
	if first or not ready then
		return
	end
	s.boosts += 1{VENUE[slot]}
end

"""
        src = _once(src, "function Rules.act(", effect + "function Rules.act(")
        return _once(src, "\tif s.progress >= s.target then", """\tbonus(s, verb, i, now)
\tif s.progress >= s.target then""")

    src = _once(src, "\tindex: number,", fields + "\tcharged: boolean,\n\tindex: number,")
    src = _once(src, "\t\tindex = 1,", initial + "\t\tcharged = false,\n\t\tindex = 1,")
    src = _once(src, "\ts.count += 1", f"""\tlocal station = index
{advance}\ts.charged = {predicate}
\ts.previous, s.actionAt = station, now
\tif s.charged then
\t\ts.boosts += 1
\tend
\ts.count += 1""")
    clear = "\ts.pulse = 0\n" if pulse else ""
    src = _once(src, "\ts.index, s.count, s.score, s.inventory =", clear + """\ts.previous, s.actionAt, s.boosts, s.charged = 0, 0, 0, false
\ts.index, s.count, s.score, s.inventory =""")
    return _once(src, "return Rules\n", f"""
-- El servidor consume la ayuda una sola vez, incluso al sustituir un personaje.
function Rules.assist(s: State, character: Model?)
	if not s.charged then
		return
	end
	s.charged = false
	if not character then
		return
	end
	local human = character:FindFirstChildOfClass("Humanoid")
	if not human or human.Health <= 0 then
		return
	end{ASSIST[slot]}
end

return Rules
""")


# Mismas ventanas, objetivos, costos, premios y tiempos para cada alternativa.
# Contamos oportunidades de ayuda, no efectos observados en personajes de Studio.
CAMPAIGN = """local serde = require("@lune/serde")
local config = serde.decode("json", require("@lune/fs").readFile(require("@lune/process").args[1]))
local rules = require("./Rules")
local summary = { sessions = 0, wins = 0, activations = 0, helped = 0, actions = 0, rejected = 0 }
for trial = 1, 32 do
	local s = rules.new(trial)
	local now, expected, stock = 0, 0, 0
	local rng = (config.seed + trial * 104729) % 2147483646 + 1
	for index, goal in config.goals do
		for _ = 1, goal.count do
			rng = (rng * 48271) % 2147483647
			now += ({ 0.5, 2, 5, 9 })[trial % 4 + 1] + rng % 6 * 0.2
			local accepted = false
			for _ = 1, 12 do
				if rules.act(s, config, index, now) then
					accepted = true
					break
				end
				summary.rejected += 1
				now += 0.5
			end
			assert(accepted, "No se pudo completar el objetivo")
			summary.actions += 1
			rules.assist(s, nil)
			assert(not s.charged and not rules.act(s, config, index, now), "Acción duplicada")
		end
		expected += goal.reward
		stock += goal.grant - goal.cost
		assert(s.score == expected and s.inventory == stock and stock >= 0, "Saldo incorrecto")
	end
	assert(s.won, "Partida incompleta")
	summary.sessions += 1
	summary.wins += 1
	summary.activations += s.boosts
	summary.helped += if s.boosts > 0 then 1 else 0
	assert(rules.reset(s, s.restart) and s.boosts == 0 and not s.charged and s.previous == 0)
end
print(serde.encode("json", summary))
"""


def _simulate(folder, script, *args):
    file = folder / "sample.luau"
    file.write_text(script, encoding="utf8")
    return json.loads(tc.run("lune", "run", str(file), *args, capture=True, capture_errors=True, timeout=35))


def _venue(folder, spec):
    kind, difficulty, target = spec["venue"], spec["difficulty"], spec["target"]
    goals = {"easy": 0.85, "normal": 0.70, "hard": 0.55}
    if kind not in ("restaurant", "horror", "tycoon") or difficulty not in goals:
        raise ValueError("Revisa modalidad y dificultad de la partida.")
    seed = worldkit.integer(spec["seed"], 0, 2**31-1)
    script = _template("venue/Balance.luau")
    script = _once(script, "repairs = 0,", "repairs = 0, activations = 0, helped = 0,")
    script = _once(script, "bucket.remaining += s.score", """bucket.remaining += s.score
	bucket.activations += s.boosts
	bucket.helped += if s.boosts > 0 then 1 else 0""")
    result = _simulate(folder, script, "256", str(seed), kind, str(worldkit.integer(target, 1, 30)), difficulty)
    row = result["results"][0]
    if (row["wins"] + row["losses"] != 256 or row["sessions"] != 256 or row["kind"] != kind
            or row["initial"] + row["earned"] - row["spent"] != row["remaining"] or not row["wins"]):
        raise ValueError("El ensayo de la variante no concilia las rondas y sus saldos.")
    metrics = {k: row[k] for k in ("sessions", "wins", "actions", "rejected", "activations", "helped",
                                    "median_seconds", "p90_seconds")}
    metrics.update(seed=seed, target_win_rate=goals[difficulty], difficulty=difficulty)
    challenge = 1 - abs(row["wins"] / row["sessions"] - goals[difficulty])
    return metrics, challenge


def render(family, slot, sources, spec):
    code = _compile(family, slot, sources)
    with tempfile.TemporaryDirectory(prefix="rules17-") as tmp:
        folder = Path(tmp).resolve()
        (folder / "Rules.luau").write_text(code, encoding="utf8")
        if family == "venue":
            metrics, challenge = _venue(folder, spec)
        else:
            config = worldkit.normalize(spec)
            path = folder / "config.json"
            path.write_text(json.dumps(config), encoding="utf8")
            metrics = _simulate(folder, CAMPAIGN, str(path))
            metrics.update(seed=config["seed"], goals=len(config["goals"]))
            challenge = metrics["wins"] / metrics["sessions"]
    metrics["simulated"] = True
    coverage = metrics["helped"] / metrics["sessions"]
    rate = metrics["activations"] / metrics["actions"]
    # Equilibrio 60%, alcance 25%, ritmo 15%. Preferir una ayuda cada tres acciones
    # para que la regla se perciba sin convertirse en un beneficio permanente.
    score = 60 * challenge + 25 * coverage + 15 * (1 - abs(rate - 1/3))
    reasons = [f"{metrics['wins']} victorias en {metrics['sessions']} recorridos de reglas en Lune.",
               f"{metrics['helped']} rondas con ayudas disponibles y {metrics['activations']} activaciones.",
               "Los tiempos son sintéticos. El efecto físico y los recorridos quedan pendientes de Studio."]
    return {RULES: code}, dict(name=NAMES[slot], score=round(score, 2), metrics=metrics, reasons=reasons)
