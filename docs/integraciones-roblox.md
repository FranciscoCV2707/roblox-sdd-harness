# Qué herramientas de Roblox se pueden usar con el harness

Para empezar basta con Rojo y las herramientas locales. Genera [tres o cuatro variantes](variantes19.md) en modo `eco`, mide cada una en Studio y decide después si vale la pena pagar por mejorar una pieza.

| Nivel | Qué puedes hacer hoy |
| --- | --- |
| Ya integrado | Ejecutar una orden del harness. Algunos pasos requieren una aplicación local o intervención manual. |
| Catálogo | Consultar una ficha o propuesta de dependencia. La consulta deja intacto el juego. |
| Por archivo | Trabajar en la aplicación externa y traer un archivo compatible. |
| Posponer | Mantener la herramienta fuera del flujo hasta resolver una necesidad concreta. |

## Desarrollo, asistentes y control de gastos

| Herramienta | Nivel | Uso y límites |
| --- | --- | --- |
| [Rojo](https://github.com/rojo-rbx/rojo) | Ya integrado | `python harness.py setup` prepara las herramientas. Usa `python harness.py build` para compilar o `python harness.py serve` para sincronizar con Studio. |
| [Guías de desarrollo de juegos](guides20.md) | Ya integrado | `python harness.py skills --audit` verifica las fichas locales y las referencias de origen. El selector también funciona sin red. |
| [OpenGame](opengame20.md) | Ya integrado | `python harness.py opengame prototype` genera un ensayo web local. `opengame probe` consulta un servidor MCP de confianza con autorización explícita. Para exportar un escenario a Roblox usa [gamekit](arena20.md). |
| [MCP oficial de Roblox](https://create.roblox.com/docs/studio/mcp) | Ya integrado | Habilítalo en Studio y ejecuta `python harness.py studio-mcp list`. Usa un controlador a la vez. Consulta la [conexión local](studio-mcp.md). |
| [Chrrxs/robloxstudio-mcp](https://github.com/Chrrxs/robloxstudio-mcp) | Ya integrado | Importa una captura MCP o ejecuta [pruebas en Studio](multistudio18.md) con un puente local instalado explícitamente. |
| [RoPilot](https://ropilot.ai/) | Ya integrado | El [flujo](ropilot.md) asistido prepara una plantilla aislada. Con `--four` incorpora el resultado en D. Tú ejecutas el encargo en RoPilot. |
| [ZeroScript-Free](https://github.com/sebattfg/ZeroScript-Free) | Por archivo | Trabaja sobre una copia en Studio. Revisa y exporta el lugar en XML. ZeroScript se gestiona aparte de RoPilot, sin compartir cuenta, saldo ni recibos en el harness. |
| [Rebirth](https://userebirth.com/) | Ya integrado | Usa el [flujo asistido](rebirth.md) para encargar cambios sobre una plantilla aislada e incorporarlos a B tras revisar el XML. |
| [GuiForge](https://rbx-guiforge.netlify.app/) | Ya integrado | [Puente MCP local](guiforge22.md) para Claude Code y Codex. Edita sobre un JSON guardado, compara revisiones y permite exportación experimental mediante navegador. |
| [ForgeGUI](https://forgegui.com/) | Ya integrado | El [conector MCP](forgegui.md) permite preparar recursos de interfaz y verificar su importación. |

Los tres proveedores de pago son opcionales. Consulta `python harness.py budget status` y configura el [límite conjunto](presupuesto19.md) antes de encargar trabajo. Los límites de RoPilot empiezan apagados. Registra Actions enteras o Credits con hasta tres decimales y el gasto en centavos de dólar. El registro es local y requiere conciliar el consumo real. No consulta el saldo ni recarga la cuenta.

### Comparar capturas sin instalar otro servidor

Desde la raíz del proyecto prepara las copias para Studio.

```sh
python harness.py variants generate fonda --design examples/venues/restaurant.json --mode eco
python harness.py variants checkout fonda
```

En Windows evita abrir ZeroScript y RoPilot al mismo tiempo. El [puente de ZeroScript](https://github.com/sebattfg/ZeroScript-Free/blob/master/bridge.py) puede cerrar procesos de RoPilot si hay conflicto en el puerto 13469. Si pruebas ZeroScript, guarda la copia C revisada como `MiCopia.rbxlx` y ejecuta `python harness.py variants import fonda c MiCopia.rbxlx` antes de tomar capturas. Revisa los cambios de código y el [contrato de variantes](variantes.md) antes de jugar.

Mide A, B y C con la misma cámara, resolución y estado de juego. Para B pide `capture_screenshot` con `{"format":"png","frames":1}` en [Chrrxs](https://github.com/Chrrxs/robloxstudio-mcp/blob/9c5a4dddb0e2f1ff732be80c00fe5efa4e0997b5/packages/core/src/tools/index.ts#L7399-L7445). Guarda en `captura.json` el resultado de `tools/call` con una imagen PNG en base64. Para A y C usa PNG locales. Conserva la medición de A como referencia.

```sh
python harness.py variants evidence fonda a interfaz --capture A.png
python harness.py variants evidence fonda b interfaz --mcp-result captura.json
python harness.py variants evidence fonda c interfaz --capture C.png
python harness.py variants compare fonda
python harness.py variants merge fonda --auto-fix
python harness.py variants audit fonda
```

La captura aporta evidencia visual. Juega la fusión en Studio para comprobar controles, guardado y comportamiento multijugador.

## Mecánicas e interfaz

Consulta el [catálogo de dependencias](open-source.md) con `python harness.py oss --query "ZonePlus Cmdr A-Chassis" --brief` y revisa sus avisos con `python harness.py oss --audit`. Compara cada candidato con las [mecánicas locales](gameplay.md) y la [interfaz en Luau](ui.md) antes de añadir dependencias.

| Herramienta | Nivel | Cuándo considerarla |
| --- | --- | --- |
| [ZonePlus](https://github.com/1ForeverHD/ZonePlus) | Catálogo | Para detectar entradas y salidas de zonas complejas. |
| [Cmdr](https://github.com/evaera/Cmdr) | Catálogo | Para administración con permisos comprobados en el servidor. |
| [A-Chassis](https://github.com/lisphm/A-Chassis) | Catálogo | Prueba un vehículo aparte si Drive resulta insuficiente. |
| [ProfileStore](https://github.com/MadStudioRoblox/ProfileStore) | Ya integrado | [Registro de victorias y récords](profilestore18.md) separado de otros perfiles, con modo de prueba. |
| [Raycast Hitbox](https://github.com/Swordphin/raycastHitboxRbxl) | Posponer | Evalúa golpes cuerpo a cuerpo con validación del servidor. |
| [Satchel](https://github.com/ryanlua/satchel) | Posponer | Verifica que la mochila no duplique el inventario ni sus controles. |
| [Fusion](https://github.com/dphfox/Fusion) | Ya integrado | [Estado reactivo y panel de equipo](dashboard18.md) en variantes completas. |
| [React Lua](https://github.com/jsdotlua/react-lua) | Posponer | Valora esta alternativa si un juego ya usa React. |
| [OnyxUI](https://github.com/loneka/onyx-ui) | Ya integrado | [Panel de equipo](dashboard18.md) con Fusion y ColorUtils. |
| [TopbarPlus](https://github.com/1ForeverHD/TopbarPlus) | Posponer | Comprueba los menús y el espacio disponible en móvil. |
| [Roact](https://devforum.roblox.com/t/roact-ui-framework-crash-course-deprecated/796618) y [Codify](https://github.com/cxmeel/codify-plugin) | Posponer | Reserva Roact para proyectos heredados y revisa cualquier código exportado por Codify. |
| [Penpot](https://penpot.app), [Inkscape](https://inkscape.org) y [Krita](https://krita.org) | Por archivo | Exporta [iconos PNG](ui-icons.md) y prueba `python harness.py ui icons play --sprite gema=assets/gema.png --size 128`. |

## Modelos, mapas y sonido

| Herramienta | Nivel | Uso y límites |
| --- | --- | --- |
| [Blender](https://www.blender.org) | Ya integrado | Instálalo localmente para trabajar con [superficies](surface.md) y [personajes](puppet.md). |
| [Plugin oficial de Blender](https://github.com/Roblox/roblox-blender-plugin) y [Blender Animations Plugin](https://github.com/Cautioned/Blender-Animations-Plugin) | Posponer | La transferencia directa entre aplicaciones se gestiona fuera del harness. |
| [Blockbench](https://www.blockbench.net) y [TRELLIS.2](https://github.com/microsoft/TRELLIS.2) | Por archivo | Revisa geometría y texturas en Blender y exporta un GLB compatible. |
| [UniRig](https://github.com/VAST-AI-Research/UniRig) | Posponer | Valida primero el esqueleto y las animaciones en Studio. |
| [Hunyuan3D](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1) | Posponer | Revisa las condiciones de los pesos y del territorio aplicable. |
| [Kenney](https://kenney.nl) y [Quaternius](https://quaternius.com) | Catálogo | Descarga manualmente el modelo elegido y documenta su procedencia. |
| [Poly Haven](https://polyhaven.com) | Ya integrado | `python harness.py assets search laptop --online` consulta el [catálogo](catalogo.md). Descarga solo las variantes compatibles. |
| [Relieves de Ribzix](https://github.com/ribzix/ribzix.github.io) y [F3X](https://github.com/F3XTeam/RBX-Building-Tools) | Por archivo | Usa el [editor de terreno](https://create.roblox.com/docs/studio/terrain-editor) o construye en Studio. Importa el lugar revisado en XML. |
| [ACE-Step 1.5](https://github.com/ACE-Step/ACE-Step-1.5) | Ya integrado | `python harness.py audio ace bosque --prompt "Bosque en calma"` prepara una solicitud. El envío con `--submit-local` requiere un [servidor local](audio-external.md). |
| [LMMS](https://lmms.io) y [Audacity](https://www.audacityteam.org) | Por archivo | Exporta WAV PCM y usa [audio import](audio.md). Comprueba los [requisitos de Roblox](https://create.roblox.com/docs/audio/assets) antes de subir audio. |

## Referencias externas

**Posponer** la incorporación de juegos completos. [Miner’s Haven](https://devforum.roblox.com/t/miners-haven-open-sourced-everything-you-need-to-make-your-own-factory-game/350767), [Vesteria](https://devforum.roblox.com/t/vesteria-open-source/842436) y [Tetragon Fortress](https://devforum.roblox.com/t/tetragon-fortress-is-now-open-source-under-gpl3/2072337) sirven para estudiar proyectos. [Awesome Roblox](https://github.com/awesome-roblox/awesome-roblox) sirve para descubrir otros candidatos. Antes de reutilizar material, verifica los [derechos y créditos](rights.md) de cada archivo y conserva una copia del juego original.
