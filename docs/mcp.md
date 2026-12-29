# Conectar el harness por MCP

El servidor local `roblox_sdd` permite al agente consultar la disponibilidad y elegir una ruta por tarea. Al iniciarlo de forma normal solo expone `harness_status` y `harness_route`. No requiere cuentas para esas dos operaciones. Las herramientas de Studio, la generación de ForgeGUI y la entrega de un encargo de RoPilot se habilitan por separado al arrancar el servidor.

## Recibir propuestas de un torneo

El [puente de diversidad](connect24.md) abre una sesión de `tournament-mcp` para una plaza concreta en espera. El cliente puede consultar el estado, recibir una consigna y entregar su propuesta. La [copia de Studio](studio24.md) permite completar un encargo de RoPilot o Rebirth. El [coordinador local](tournament24.md) recoge, compara y fusiona. Estos permisos quedan separados de `roblox_sdd`.

## GuiForge con servidor propio

[GuiForge](guiforge22.md) utiliza una entrada MCP independiente llamada `guiforge`. Para trabajar sobre una copia local, importa el JSON y ejecuta `python harness.py guiforge config menu --client codex` o cambia el cliente a `claude`. El servidor comienza en modo de consulta. Habilita `--write` para crear variantes. El acceso opcional al editor mediante Playwright exige además `--editor`. Estas opciones dejan intactas la ruta de `roblox_sdd` y la configuración del proveedor ForgeGUI.

## Primera prueba en Windows

Desde la raíz del proyecto, con Python 3.10 o posterior, ejecuta en PowerShell lo siguiente.

```powershell
.\Roblox.cmd mcp status
.\Roblox.cmd mcp route gui --no-extra-cost
.\Roblox.cmd mcp config --client codex
```

En Linux o macOS usa `python3 harness.py` en lugar de `.\Roblox.cmd`. Verás una ruta local con `sent=false` y la configuración de tu máquina. El segundo comando previsualiza. El tercero imprime la entrada de configuración y deja intactos tus archivos.

| Cliente | Cómo registrar el servidor |
| --- | --- |
| [Codex CLI](https://developers.openai.com/codex/mcp/) | Añade el bloque TOML de `mcp config --client codex` a la configuración de confianza de tu cliente. Verifica con `codex mcp list`. |
| [Claude Code](https://code.claude.com/docs/en/mcp) | Usa `mcp config --client claude` y combina la entrada `roblox_sdd` dentro de `mcpServers` en la configuración MCP. Verifica con `/mcp`. |
| [Antigravity](https://antigravity.google/docs/mcp/) | Usa `mcp config --client antigravity` y combina la entrada en `mcpServers` de `mcp_config.json`. Revisa las herramientas activas tras reiniciar la sesión. |
| [Herdr](integraciones.md) | Abre cada cliente en un panel. Apunta todos al servidor de la misma copia principal para compartir presupuestos y bloqueos. Asigna los permisos de Studio a un solo panel. |

Conserva las demás entradas. Repite la configuración si mueves el juego o cambias de Python. Las rutas absolutas son locales. Evita subir la configuración personal a Git. El cliente arranca Python con argumentos separados, sin intérprete de órdenes, en perfil `eco`. La orden `mcp serve` espera mensajes JSON por entrada estándar. Para comprobar la conexión pide al agente lo siguiente.

> Ejecuta harness_status. Después consulta harness_route con task igual a playtest. Indica qué está instalado y qué falta. No inicies Studio ni uses otros servidores.

`launcher_found` significa que existe el lanzador de Studio. `key_present` solo indica que llegó una variable al proceso. Las cuotas son las registradas en esta copia. Ninguno de estos indicadores acredita una sesión iniciada, un saldo real o el permiso del titular.

## Elegir una ruta

| Tarea en `mcp route` o `harness_route` | Ruta si reúne las condiciones | Alcance |
| --- | --- | --- |
| `state`, `capture` | Studio MCP | Comprueba que la ventana seleccionada está en edición local. La captura se guarda en `build/`. |
| `playtest` | Studio MCP | Ejecuta la prueba de dos clientes desde la CLI con la copia preparada y su testigo. |
| `gui`, `image`, `model` | ForgeGUI | Prepara un icono GUI, imagen o modelo. Solo `gui` puede vincularse a una pieza de C. |
| `map`, `mechanics` | RoPilot | Prepara la plantilla de intercambio para una pieza de un experimento y su grupo, con la reserva correspondiente. |

Para el proveedor externo hacen falta ID de solicitud, texto, unidad y cuota disponible. En MCP, `request`, `prompt`, `experiment` y `component` son cadenas. Usa `credits` entero para ForgeGUI, `actions` o `rp_credits` como cadena para RoPilot. Solo una unidad por solicitud. Los clientes no pueden autorizarse con argumentos como `execute`, `included` o `allow_paid`.

Si la ruta queda bloqueada antes de empezar, `provider=local` explica la causa en `reason` y sugiere una orden en `next`. En un experimento con pieza válida, el harness compara las propuestas guardadas y devuelve la candidata en `candidate` sin editar el juego. Con `--execute` devuelve código 1 si la acción solicitada no ocurrió. Una simulación local deja Studio en `pending`. Ante un resultado incierto se conserva la reserva y se detienen los envíos.

## RoPilot con Codex o Antigravity

Activa **Settings → MCP connections → Add Ropilot MCP server** en [Ropilot Studio](https://ropilot.ai/roblox-mcp-server). Comprueba la conexión de Ropilot en el mismo cliente donde registraste `roblox_sdd`. Son dos entradas distintas. Para usar Claude con Ropilot, inicia sesión dentro de Ropilot Studio. El registro automático externo de Claude Desktop es diferente de Claude Code. El harness permite a Claude Code usar sus herramientas locales y ForgeGUI.

Este ejemplo en PowerShell crea un experimento local y previsualiza una solicitud. La cifra de acciones es un ejemplo de límite elegido por el titular.

```powershell
.\Roblox.cmd variants auto demo --design examples/venues/nodo-cero.json --four --mode custom --provider ropilot
.\Roblox.cmd variants privacy demo
.\Roblox.cmd ropilot status
.\Roblox.cmd mcp route map --experiment demo --component mapa --request ruta --actions 3 --prompt "Señala la entrada y el camino de regreso"
```

1. Si deseas continuar, comprueba el saldo real y configura tu límite de [Actions o Credits](ropilot.md). Repite la última orden con `--execute --included` solo si la cuota está cubierta. El resultado contiene `directory` y la huella de la plantilla. La ejecución reserva localmente y deja `sent=false`.
2. Verifica `encargo.txt`. Desconecta Rojo y Team Create. Cierra el original y abre únicamente `trabajo.rbxlx` en Studio. Si usas un agente con acceso a archivos, aísla su espacio de trabajo en la carpeta de intercambio.
3. Para entregar el texto al agente, agrega temporalmente `"--ropilot-job", "demo", "ruta"` al final del arreglo `args` de la entrada generada, reinicia y solicita `ropilot_handoff` sin parámetros. Es una autorización para compartir el texto con ese cliente. El harness revisa vigencia, política, límites, huellas y contrato. Entrega el texto **una sola vez**, sin archivos ni rutas privadas.
4. Confirma con el responsable antes de usar el MCP de Ropilot en la ventana de intercambio. El cliente controla las operaciones. El harness no envía instrucciones directamente al proveedor ni puede limitar los gastos de otro plugin. Retira la opción temporal. Ante una desconexión revisa el estado antes de continuar.
5. Guarda el resultado en XML y usa `variants adopt demo ruta --provider ropilot` para volver a D. Revisa las fuentes y concilia el consumo real según [la guía](ropilot.md). La entrega del texto no demuestra que se haya editado o probado el juego.

**Diagnóstico opcional.** Solo si tu cliente muestra explícitamente un servidor Streamable HTTP local, define `ROPILOT_MCP_URL` en el entorno con esa dirección verificada y ejecuta `python harness.py ropilot-mcp probe --connect --confirmed`. Admite únicamente HTTP local con puerto explícito, sin claves, redirecciones ni proxy. Realiza la inicialización y consulta `tools/list`. No llama herramientas ni prueba la identidad del servidor. Si la aplicación utiliza otro transporte, conserva su registro automático. No adivines una URL o puerto.

## ForgeGUI con autorización por encargo

Usa la cuenta de [forgegui.com](https://forgegui.com/) y el destino del [complemento de producción](https://github.com/elwinhe/forgegui-plugins). El cliente HTTP del harness usa `FORGEGUI_API_KEY`. No pegues la clave en el chat, archivos del proyecto ni argumentos. Para una conexión por Codex que necesite esa variable se puede añadir `env_vars = ["FORGEGUI_API_KEY"]` dentro del bloque TOML y definir el valor fuera del proyecto. No concedas acceso al agente si solo vas a usar la CLI.

```powershell
.\Roblox.cmd forgegui status
.\Roblox.cmd mcp route gui --request insignia --credits 2 --prompt "Insignia dorada de exploración"
```

Los 2 créditos ilustran un límite local. Comprueba tus costos, permisos y [cuotas](forgegui.md). Si hay clave y presupuesto para uso incluido, la vista previa devuelve `approval_sha256`. Elige **una** vía de ejecución.

- **CLI.** Repite la orden con `--execute --included` para enviar el encargo una vez.
- **Agente.** Tras revisar la vista previa, añade temporalmente `"--forge-once", "HUELLA", "--included"` al final de `args`, reemplazando `HUELLA` por el valor completo. Reinicia el cliente. La herramienta `forgegui_generate` acepta únicamente los mismos parámetros. Retira ese permiso al terminar.

Si el recurso llega en la primera respuesta, el harness guarda y evalúa el lote `asset_id` en `assets/forgegui/mcp-…`, excluido de Git. Inspecciona `visual` y los permisos antes de usarlo. Un rechazo visual detiene la operación.

El estado `queued` significa que todavía no hay entrega. Revisa `forgegui status --request insignia` y, si existe un trabajo consultable, `forgegui poll insignia --import-as insignia`. No dupliques la solicitud ni cambies de cuenta tras una interrupción. Esta conexión nunca publica activos, compra créditos ni habilita recargas.

## Roblox Studio, recursos y privacidad

Habilita el [servidor de Studio](https://create.roblox.com/docs/studio/mcp) en Windows o macOS. Abre una copia local sin publicar. En PowerShell, reemplaza `ID` por el identificador de la ventana que elegiste.

```powershell
.\Roblox.cmd studio-mcp list
.\Roblox.cmd mcp route state --studio-id ID --local-copy --execute
.\Roblox.cmd mcp route capture --studio-id ID --local-copy --execute
```

Para que el agente haga esas comprobaciones añade temporalmente `"--studio-id", "ID", "--local-copy"` a `args`. Se ofrecen `studio_check` y `studio_capture` sin parámetros. El agente recibe el nombre y la huella de la imagen, sin el contenido binario. No se combina ese permiso con una entrega de RoPilot. Para probar dos clientes, realiza `verify` y `studio-test prepare`, abre `build/studio-test.rbxlx` y ejecuta `mcp route playtest --studio-id ID --local-copy --execute` desde la CLI. Revisa [las mediciones](studio-test.md).

- **Recursos.** Se procesa una petición a la vez. Los [perfiles](perfiles.md) limitan los hilos, aplican el control de CPU disponible y revisan la memoria antes del trabajo pesado. La meta de RAM es orientativa. El proceso en espera libera el turno compartido de Windows. Los límites no controlan las aplicaciones abiertas por separado.
- **Privacidad.** Usa [la política del proyecto](privacidad19.md) o `RBX_CONFIDENTIAL=1` para bloquear la salida. `--private` y `--no-extra-cost` impiden el uso de proveedores externos en esa operación. `RBX_ROPILOT_OFFLINE=1` bloquea el diagnóstico y la entrega de RoPilot. `RBX_FORGEGUI_OFFLINE=1` bloquea el cliente remoto de ForgeGUI. Conserva un único controlador de Studio. Los bloqueos del harness no abarcan las conexiones abiertas por otras aplicaciones.
- **Retirada.** Elimina la entrada local `roblox_sdd` de cada cliente, reinicia la sesión y retira las variables correspondientes. Conserva los libros privados de `.agent-team/` para conciliar cualquier pendiente.

## Diseño y comparación en local

Con `python harness.py mcp config --client codex --design-tools` obtienes una configuración que incluye `--no-extra-cost`. También funciona para `claude` y `antigravity`. El parámetro `--design-tools` en `mcp serve` habilita dos consultas adicionales.

| Herramienta | Argumentos de ejemplo | Resultado |
| --- | --- | --- |
| `harness_guides` | `{"goal":"IA de NPC y cámara táctica con disparos"}` | Selección local con hasta tres guías y su tamaño estimado. |
| `gamekit_compare` | `{"seed":42,"units":4,"size":15,"style":"forest"}` | [Comparación de cuatro arenas](arena20.md) y sus resultados de bots. |

Ambas funcionan con datos locales. No aceptan comandos, rutas, credenciales ni permisos de publicación. Para compilar usa la CLI. El [cliente de OpenGame](opengame20.md) se inicia por separado y solo con autorización en la terminal.

## Consultar variantes desde Claude o Codex

Activa `--variant-tools` para añadir `harness_variants` al servidor `roblox_sdd`. Es un permiso de lectura independiente de `--design-tools`. La configuración incluye `--no-extra-cost`. Elige el comando de tu cliente y registra la entrada resultante como se indica arriba.

```powershell
.\Roblox.cmd mcp config --client codex --variant-tools
.\Roblox.cmd mcp config --client claude --variant-tools
```

Si ya tienes un experimento llamado `faro`, pide al agente que consulte `harness_variants` con `{"experiment":"faro"}`. Para crear uno local que permita esta consulta, puedes ejecutar `python3 harness.py variants auto faro --design examples/production/islas.json --count 6 --no-extra-cost`.

| Campo | Cómo leerlo |
| --- | --- |
| `count`, `origins` | Número de candidatas y origen por letra. Las procedencias desconocidas aparecen como `other`. |
| `comparison`, `final` | Selección recalculada sin preferencias manuales y selección guardada. Antes de fusionar, `final` vale `null`. |
| `components`, `hidden_components` | Claves estándar visibles y cantidad de componentes personalizados o protegidos que se omiten. |
| `rubric` | Variantes sin rúbrica, número de criterios pendientes entre todas las candidatas, mediciones incompatibles e incidencias críticas. |
| `similarity` | XML distintos, pares para revisar y coincidencia máxima de líneas de código. Si no hay muestras comparables el porcentaje vale `null`. El código común de las plantillas también cuenta. |
| `next_round` | Componentes visibles por debajo de la meta, sin alternativas, duplicados o pendientes de probar con jugadores. |

El servidor valida el expediente y analiza los XML locales en memoria. No abre Studio, ejecuta scripts del juego, reserva créditos ni guarda informes. Omite títulos, rutas, código, capturas, identificadores de recursos y texto libre. El cliente MCP recibe el resumen. Activa el permiso solo en clientes de confianza, pues permite consultar por ID cualquier experimento no privado de esta copia. Si el servidor o el experimento usan `--private`, o el proyecto es confidencial, la consulta se bloquea. Usa `variants compare` desde la terminal para esos proyectos.
