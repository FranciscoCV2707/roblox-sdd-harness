# Estados de interfaz y confirmación de acciones

Los diseños de formato 2 producen dos ModuleScripts junto al cliente cuando ejecutas `ui build`. Las rutas `states` y `requests` aparecen en el informe. Los módulos quedan fuera del lugar de prueba aislado, que conserva un solo LocalScript. Integrarlos en el juego es una decisión explícita.

## Simular sin gastar Robux

Desde la raíz de un proyecto con Lune instalado, prueba un diseño nuevo o sustituye `ruta` por un identificador que ya exista.

```powershell
.\Roblox.cmd ui compose ruta --prompt "Aventura con inventario, ajustes y tienda"
.\Roblox.cmd ui build ruta
.\Roblox.cmd ui simulate ruta
```

En Linux y macOS usa `python3 harness.py` en lugar de `.\Roblox.cmd`. La simulación recorre los controles declarados y prueba cada acción contra un servicio en memoria. Verifica los toques duplicados, una confirmación perdida, un rechazo, la desconexión, las respuestas tardías y los reintentos. En una interfaz que solo contiene indicadores y enlaces puede haber cero acciones. La salida distingue los intentos de envío (`attempts`), las operaciones nuevas (`unique`) y los reintentos (`retries`). La prueba carece de acceso a datos de jugadores y no valida la partida en Studio.

## Conectar el cliente

Añade `UIStates.luau` como ModuleScript en una carpeta del cliente. Recompílalo junto al diseño cuando cambies los controles. El módulo escucha `Action`, valida la pantalla, el identificador, la operación y el tipo de dato y comunica cambios mediante `Update`. Añade una fila de tipo `label` con identificador `status` en las pantallas que necesiten mensajes visibles. El adaptador mantiene actualizadas esas filas y los atributos `UIState` y `UIMessage`. Otra opción es proporcionar una función `notify(estado, mensaje)` para usar los avisos propios del juego.

Ejemplo para un LocalScript hermano de UIStates, en una copia de prueba con el cliente de `ruta`. El transporte simulado rechaza cualquier acción de juego después de medio segundo.

```luau
local states = require(script.Parent.UIStates)
local player = game:GetService("Players").LocalPlayer
local layer = player:WaitForChild("PlayerGui"):WaitForChild("HarnessUI_ruta")
local view = states.bind(layer, {
    session = "simulacion",
    send = function(request, finish)
        print(request.key, request.action)
        task.delay(0.5, finish, "denied")
    end,
    notify = function(state, message)
        print(state, message)
    end,
})
view.loaded(2, 8)
view.set("inventory", "capacity", "Espacios · 2 / 8", 0.25)
```

- `loaded()` termina la carga. Con dos números, `loaded(0, 8)` indica vacío y `loaded(8, 8)` indica lleno. Estos estados describen contenido. El servidor decide si una acción es válida.
- `set(pantalla, id, texto, valor)` admite texto de etiqueta, indicador entre 0 y 1 o interruptor booleano. Para interruptores usa texto `nil`. Mantén las etiquetas de acción sin cambios y filtra los datos de jugadores en el servidor.
- Conecta `send` al adaptador de tu juego. La solicitud contiene únicamente `key`, `page`, `item`, `action` y, para un interruptor, `value`. Para la integración real usa un prefijo de sesión nuevo por conexión del adaptador, asignado por el servidor, de 1 a 60 letras ASCII, dígitos, guiones o guiones bajos. El prefijo identifica solicitudes, nunca concede permisos.
- Confirma con `finish("success")` o `finish("denied")` según la respuesta del servidor. Ante error usa `finish("error")`. Tras 12 segundos sin confirmación, o si el transporte falla, el estado pasa a `failed`. Desde un control de recuperación independiente llama a `view.retry()` para reutilizar la misma intención y clave. No se reenvía nada automáticamente.
- Usa `view.connection(false)` al perder el transporte y `view.connection(true)` al recuperarlo. El adaptador conserva la operación incierta y descarta las respuestas de intentos anteriores. Si el servidor perdió el historial, concilia primero su estado. Ante un reingreso real recupera los datos desde el servidor.
- Mientras espera, el adaptador admite una operación por interfaz. También descarta el segundo toque del mismo control durante 350 ms. El estado visual de los interruptores refleja el último dato confirmado. `view.close()` libera los eventos al cambiar de adaptador. La destrucción de la interfaz también los libera.

## Evitar procesar dos veces una solicitud

Instala `UIRequests.luau` exclusivamente en el servidor. Crea una instancia de `Requests.new(512)` por jugador autenticado y sesión. Comprueba el remitente, la sesión esperada, las acciones permitidas, los tipos y los límites de frecuencia antes de reservar. Aplica las reglas del juego en el servidor.

- `registro.reserve(request)` devuelve `new` una sola vez para una clave nueva. Reserva antes de iniciar trabajo que pueda suspenderse.
- `pending` indica que el primer intento sigue en curso. Si ya hay un resultado, devuelve directamente `success` o `denied`. En ambos casos evita repetir la operación.
- `invalid`, `conflict` y `exhausted` bloquean datos mal formados, cambios de intención o falta de capacidad. El registro conserva las claves anteriores. Reconcilia las operaciones antes de renovar una sesión llena.
- Tras confirmar el resultado autoritativo, llama a `registro.complete(request, resultado)` una vez. Los únicos resultados finales son `success` y `denied`.

La deduplicación dura lo que dura esta instancia en memoria. Las operaciones persistentes requieren un registro duradero y atómico en el servidor. Para compras reales sigue el flujo de recibos de Roblox y la guía comercial del proyecto. Estos módulos no procesan pagos ni entregan productos ni sustituyen el control de recibos.
