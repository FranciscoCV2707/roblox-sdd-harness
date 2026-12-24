"""Adaptador de estados de UI y prueba local de reintentos con el mismo identificador."""
import json
from pathlib import Path
import tempfile

from . import gameplan as gp, toolchain as tc, uispec


def controls(spec):
    # El módulo solo recibe los identificadores y tipos ya acotados por uispec.
    # No se interpolan las etiquetas, el texto del jugador ni el código de un proyecto.
    uispec.validate(spec)
    return [dict(page=page["id"], item=item["id"], kind=item["kind"], action=item.get("action"),
                 value=item["value"] if item["kind"] == "toggle" else None)
            for page in spec["screens"] for item in page["items"]]


def render(spec):
    rows = []
    for row in controls(spec):
        path = row["page"] + "/" + row["item"]
        action = '"' + row["action"] + '"' if row["action"] else "nil"
        value = "nil" if row["value"] is None else str(row["value"]).lower()
        rows.append(f'\t["{path}"] = {{ kind = "{row["kind"]}", action = {action}, value = {value} }},')
    return CLIENT.replace("@ID@", spec["id"]).replace("@CONTROLS@", "\n".join(rows))


def export(spec, folder):
    relative = folder.relative_to(tc.ROOT)
    paths = {}
    for key, file, body in (("states", "UIStates.luau", render(spec)), ("requests", "UIRequests.luau", LEDGER)):
        path = gp.local(tc.ROOT, relative / file)
        with path.open("xb") as fp:
            fp.write(body.encode("utf-8"))
        paths[key] = path.relative_to(tc.ROOT).as_posix()
    return paths


def simulate(spec):
    rows = controls(spec)
    with tempfile.TemporaryDirectory(prefix="ui-states-") as temp:
        base = Path(temp)
        for name, code in (("UIStates", render(spec)), ("UIRequests", LEDGER), ("check", DEMO.replace(
                "@CONTROLS@", json.dumps(dict(id=spec["id"], rows=rows))))):
            tc.write(base / (name + ".luau"), code.encode("utf8"))
        result = tc.run("lune", "run", str(base / "check.luau"), capture=True, timeout=30)
    report = json.loads(result)
    if report.get("controls") != len(rows) or report.get("actions") != sum(bool(r["action"]) for r in rows):
        raise ValueError("La simulación no recorrió el contrato completo.")
    return dict(**report, id=spec["id"], digest=gp.digest(spec), mode="lune", passed=True,
                studio="pending", approved=False, purchases=0, published=False)


def options(cmds):
    from . import ui
    p = cmds.add_parser("simulate", help="Probar la carga de datos y los reintentos con Lune local")
    p.add_argument("id")
    p.set_defaults(handler=ui.run, action=lambda args: simulate(ui.read(args.id)))


CLIENT = r"""--!strict
-- Adaptador de presentación. El servidor decide los resultados y los datos de la partida.
export type Request = {
	read key: string,
	read page: string,
	read item: string,
	read action: string,
	read value: boolean?,
}
export type Options = {
	session: string,
	send: (Request, (string) -> ()) -> (),
	notify: ((string, string) -> ())?,
	delay: ((number, () -> ()) -> ())?,
	clock: (() -> number)?,
}
type Control = { kind: string, action: string?, value: boolean? }
-- stylua: ignore
local controls: { [string]: Control } = {
@CONTROLS@
}
local captions: { [string]: string } = {
	loading = "Cargando…",
	ready = "Listo",
	empty = "Sin contenido",
	full = "Sin espacio disponible",
	waiting = "Esperando respuesta…",
	failed = "Sin confirmación. Reintenta la solicitud.",
	retrying = "Reintentando…",
	denied = "Solicitud rechazada",
	success = "Cambio confirmado",
	offline = "Sin conexión",
}

local active: { [Instance]: boolean } = {}
local UIStates = {}
function UIStates.bind(layer: Instance, options: Options)
	local expected = "HarnessUI_@ID@"
	assert(layer.Name == expected, "El cliente no corresponde al diseño.")
	assert(not active[layer], "El adaptador ya está conectado.")
	assert(type(options.send) == "function", "Falta el adaptador del juego.")
	assert(
		#options.session >= 1 and #options.session <= 60 and options.session:match("^[%w_%-]+$"),
		"Sesión inválida."
	)
	local action = layer:WaitForChild("Action") :: BindableEvent
	local update = layer:WaitForChild("Update") :: BindableEvent
	local clock = options.clock or os.clock
	local confirmed: { [string]: boolean } = {}
	for path, item in controls do
		if item.value ~= nil then
			confirmed[path] = item.value
		end
	end
	local function toggle(page: string, item: string, value: boolean)
		confirmed[page .. "/" .. item] = value
		if controls[page .. "/" .. item].action == "motion" then
			layer:SetAttribute("ReduceMotion", value)
		end
		update:Fire(page, item, nil, value)
	end
	local state = "loading"
	local idle = "loading"
	local previous = ""
	local lastTime = -math.huge
	local sequence, attempt = 0, 0
	local pending: Request? = nil
	local online, closed = true, false
	local controller = {}
	local function publish(status: string)
		state = status
		local message = captions[status]
		layer:SetAttribute("UIState", status)
		layer:SetAttribute("UIMessage", message)
		for path, row in controls do
			if row.kind == "label" and path:sub(-7) == "/status" then
				update:Fire(path:sub(1, -8), "status", message)
			end
		end
		local notify = options.notify
		if notify then
			pcall(notify, status, message)
		end
	end
	local function dispatch(request: Request, retry: boolean)
		attempt += 1
		local current = attempt
		pending = request
		publish(if retry then "retrying" else "waiting")
		local function finish(result: string)
			if closed or attempt ~= current or pending ~= request then
				return
			end
			attempt += 1
			if result ~= "success" and result ~= "denied" then
				publish("failed")
				return
			end
			pending = nil
			if result == "success" and request.value ~= nil then
				toggle(request.page, request.item, request.value)
			end
			publish(result)
		end
		local function timeout()
			finish("timeout")
		end
		local delayFn = options.delay
		if delayFn then
			delayFn(12, timeout)
		else
			task.delay(12, timeout)
		end
		if current == attempt and not closed and not pcall(options.send, request, finish) then
			finish("error")
		end
	end

	function controller.state(): string
		return state
	end

	-- Se admite una intención a la vez. El reintento conserva clave y contenido.
	function controller.retry(): boolean
		local request = pending
		if closed or not online or state ~= "failed" or not request then
			return false
		end
		dispatch(request, true)
		return true
	end

	function controller.connection(connected: boolean)
		if closed or online == connected then
			return
		end
		online = connected
		attempt += 1
		publish(if not online then "offline" elseif pending then "failed" else idle)
	end

	function controller.loaded(count: number?, capacity: number?)
		if closed or pending then
			return false
		end
		if count ~= nil and not (count >= 0 and count % 1 == 0) then
			return false
		end
		if capacity ~= nil and not (count and capacity >= count and capacity > 0 and capacity % 1 == 0) then
			return false
		end
		idle = if count == 0 then "empty" elseif capacity and capacity == count then "full" else "ready"
		if online then
			publish(idle)
		end
		return true
	end

	-- Datos de una fuente del juego. Los textos de acciones no se reescriben.
	function controller.set(page: string, item: string, text: string?, value: any): boolean
		local path = page .. "/" .. item
		local rule = controls[path]
		if closed or not rule or rule.kind == "button" then
			return false
		end
		if text ~= nil and (type(text) ~= "string" or #text > 512 or not utf8.len(text)) then
			return false
		end
		if rule.kind == "toggle" then
			if text ~= nil or type(value) ~= "boolean" then
				return false
			end
			toggle(page, item, value)
			return true
		elseif rule.kind == "meter" then
			if type(value) ~= "number" or not (value >= 0 and value <= 1) then
				return false
			end
		elseif value ~= nil or text == nil then
			return false
		end
		update:Fire(page, item, text, value)
		return true
	end

	active[layer] = true
	local handle = action.Event:Connect(function(page: string, item: string, key: string, value: any)
		if closed or type(page) ~= "string" or type(item) ~= "string" then
			return
		end
		local path = page .. "/" .. item
		local rule = controls[path]
		if not rule or not rule.action or rule.action ~= key or page ~= layer:GetAttribute("Screen") then
			return
		end
		if rule.kind == "toggle" then
			toggle(page, item, confirmed[path])
			if type(value) ~= "boolean" or value == confirmed[path] then
				return
			end
		elseif value ~= nil then
			return
		end
		local now = clock()
		if pending or not online or idle == "loading" or (previous == path and now - lastTime < 0.35) then
			return
		end
		previous, lastTime = path, now
		sequence += 1
		dispatch(
			table.freeze({
				key = options.session .. ":" .. tostring(sequence),
				page = page,
				item = item,
				action = key,
				value = value,
			}),
			false
		)
	end)
	local destroy: RBXScriptConnection? = nil
	function controller.close()
		if closed then
			return
		end
		closed = true
		active[layer] = nil
		pending = nil
		handle:Disconnect()
		if destroy then
			destroy:Disconnect()
		end
	end
	destroy = layer.Destroying:Connect(controller.close)
	publish(state)
	return controller
end
return UIStates
"""


LEDGER = r"""--!strict
-- Una instancia por jugador autenticado y sesión. No persiste ni resuelve recibos.
type Request = {
	read key: string,
	read page: string,
	read item: string,
	read action: string,
	read value: boolean?,
}
type Entry = { request: Request, result: string }
local Requests = {}
local function valid(value: any): boolean
	return type(value) == "string" and #value <= 40 and string.match(value, "^[a-z][a-z0-9%-]*$") ~= nil
end
local function same(a: Request, b: Request): boolean
	return a.page == b.page and a.item == b.item and a.action == b.action and a.value == b.value
end
function Requests.new(limit: number)
	assert(limit >= 1 and limit <= 10000 and limit % 1 == 0, "Capacidad fuera de rango.")
	local entries: { [string]: Entry } = {}
	local count = 0
	local ledger = {}
	function ledger.reserve(r: Request): string
		if
			type(r) ~= "table"
			or type(r.key) ~= "string"
			or #r.key > 80
			or not r.key:match("^[%w_%-]+:%d+$")
			or not valid(r.page)
			or not valid(r.item)
			or not valid(r.action)
			or (r.value ~= nil and type(r.value) ~= "boolean")
		then
			return "invalid"
		end
		for field in r do
			if
				field ~= "key"
				and field ~= "page"
				and field ~= "item"
				and field ~= "action"
				and field ~= "value"
			then
				return "invalid"
			end
		end
		local known = entries[r.key]
		if known then
			return if same(known.request, r) then known.result else "conflict"
		end
		if count >= limit then
			return "exhausted"
		end
		count += 1
		local copy = { key = r.key, page = r.page, item = r.item, action = r.action, value = r.value }
		entries[r.key] = { request = copy, result = "pending" }
		return "new"
	end
	function ledger.complete(r: Request, result: string): boolean
		local entry = entries[r.key]
		if
			not entry
			or entry.result ~= "pending"
			or not same(entry.request, r)
			or (result ~= "success" and result ~= "denied")
		then
			return false
		end
		entry.result = result
		return true
	end
	return ledger
end
return Requests
"""

DEMO = r"""local serde = require("@lune/serde")
local states = require("./UIStates")
local requests = require("./UIRequests")
local data = serde.decode("json", [=[@CONTROLS@]=])
local function signal()
	local s = {}
	function s:Connect(cb)
		self.call = cb
		return {
			Disconnect = function()
				self.call = nil
			end,
		}
	end
	return s
end
local observed = {}
local action = signal()
local ui = { Name = "HarnessUI_" .. data.id, Destroying = signal(), Action = { Event = action } }
function ui:WaitForChild(key)
	return self[key]
end
function ui:SetAttribute(key, value)
	self[key] = value
end
function ui:GetAttribute(key)
	return self[key]
end
local values = {}
ui.Update = {
	Fire = function(_, page, item, text, value)
		values[page .. "/" .. item] = { text = text, value = value }
	end,
}
local now, sent, accepted, actions = 0, 0, 0, 0
local request, complete, timeout
local ledger = requests.new(2048)
local transport = {
	session = "test",
	send = function(r, finish)
		sent += 1
		request, complete = r, finish
		local status = ledger.reserve(r)
		if status == "new" then
			accepted += 1
		else
			assert(status == "success")
			finish(status)
		end
	end,
	clock = function()
		return now
	end,
	notify = function(name)
		observed[name] = true
	end,
	delay = function(seconds, expire)
		assert(seconds == 12)
		timeout = expire
	end,
}
local c = states.bind(ui, transport)
assert(c.state() == "loading")
assert(not pcall(states.bind, ui, transport))
assert(c.loaded(0, 3) and c.state() == "empty")
assert(c.loaded(3, 3) and c.state() == "full")
assert(not c.loaded(9, 3) and not c.loaded(-1))
assert(c.loaded() and c.state() == "ready")
c.connection(false)
assert(c.state() == "offline")
c.connection(true)
assert(c.state() == "ready")
for _, row in data.rows do
	local page, item = row.page, row.item
	local path = page .. "/" .. item
	ui.Screen = page
	if row.kind == "meter" then
		assert(c.set(page, item, "Prueba", 0.25) and values[path].value == 0.25)
		assert(not c.set(page, item, "Prueba", 1.5))
	elseif row.kind == "label" then
		assert(c.set(page, item, "Ejemplo", nil))
	else
		assert(not c.set(page, item, "Otro destino", nil))
	end
	if row.action then
		actions += 1
		local nextValue
		if row.kind == "toggle" then
			assert(c.set(page, item, nil, row.value))
			nextValue = not row.value
		end
		local function press()
			action.call(page, item, row.action, nextValue)
		end
		local before = sent
		now += 1
		action.call(page, item, "#invalid", nextValue)
		assert(sent == before)
		press()
		press()
		assert(sent == before + 1 and c.state() == "waiting")
		assert(not c.retry() and not c.loaded())
		if row.kind == "toggle" then
			assert(values[path].value == row.value)
		end
		assert(ledger.reserve(request) == "pending")
		local key = request.key
		assert(ledger.complete(request, "success"))
		local late = complete
		timeout()
		assert(c.state() == "failed" and c.retry())
		assert(sent == before + 2 and c.state() == "success" and request.key == key)
		if row.kind == "toggle" then
			assert(values[path].value == nextValue)
		end
		late("denied")
		complete("error")
		press()
		assert(sent == before + 2 and c.state() == "success")
		now += 2
		if row.kind == "toggle" then
			nextValue = row.value
		end
		press()
		assert(request.key ~= key and ledger.complete(request, "denied"))
		complete("denied")
		assert(c.state() == "denied" and not c.retry())
		now += 1
		press()
		local pending = request
		local stale = complete
		c.connection(false)
		stale("success")
		press()
		assert(c.state() == "offline" and not c.retry())
		c.connection(true)
		assert(ledger.complete(pending, "success"))
		assert(c.retry() and request.key == pending.key and c.state() == "success")
	end
end
assert(accepted == actions * 3 and sent == actions * 5)
ui.Destroying.call()
assert(not action.call and not c.retry())
local cache = requests.new(1)
local r = { key = "q:1", page = "game", item = "slot", action = "inspect" }
assert(cache.reserve(r) == "new")
r.item = "other"
assert(cache.reserve(r) == "conflict" and not cache.complete(r, "denied"))
r.item = "slot"
assert(cache.complete(r, "success") and cache.reserve(r) == "success")
assert(not cache.complete(r, "denied"))
r.key = "q:2"
assert(cache.reserve(r) == "exhausted")
r.price = 5
assert(cache.reserve(r) == "invalid")
print(
	serde.encode(
		"json",
		{
			controls = #data.rows,
			actions = actions,
			attempts = sent,
			unique = accepted,
			states = observed,
			replay = true,
			duplicate_taps = actions,
			retries = actions * 2,
		}
	)
)
"""
