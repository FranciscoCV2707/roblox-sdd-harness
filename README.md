# Roblox SDD Harness 3.0.0

Crea juegos de Roblox a partir de un plan propio. El género, el número de jugadores, las reglas y el estilo los decide cada proyecto. La plantilla genera un lugar de prueba con suelo, aparición y cámara. Al aplicar el diseño crea tareas, dependencias, documentos de especificación y casos de prueba para guiar la implementación.

## Inicio rápido en Windows x64

Abre PowerShell o CMD en la raíz del repositorio con Python 3.10 o posterior y Git instalados. No necesitas WSL para la CLI nativa.

~~~powershell
.\Roblox.cmd install
.\Roblox.cmd doctor --profile all
.\Roblox.cmd autopilot
~~~

La instalación local prepara las herramientas y ejecuta las pruebas. El diagnóstico completo también identifica componentes de Studio y clientes de IA que puedes omitir para el trabajo local. El piloto muestra la cola sin enviar datos. Cuando crees otro juego, ejecuta la instalación dentro de su propia carpeta.

[Guía del piloto y límites](docs/autopilot.md) · [Cambios por versión](docs/roadmap-3.md) · [Comprobar la entrega](docs/delivery.md) · [Medir los tokens](docs/metrics.md)

## Empezar con tu juego

Desde el repositorio, usa Python 3.10 o posterior. En Windows puedes sustituir `python` por `py -3` y en Linux por `python3`.

```sh
python harness.py new ../MiJuego --name "Mi juego"
cd ../MiJuego
python harness.py plan check
```

Abre `game.plan.json` y completa los campos que señala el control. El borrador comienza en 0 %. Si ya tienes un documento de diseño, la [guía del plan](docs/gameplan.md) incluye una instrucción para que tu agente lo convierta sin inventar decisiones.

Al alcanzar el 100 % de cobertura, prepara los borradores y revisa la primera tarea.

```sh
python harness.py plan apply
python harness.py status
python harness.py brief RBX-001 --role spec --agent codex --offline
python harness.py panel --html
```

El panel de `build/panel.html` distingue cobertura, aprobación y tareas terminadas. El responsable humano valida el diseño y las especificaciones antes de que los agentes implementen. Una cobertura completa no demuestra que el juego esté terminado ni probado.

## Probar con un plan ya escrito

Elige una fila y ejecuta el comando desde este repositorio. Cada destino debe ser una carpeta nueva.

| Diseño | Comando |
| --- | --- |
| [Plataformas y cronómetro](examples/plans/obby.json) | `python harness.py new ../Islas --plan examples/plans/obby.json` |
| [Rompecabezas cooperativo](examples/plans/cooperativo.json) | `python harness.py new ../Duo --plan examples/plans/cooperativo.json` |
| [Construcción libre](examples/plans/creativo.json) | `python harness.py new ../Taller --plan examples/plans/creativo.json` |

Estos proyectos incluyen un tablero pendiente y una escena base. La [demo jugable de SUDO! Tycoon](examples/sudo-tycoon/README.md) queda separada. Para recuperarla usa `python harness.py new ../Demo --example sudo-tycoon`.

## Desarrollo y pruebas

Ejecuta desde la carpeta del juego.

```sh
python harness.py setup
python harness.py verify
python harness.py scene create "Mapa principal"
python harness.py panel --html
```

Abre `build/game.rbxlx` en Studio y pulsa Jugar. El [mapa por zonas](docs/scene.md) se genera por separado para que puedas revisarlo. Configura los [bots](docs/bots.md) y las [pruebas de Studio](docs/studio-test.md) según las reglas de tu juego. Para comprobar la distribución completa usa `python harness.py release-check`.

El [equipo de agentes](docs/integraciones.md) puede preparar encargos para Codex, Claude Code, OpenCode y Antigravity. Cada encargo carga como máximo tres guías y solo los casos de su tarea dentro del presupuesto de contexto. Puedes trabajar sin búsquedas externas con `--offline`. No hacen falta nuevas suscripciones para las herramientas locales.

[Guías y presupuesto](docs/skills.md) · [Modelos 3D y licencias](docs/catalogo.md) · [Panel local](docs/panel-visual.md) · [Distribución](docs/distribucion.md) · [Origen](docs/origen.md)

## Versiones del harness

- [3.0.0 · Piloto supervisado con revisión independiente e integración local](docs/roadmap-3.md)
- [2.9.0 · Medición por tarea aceptada y pruebas de regresión](docs/roadmap-3.md)
- [2.8.0 · Entrega respaldada por evidencias de cada criterio](docs/roadmap-3.md)
- [2.7.0 · Cola recuperable y clientes de suscripción nativos](docs/roadmap-3.md)
- [2.6.0 · Diagnóstico previo y pruebas por alcance](docs/roadmap-3.md)
- [2.5.0 · Análisis de contradicciones y cambios del plan](docs/roadmap-3.md)
- [2.4.0 · Mapa Luau y reutilización por dependencias](docs/roadmap-3.md)
- [2.3.0 · Encargos compactos con criterios y pruebas protegidas](docs/roadmap-3.md)
- [2.2.0 · Diagnóstico por perfil y Windows x64](docs/roadmap-3.md)
- [2.1.0 · Plan de juego, proyectos por género y pruebas adaptables](docs/gameplan.md)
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

## Modelos originales

| [PC beige · Python y Blender](docs/arte.md) | [Switch modular · Bob](docs/integraciones.md#modelos-3d) |
| --- | --- |
| ![PC con monitor de fósforo verde](assets/pc-beige/preview.png) | ![Switch de seis puertos](tools/integrations/switch.png) |
| 1,456 triángulos · OBJ, MTL y GLB | 808 triángulos · archivo procedural y GLB |

Los modelos son recursos de importación opcional. La escena utiliza piezas nativas para funcionar sin subir activos. Las instrucciones de Blender y Bob son independientes de las pruebas de Luau.

## Límites

No se ejecutaron partidas en Roblox Studio, sesiones con las cuentas de IA del propietario ni el workflow remoto. El lector de Herdr y la comunicación con Studio se probaron con respuestas simuladas. La prueba en vivo con dos jugadores sigue pendiente. Las pruebas de reglas y compilación se ejecutan localmente. El workflow de GitHub Actions queda manual y puede consumir minutos si lo ejecutas. No publica ni sube activos.

[Arquitectura](docs/architecture.md) · [Revisión](CHECKPOINTS.md) · [Límites de seguridad](docs/security.md) · [Licencia de origen](LICENSE.upstream)
