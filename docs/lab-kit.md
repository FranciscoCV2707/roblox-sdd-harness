# Objetivos y escenarios reutilizables en Roblox

Utiliza una ronda del laboratorio para montar objetivos en otro juego. Puedes llevarte las reglas, el escenario o ambas piezas de forma independiente. Los modelos se importan manualmente en una copia de desarrollo de Studio.

## Generar desde el harness

Si ya tienes el ZIP extraído, puedes pasar directamente al siguiente apartado. Desde la raíz del harness genera una ronda y sustituye `run-XXXX` por la carpeta que indica el campo `report`.

```sh
python harness.py lab build carrera --mode route --count 5
python harness.py lab kit build/lab/carrera/run-XXXX/report.json
```

También puedes usar informes de recolección, equipo o mecánicas personalizadas. Si actualizaste el harness, regenera primero la ronda con la receta de la versión anterior. Cada exportación crea un directorio `kit-…` con los dos modelos y un `kit.zip` reproducible. No instala módulos, no abre Studio ni publica nada.

## Usar los objetivos en el servidor

Inserta `Objectives.rbxmx` en `ServerScriptService` con el explorador de Studio. Verifica que la carpeta `Objectives` tenga los ModuleScripts `Rules` y `Mechanics`. Ambos permanecen inactivos hasta que tu servidor los carga. Si ya tienes una carpeta con ese nombre, usa un nombre distinto y adapta la ruta.

El ejemplo siguiente pertenece a un Script del servidor. Integra los registros de entrada y salida en tu gestor de jugadores si ya tienes uno. Llama a `onVerifiedObjective` desde la lógica que acredita cada evento.

```luau
local Players = game:GetService("Players")
local kit = game:GetService("ServerScriptService"):WaitForChild("Objectives")
local Rules = require(kit.Rules)
local mechanics = require(kit.Mechanics)
local room = Rules.new(mechanics)

local function join(player)
    Rules.join(room, player.UserId)
end
Players.PlayerAdded:Connect(join)
Players.PlayerRemoving:Connect(function(player)
    Rules.leave(room, player.UserId)
end)
for _, player in Players:GetPlayers() do
    join(player)
end

local function onVerifiedObjective(player, index)
    local ok, reason = Rules.complete(room, player.UserId, index, workspace:GetServerTimeNow())
    if not ok then
        return false, reason
    end
    local state = Rules.read(room, player.UserId)
    print(mechanics.steps[index].label, state.progress, state.score, state.balance)
    return true, reason
end

-- En tu gestor de rondas, o mediante esta tarea si aún no tienes uno.
task.spawn(function()
    while true do
        local now = workspace:GetServerTimeNow()
        for _, player in Players:GetPlayers() do
            Rules.reset(room, player.UserId, now)
        end
        task.wait(0.25)
    end
end)
```

- En una carrera llama a `onVerifiedObjective(player, 1)` cuando el servidor valide el primer control. En una entrega, comprueba antes el pedido y su destino. En un rompecabezas, comprueba la solución en el servidor.
- El servidor determina el índice, la identidad, el tiempo y la validez del evento. Nunca conectes esta función directamente a un RemoteEvent. `Rules.complete` valida las reglas de la ronda y desconoce las condiciones específicas de tu juego. Para activaciones físicas puedes usar `Rules.touch(room, userId, index, distance, now)` con distancia obtenida por el servidor.
- Una ronda de ruta pide el objetivo anterior. La recolección admite cualquier orden y el equipo comparte el progreso de toda la sala. Los tres modos básicos tienen coste, ganancia y puntos en cero. Las mecánicas personalizadas conservan sus requisitos y cantidades.
- La victoria devuelve `true, "won"`. El reinicio se habilita ocho segundos después. Trata el estado de `Rules.read` como solo lectura. Se mantiene en memoria y desaparece al salir o al cerrar la partida. Los puntos y el saldo de la ronda no son Robux.
- Para grupos independientes crea una sala por grupo. La interfaz, la persistencia y los controles de cada evento se integran en tu proyecto.

## Usar la geometría

Inserta `Scene.rbxmx` en un espacio vacío de una copia de desarrollo. El modelo `LabWorld` agrupa las piezas y conserva el diseño. Mueve el conjunto antes de comprobar recorridos y colisiones. `Start` es una pieza ordinaria. Conserva el punto de aparición de tu juego. El escenario no contiene scripts ni cambia la iluminación. Las placas mantienen su atributo `Index` como referencia.

## Volver a probar

En la carpeta extraída, con Lune y Rojo instalados, ejecuta

```sh
lune run check.luau
rojo build Objectives.project.json -o PruebaObjetivos.rbxmx
rojo build Scene.project.json -o PruebaEscena.rbxmx
```

El ensayo usa la secuencia válida de la ronda exportada. Revisa `mechanics.json` para consultar los requisitos. Para cambiar el diseño genera otra ronda desde el harness y vuelve a exportar. Comprueba en Studio que un evento repetido no suma, que los requisitos se cumplen, que el reinicio funciona y que el estado se comparte solo cuando corresponda.
