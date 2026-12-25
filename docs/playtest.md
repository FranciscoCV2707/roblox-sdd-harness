# Prueba de la partida con controles de Studio

`playtest` recorre la campaña en una copia de un jugador. La navegación usa el buscador de caminos y el movimiento del avatar. [VirtualInput](https://create.roblox.com/docs/reference/engine/classes/VirtualInput) pulsa teclas, toca los avisos de interacción y permite probar botones del HUD. El servidor debe confirmar la entrada, el hito, el regreso, los materiales, los puntos y la victoria. El controlador no invoca eventos de finalización ni coloca al personaje en una estación.

La [prueba rápida](worldqa.md) sigue disponible para comprobar la ronda y el aislamiento multijugador. Esa prueba usa otra copia y simula algunos hitos. Conservar ambas permite distinguir un fallo en una regla de un control que el jugador no alcanza.

## En Windows

Usa una compilación local revisada. [Activa Studio MCP](studio-mcp.md) en el mismo equipo y trabaja con una sola ventana de prueba por recorrido. En macOS sustituye el lanzador por `python3 harness.py`.

```powershell
$juego = .\Roblox.cmd production build --design examples/production/taller.json | ConvertFrom-Json
$plan = .\Roblox.cmd playtest $juego.qa_dir --profile explorer | ConvertFrom-Json
$plan.steps
Invoke-Item $plan.copy
.\Roblox.cmd studio-mcp list
```

Espera a que abra `pilot/controls.rbxlx` en modo Edición. Sustituye ID por la ventana de esa copia.

```powershell
.\Roblox.cmd playtest $juego.qa_dir --profile explorer --execute --studio-id ID --capture
```

La preparación normal no abre Studio. El archivo de controles añade una carpeta identificadora a la partida y conserva los scripts. Mantén intactos el diseño, la carpeta `qa`, la compilación y esta copia durante la prueba. No sincronices con Rojo, publiques ni cargues recursos durante el recorrido. El comando comprueba el identificador y los IDs de lugar y universo antes de iniciar la simulación. Un servidor que no permita elegir los modelos Edit, Client y Server detiene el recorrido.

El informe de cada perfil se guarda en `pilot/PERFIL.json` fuera del ZIP. El estado `pending` indica que no hay resultado. `observed` exige la confirmación de los pasos por el servidor. En `failed` revisa la última acción, los errores y la consola. Los archivos locales son editables. La prueba no concede permisos de venta ni sustituye revisiones humanas.

`--capture` guarda imágenes locales al resolver cada actividad y al ganar. `--video` solicita un MP4 si la versión de Studio anuncia `video_capture` con `is_start`. La respuesta de Studio indica la ubicación del vídeo. Si esa firma no está disponible, repite sin `--video`. El comando no comparte imágenes, vídeos ni credenciales. Revisa cualquier información personal visible antes de compartir material.

## Perfiles

| Perfil | Comportamiento |
| --- | --- |
| `beginner` | Comprueba el HUD y hace pausas de lectura. Es el predeterminado. |
| `experienced` | Toma un camino corto por el diálogo y realiza los objetivos sin pausas extra. |
| `explorer` | Incluye todas las salas y cambia la preferencia entre ramas de igual longitud. |
| `competitive` | Falla si una etapa tarda más de `--max-seconds` incluyendo la comunicación con Studio. El valor inicial es 90. |
| `mobile` | Usa un teléfono del [simulador de dispositivos](https://create.roblox.com/docs/reference/engine/classes/StudioDeviceSimulatorService) en escritorio y entradas táctiles en avisos. Conserva un teléfono ya activo y detiene el emulador si lo inició. Para conducción sigue necesitando teclado. |
| `collector` | Exige una sala de inventario y verifica que el personaje lleve el pico equipado. |
| `free` | Recorre exclusivamente la ruta obligatoria y sus dependencias sin comprar. |
| `persistent` | Espera la segunda ronda y contrasta el reinicio. El guardado entre servidores requiere un ensayo aparte. |

El recorrido sigue los requisitos de `links`. Puede manejar conversaciones ramificadas, laberintos, parcelas, fabricación, combate, técnicos, conducción y circuitos con oleadas o tiempos de espera. Solo cuenta una sala en `coverage` tras confirmar su regreso. Un perfil aprobado puede dejar actividades opcionales sin revisar. El tiempo de etapa no mide FPS, dificultad ni diversión. Confirma cámaras, legibilidad, rendimiento y accesibilidad en equipos reales.

## Recorridos personalizados

Pasa `--script pruebas/recorrido.json` al preparar y al ejecutar para sustituir las acciones de una sala. Este ejemplo fabrica un pico. La llegada y el regreso se generan automáticamente.

```json
{
  "inventory": [
    {"prompt": "mine"}, {"prompt": "mine"}, {"prompt": "mine"},
    {"prompt": "trade"}, {"prompt": "craft"}, {"prompt": "equip"}
  ]
}
```

Cada sala acepta de 1 a 64 acciones. `prompt` identifica la pieza que contiene el ProximityPrompt y `action` busca el texto exacto de la acción. `button` identifica un botón dentro de CourseHUD. `wait` admite de 1 a 5000 milisegundos. Una pulsación como `{"key":"W","ms":180}` admite W, A, S, D, Space o E hasta 3000 ms. El archivo no acepta código ni permisos. El servidor sigue exigiendo el hito aunque el recorrido se personalice.

## Studio en segundo plano

La [vista previa oficial](https://devforum.roblox.com/t/early-access-program-headless-roblox-studio-mcp/5038555) requiere acceso anticipado, Studio actualizado y sesión iniciada en Windows o macOS. La presencia de los binarios no confirma acceso. En esta modalidad usa un perfil de escritorio y un solo cliente. La prueba multijugador de `production studio` depende de StudioTestService y requiere Studio de escritorio.

```powershell
$proceso = .\Roblox.cmd playtest $juego.qa_dir --headless | ConvertFrom-Json
$proceso.opened
.\Roblox.cmd studio-mcp list
.\Roblox.cmd playtest $juego.qa_dir --headless --execute --studio-id ID
```

La primera orden con `--headless` abre otra copia desechable. Elige el ID cuyo archivo coincida con `opened`, con `headless` activo y modo Edit. Al terminar, el controlador solicita el cierre únicamente de esa copia verificada. Studio puede guardar el archivo al cerrar. Si la sesión o las firmas no coinciden, comprueba manualmente su estado y usa `controls.rbxlx` en Studio de escritorio sin `--headless`.

Las pruebas locales de este adaptador usan Rojo, Lune y dobles de Studio. No certifican que las firmas o el comportamiento de una versión concreta de Studio coincidan con los previstos.
