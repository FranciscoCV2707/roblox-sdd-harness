# Partidas del laboratorio

Abre la copia generada en Roblox Studio, inicia **Play** y camina sobre una placa. Cada número identifica un objetivo. La marca ✓ señala que ya cuenta. Basta con los controles habituales del avatar, incluido el joystick táctil.

| Modo | Objetivo | Prueba con dos jugadores |
| --- | --- | --- |
| `route` | Pisa las placas en orden. El indicador › señala la siguiente. | Empieza por 02. El marcador sigue a cero. Pisa 01 y deja que otra persona active su propia 01. |
| `collect` | Pisa todas las placas en cualquier orden. | Si empiezas por la última placa, solo tu marcador sube. Repetirla no suma. |
| `team` | Completen entre todos las placas en cualquier orden. | Activen la misma placa. Ambos ven un único punto. Divídanse las demás y comprueben la victoria compartida. |

La última placa activa la cuenta regresiva de ocho segundos. Al terminar vuelves a la salida con el marcador en cero y una ronda más. En equipo vuelve todo el grupo. Si tu avatar reaparece durante la partida, conserva su progreso. Si sales del servidor pierdes el progreso individual. El equipo conserva el suyo mientras quede alguien conectado.

## Prueba local

Desde la raíz del harness con Lune disponible ejecuta, por ejemplo,

```sh
lune run tools/lab/game/check.luau route 6 2 42
lune run tools/lab/game/check.luau collect 6 2 42
lune run tools/lab/game/check.luau team 6 2 42
```

Los argumentos son el modo, las placas (3 a 16), los participantes simulados (1 a 128) y la semilla (0 a 4294967295). El JSON incluye el recorrido, las activaciones aceptadas y rechazadas y el resultado del reinicio. La semilla permite repetir el orden de las visitas libres. En `route` el recorrido siempre es ascendente.

El simulador ejecuta las mismas reglas del servidor. Deja `studio` en `pending` porque la física, la sincronización entre clientes y la legibilidad del panel se comprueban en Studio. Prueba también con el emulador móvil, con dos clientes y después de reaparecer. Verifica que los números se mantengan visibles y el panel deje libres los controles.

## Cómo personalizar la partida

- `ReplicatedStorage.LabConfig` define modo, cantidad, título, objetivo, tema y duración del reinicio. Usa frases breves para la pantalla móvil.
- `Workspace.LabWorld.Start` es la salida. Las placas en `Workspace.LabWorld.Targets` se llaman `N01`, `N02` y así sucesivamente. Cada una debe estar anclada, tener `CanTouch` activo y un atributo numérico `Index` igual a su número.
- `Game.server.luau` comprueba el contacto de un avatar vivo y mide desde su `HumanoidRootPart` hasta el centro de la placa. `Rules.luau` rechaza distancias mayores de ocho studs, puntos repetidos, visitas fuera de orden y acciones después de la victoria. Esta validación por sí sola no detecta teletransportes indebidos.
- `HUD.client.luau` muestra el progreso con los atributos del jugador. `LabProgress` cuenta placas, `LabMask` marca cada visita desde el bit cero, `LabRound` empieza en 1, `LabWon` indica victoria y `LabRestartAt` usa el reloj del servidor o cero durante la partida. En el cliente, `PlayerGui.LabHUD` refleja progreso, ronda y victoria.

Estas partidas funcionan en memoria, sin compras, guardado permanente ni servicios externos. El archivo `check.luau` solo se ejecuta con Lune y queda fuera del lugar jugable.
