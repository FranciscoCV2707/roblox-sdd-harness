# Recibir una variante desde un cliente MCP

En un torneo público de diversidad, el cliente de la plaza puede pedir su consigna, crear una versión desde cero y dejarla en la bandeja del torneo. El coordinador la recoge automáticamente mientras espera. El puente es un servidor MCP local por entrada y salida estándar. Nunca instala software, pide claves, abre cuentas, compra créditos ni llama al proveedor. **El cliente externo sigue bajo tu control y puede consumir cuota.** Si desconoces el saldo o no puedes bloquear cargos, deja que el torneo use alternativas locales.

| Plaza del ejemplo | Cliente | Entrega incluida en el puente |
| --- | --- | --- |
| C · OpenCode Go | OpenCode v2 | XML local o proyecto de scripts Rojo |
| D · PromptBlox | Codex o Claude Code con el MCP de PromptBlox | Descarga local del XML del juego nuevo |
| E · RoPilot | Codex con el MCP de RoPilot | Copia de Studio vinculada, XML o scripts locales de Rojo |
| F · Rebirth | Plugin operado por ti | [Copia independiente de Studio](studio24.md). Esta plaza no permite el puente MCP del torneo. |

A y B se resuelven localmente en este ejemplo. Los turnos nativos de Codex y Claude requieren autorización aparte en el coordinador. El puente solo admite las plazas compatibles en espera. No funciona para torneos privados ni autónomos.

## Preparar una sesión

Ejemplo con seis plazas. Abre otra terminal para configurar las plazas disponibles mientras el coordinador espera. Usa un ID nuevo para cada torneo.

```sh
python harness.py tournament run demo --design examples/venues/restaurant.json --diversity --count 6 --brief "Reparte pedidos en equipo" --wait 3600 --fallback
python harness.py tournament status demo
```

Comprueba el saldo y desactiva las recargas, el pago por uso y los proveedores alternativos tanto en el cliente como en el servicio elegido. Usa una sesión aislada por plaza, sin claves API ni acceso a otros proyectos o ventanas. Un directorio separado por sí solo no restringe el acceso del cliente al equipo. Comparte solo un objetivo público. La configuración contiene rutas locales, mantenla fuera de Git.

Declara solo la cuota que hayas verificado. Por ejemplo, para Codex durante media hora usa la primera orden. Para Claude Code u OpenCode cambia el nombre del agente. Si dos plazas usan Codex, basta una declaración vigente. Cambiar su vencimiento invalida las configuraciones de Codex aún sin iniciar. Puedes retirar la declaración con `--state unknown` sin `--minutes`.

```sh
python harness.py team quota --agent codex --state included --minutes 30
python harness.py tournament-mcp demo d --client codex --included --no-overage --allowance
```

La segunda orden imprime la configuración de D para este turno. Incorpora solo ese servidor al perfil aislado del cliente, conserva los demás ajustes y reinicia el cliente. En [Codex](https://developers.openai.com/codex/mcp/) usa el bloque TOML en `.codex/config.toml` de un proyecto de confianza. En [Claude Code](https://code.claude.com/docs/en/mcp) usa la entrada de `mcpServers` en `.mcp.json`. En [OpenCode v2](https://opencode.ai/docs/mcp-servers/) usa `mcp.servers` en `opencode.jsonc`. Elimina la entrada al finalizar. Ningún comando modifica el perfil automáticamente.

### PromptBlox

La [guía del proveedor](https://promptblox.ai/guides/coding-agent) explica cómo autorizar su MCP en tu equipo. Comprueba primero que esté conectado y permita descargar el archivo del proyecto. Elige **un solo cliente** para D. Para usar Claude Code en lugar de Codex, declara su cuota y genera este bloque.

```sh
python harness.py team quota --agent claude --state included --minutes 30
python harness.py tournament-mcp demo d --client claude --included --no-overage --allowance
```

`--allowance` confirma capacidad incluida para un juego concreto. La cantidad consumida puede variar. Según los [términos de PromptBlox](https://promptblox.ai/terms), el servicio puede usar créditos extra después de agotar lo incluido y prohíbe la generación automatizada en masa. Si no puedes garantizar que el turno queda cubierto, omite esta plaza externa.

### RoPilot

[RoPilot](https://ropilot.ai/roblox-mcp-server) anuncia la instalación de su MCP en Codex y Claude Desktop. Su lista de instalación automática excluye Claude Code. El puente usa Codex en este flujo. Antes de empezar consulta los límites de [RoPilot](ropilot.md). En el ejemplo, las 20 Actions mensuales y el máximo de 5 por solicitud son límites locales hipotéticos. Usa importes que ya estén incluidos.

```sh
python harness.py ropilot status
python harness.py ropilot configure actions free --limit 20 --per-request 5
python harness.py team quota --agent codex --state included --minutes 30
python harness.py tournament-mcp demo e --client codex --included --no-overage --actions 5
```

La última orden habilita una entrega local por XML o scripts. Para trabajar en Studio, [abre la copia vinculada](studio24.md) antes de iniciar el encargo y añade `--studio-id ID_EDICION` a esa orden. Usa el identificador devuelto al abrir la copia. Mantén Studio en edición y evita otros controladores durante el guardado.

Al pedir la consigna se reservan las Actions una sola vez, por cero centavos. Si la plaza ya fijó un límite positivo, se aplica como máximo y como valor predeterminado. En cualquier otro caso debes declarar `--actions`. La reserva registra la intención y no puede limitar por sí sola las llamadas del cliente externo. Al terminar, incluso tras un error, consulta `ropilot status` y concilia únicamente cantidades que hayas verificado con `ropilot reconcile actions ID --actual CANTIDAD --cents 0 --confirmed`. No supongas consumo cero.

### OpenCode Go

Elige un modelo cubierto por tu cuenta en el cliente y desactiva **Use balance**. La [documentación de Go](https://opencode.ai/docs/console/go/) advierte que en Teams puede venir activado. El puente solo recoge archivos locales y no configura el modelo ni la API.

```sh
python harness.py team quota --agent opencode --state included --minutes 30
python harness.py tournament-mcp demo c --client opencode --included --no-overage
```

## Encargo y retorno

Puedes dar esta instrucción al cliente de la plaza tras revisar la configuración y la cuota.

> Consulta tournament_status. Solo si la fase es waiting y tienes capacidad incluida confirmada, pide tournament_task una vez. Crea un juego nuevo para esa consigna con la herramienta de la plaza. Limítate a la copia o destino asignado. No publiques, ejecutes scripts ni autorices gastos. Si hay dudas sobre cuota o permisos, detente. Al terminar de escribir, llama a tournament_finish. Si pierdes la conexión, consulta el estado sin repetir la creación.

Las tres herramientas se llaman sin argumentos. No aceptan rutas, código, URLs ni nombres de otras plazas. La consigna se entrega una vez y la fase cambia a `issued`. Para archivos, el cliente recibe el destino local de su encargo. Guarda el XML en `Juego.rbxlx` o, donde se permita, escribe scripts `.luau` en `src/server`, `src/shared` y `src/client`. Conserva el manifiesto Rojo original. Los scripts deben tener nombres únicos en cada carpeta, sin archivos `init`, subdirectorios ni enlaces. Se permiten hasta 256 archivos, 1 MiB por script y 16 MiB en total. El XML admite hasta 32 MiB.

Al confirmar el fin, el puente toma el XML, compila una copia aislada de los scripts con Rojo o solicita un único guardado de la ventana vinculada. Verifica la estructura, busca secretos y compila Luau sin ejecutar el juego. El resultado pasa a `inbox/PLAZA.rbxlx` y queda un recibo con la huella SHA-256 en `mcp/PETICIÓN.json` dentro del torneo. La fase `delivered` indica una entrega local. La procedencia, los derechos y la calidad siguen pendientes de revisión.

```sh
python harness.py tournament status demo
python harness.py tournament resume demo
```

Consulta el estado general si el servidor deja de responder después de la recogida. Usa `resume` si el coordinador ya no está esperando o `tournament watch demo --seconds 600 --fallback` para esperar diez minutos y completar las plazas pendientes en local. Una cuota vencida impide emitir un nuevo encargo. La misma sesión puede terminar una entrega ya emitida sin pedir otra generación. Si el torneo ya cerró la plaza o usó una alternativa local, se rechazan las entregas tardías. Si se interrumpe Studio, sigue la [recuperación del borrador](studio24.md). Los [términos de Rebirth](https://userebirth.com/terms) restringen la automatización de su cuenta y el envío por bots.
