# Roblox SDD Harness 2.0.0

Plantilla para construir juegos de Roblox con Luau, probar sus reglas y repartir tareas entre agentes. Parte de [Harness SDD f39a121](docs/origen.md). La demo de SUDO! 3.1 incluye un ciber, tres estaciones de pedido y la compra de Pico. Puedes crear un proyecto independiente desde la misma carpeta.

## Inicio rápido

```sh
python harness.py setup
python harness.py verify
python harness.py reference
```

Abre `build/game.rbxlx` en Roblox Studio y pulsa Jugar. El escenario se genera al iniciar la partida. Para una prueba completa de la plantilla usa `python harness.py release-check`. La [guía de distribución](docs/distribucion.md) incluye los pasos para Windows, la configuración opcional y los límites de la verificación.

## Crear y revisar una sala

```sh
python harness.py assets resolve "rack de servidores"
python harness.py scene create "Ciber retro" --stations 6 --palette eclipse
python harness.py performance --target low
python harness.py bots --players 16 --seed 42
python harness.py panel --html
```

Abre `build/panel.html` en tu navegador. El [recorrido completo](docs/panel-visual.md) cubre la búsqueda por licencia, la biblioteca compartida, los presupuestos por dispositivo y la preparación de una partida de prueba. El panel se genera sin cuentas ni servicios de pago.

![Ejemplo de la vista del proyecto con una sala y las verificaciones locales](docs/panel-visual.png)

## Versiones del harness

- [2.0.0 · Panel visual, selección de recursos y validación integral](docs/panel-visual.md)
- [1.9.0 · Reutilización de resultados por tarea y presupuesto de contexto](docs/reuse.md)
- [1.8.0 · Presupuestos por dispositivo y contraste con mediciones de Studio](docs/performance.md)
- [1.7.0 · Simulación reproducible de jugadores y pruebas de aislamiento](docs/bots.md)
- [1.6.0 · Paletas y comprobación de coherencia visual de escenas](docs/scene-style.md)
- [1.5.0 · Búsqueda de música, sonidos, iconos y fuentes por licencia](docs/media.md)
- [1.4.0 · Escenarios de ciber, sala de servidores y arcade para Roblox](docs/scene.md)
- [1.3.0 · Biblioteca local compartida, procedencia y detección de duplicados](docs/library.md)
- [1.2.0 · Optimización de mallas, texturas, colisiones y niveles de detalle](docs/optimize.md)
- [1.1.0 · Buscador de modelos CC0, importación y trazabilidad](docs/catalogo.md)
- [1.0.0 · Distribución, referencia automática y validación de la plantilla](docs/distribucion.md)
- [0.9.0 · Panel local de consumo, recursos y equipos en Rust](docs/panel.md)
- [0.8.0 · Simulación de economía, precios y rebirths](docs/economy.md)
- [0.7.0 · Pruebas multijugador y medición de la partida](docs/studio-test.md)
- [0.6.0 · Modelos por lotes, huellas de exportación y comparación visual](docs/assets.md)
- [0.5.0 · Conexión local con Roblox Studio mediante MCP](docs/studio-mcp.md)
- [0.4.0 · Cuotas, selección de cliente y recuperación de sesiones](docs/team-recovery.md)
- [0.3.0 · Intenciones, índice Luau y memoria de decisiones](docs/contexto.md)

## Skills automáticas

Cada encargo selecciona entre una y tres guías de [13 especialidades](docs/skills.md). Una tarea de modelado en Blender recibe instrucciones para mallas. Un rebirth con DataStore recibe economía y persistencia. El selector usa el objetivo, los criterios y los archivos de la tarea.

```sh
python harness.py skills --query "Modelar un rack de servidores en Blender" --context
python harness.py brief RBX-002 --agent codex
python harness.py skills --benchmark
```

La búsqueda externa usa solo términos públicos fijos y una caché local. Las sugerencias requieren revisión antes de usarse. Para trabajar sin conexión añade `--offline` al encargo. [Consulta la guía](docs/skills.md) para ajustar el presupuesto, revisar las sugerencias y compartir hallazgos entre agentes.

## Probar la demo

Sigue la [guía de la primera partida](docs/ejemplo.md). Para iniciar una verificación multijugador abre una [copia independiente de QA](docs/studio-test.md).

Para trabajar en el código usa una terminal en la raíz del proyecto. Se necesita Python 3.10 o superior. En Windows puedes sustituir python por py -3 y en Linux por python3.

```sh
python harness.py doctor
python harness.py check
python harness.py setup
python harness.py verify
```

**check** ejecuta comprobaciones locales y pruebas de Python sin descargar nada. **setup** descarga Rojo, Lune, StyLua, Selene, Luau LSP y las definiciones de Roblox a .rbx/. Compara las descargas con los SHA-256 de [tools.lock.json](tools/rbx/tools.lock.json). Usa versiones fijadas para Windows, Linux y macOS x86-64. Se probó en Linux x86-64. Para otros procesadores instala las versiones nativas en PATH y usa `python harness.py setup --types-only`. El archivo rokit.toml es una alternativa opcional para los binarios.

**verify** ejecuta los controles locales, Lune, formato, lint, tipos, comprobaciones de política y build. Abre `build/game.rbxlx` en Studio. Para editar con sincronización usa `python harness.py serve` y el complemento de Rojo en una copia de desarrollo. El servidor escucha en localhost. Para registrar una partida usa `python harness.py studio` después de verify y sigue la [guía de evidencia](docs/aceptacion.md). Las pruebas locales no demuestran replicación ni rendimiento en dispositivos reales.

## Crear otro juego

Desde la raíz de esta plantilla ejecuta

```sh
python harness.py new ../MiJuego --name MiJuego
cd ../MiJuego
python harness.py setup
python harness.py verify
python harness.py task primera-meta --goal "Llegar a la meta" --accept "Al cruzar la meta se acredita una victoria una sola vez."
python harness.py status
```

La carpeta debe ser nueva. El generador usa [template-files.txt](template-files.txt), reinicia el tablero y sustituye el juego de ejemplo por una plataforma y una prueba de aparición. Conserva las herramientas de arte y ejemplos 3D independientes. Crea tu repositorio Git allí si vas a usar el coordinador. Añade al manifiesto solo archivos reutilizables. No incluyas credenciales o configuración privada.

## Usar el equipo

```sh
python harness.py status
python harness.py brief RBX-001 --agent claude
python harness.py brief RBX-002 --agent antigravity
```

El comando brief prepara texto para claude, codex, opencode o antigravity sin iniciar los clientes. El coordinador de Herdr admite Claude Code y Codex con el modo de suscripción del proyecto. Utiliza los encargos manuales para OpenCode Go y Antigravity. Los proveedores controlan las cuotas y los posibles cargos. Esta plantilla no requiere contratar suscripciones y no activa excedentes.

En una copia con Git, Bash y python3, ejecuta desde la raíz

```bash
bash scripts/harness status
bash scripts/harness check --fresh
bash scripts/harness team resources
bash scripts/harness team plan
```

El perfil **full** exige build, test, lint, tipos, formato y auditoría local. La instalación se realiza aparte. Verás avisos sobre decisiones propuestas, herramientas opcionales o hooks sin activar. En [integraciones](docs/integraciones.md) se explica cómo usar Herdr y Studio MCP. Se propone una tarea simultánea al inicio. Para probar los hooks de Git revisa .githooks/ y usa `bash scripts/harness hooks`. Usa Linux o WSL para ese flujo. Los comandos Python también pueden ejecutarse en Windows.

Empieza por [pico-rutas](specs/pico-rutas/requirements.md) para preparar una toma de práctica. [hud-movil](specs/hud-movil/requirements.md) es independiente. [pico-repeticion](specs/pico-repeticion/requirements.md) depende de las rutas. Ninguna de estas tres propuestas tiene aprobación humana ni está implementada. La [guía de aceptación](docs/aceptacion.md) explica qué revisar antes de empezar una ronda.

## Modelos originales

| [PC beige · Python y Blender](docs/arte.md) | [Switch modular · Bob](docs/integraciones.md#modelos-3d) |
| --- | --- |
| ![PC con monitor de fósforo verde](assets/pc-beige/preview.png) | ![Switch de seis puertos](tools/integrations/switch.png) |
| 1,456 triángulos · OBJ, MTL y GLB | 808 triángulos · archivo procedural y GLB |

Los modelos son recursos de importación opcional. La escena utiliza piezas nativas para funcionar sin subir activos. Las instrucciones de Blender y Bob son independientes de las pruebas de Luau.

## Límites

No se ejecutaron partidas en Roblox Studio, sesiones con las cuentas de IA del propietario ni el workflow remoto. El lector de Herdr y la comunicación con Studio se probaron con respuestas simuladas. La prueba en vivo con dos jugadores sigue pendiente. Las pruebas de reglas y compilación se ejecutan localmente. La demo dura una sesión y termina al comprar a Pico. El workflow de GitHub Actions queda manual y puede consumir minutos si lo ejecutas. No publica ni sube activos.

[Arquitectura](docs/architecture.md) · [Revisión](CHECKPOINTS.md) · [Límites de seguridad](docs/security.md) · [Licencia de origen](LICENSE.upstream)
