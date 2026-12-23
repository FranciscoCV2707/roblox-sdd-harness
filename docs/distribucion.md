# Roblox SDD Harness 2.0.0

## Empezar sin servicios externos

Desde un clon nuevo, instala Python 3.10 o superior. En Windows puedes usar `py -3` y en Linux `python3`.

```sh
python harness.py --version
python harness.py setup
python harness.py release-check
```

`setup` necesita internet para descargar binarios y definiciones fijados en el proyecto. `release-check` no inicia clientes de IA ni invoca Blender, Bob o Studio. Repite los controles locales y prepara un lugar de QA independiente. Este proceso renueva el identificador de la copia en `build/studio-test.rbxlx`. Termina cualquier sesión anterior antes de repetirlo. Conserva las fichas manuales.

El informe en `build/release.json` separa la verificación de la demo y la plantilla. La segunda se crea en una carpeta temporal y recibe solo las herramientas de desarrollo ya verificadas. La prueba genera una tarea de arte, prepara encargos sin red para los cuatro clientes y vuelve a crear otro proyecto para detectar estado heredado. El comando no publica nada. Ante un fallo se retira el informe anterior.

La [guía de la versión 2.0](panel-visual.md) incluye la creación de escenarios, el panel visual y el recorrido de prueba de la plantilla. La biblioteca compartida permanece fuera del proyecto. Los modelos de terceros requieren revisión antes de usarse.

## Elegir la herramienta

| Objetivo | Comando desde la raíz |
| --- | --- |
| Consultar los símbolos de Luau | `python harness.py index pedidos` |
| Encontrar guías locales | `python harness.py skills --query "Crear un rack en Blender" --offline --context` |
| Revisar una tarea de ejemplo | `python harness.py brief RBX-002 --agent codex --offline` |
| Revisar cuotas sin iniciar agentes | `python harness.py team quota` |
| Comparar tres políticas de precios | `python harness.py economy --compare --csv` |
| Crear 15 variantes sin Blender | `python harness.py assets batch --count 15 --out build/lote` |
| Ver el tablero sin compilador | `python harness.py panel --json` |
| Abrir el monitor de terminal con rustc | `python harness.py panel` |
| Generar la referencia técnica | `python harness.py reference` |
| Detectar cambios desde la generación | `python harness.py reference --check` |

Consulta la [referencia automática](referencia.md), el [flujo de revisión de guías](skills.md) y la [recuperación de sesiones](team-recovery.md). La consulta de sugerencias públicas se realiza al seleccionar guías salvo que se indique `--offline` o `RBX_SKILLS_OFFLINE=1`.

## Validación antes de usar con jugadores

- Prueba [la copia local con dos clientes](studio-test.md) en Studio. Reporta fallos del HUD, entrada táctil, tiempos, uso de memoria y aislamiento de jugadores. Revisa las capturas con una cámara y una resolución reproducibles. La instrumentación mide la lógica de las interacciones de la demo. La activación física de los avisos se comprueba a mano.
- Confirma la conexión con el servidor [MCP de Studio](studio-mcp.md) en la máquina donde está abierto el editor. Las pruebas incluidas usan un servidor de protocolo simulado y no acreditan compatibilidad con una instalación específica.
- Para el flujo de equipo, revisa las cuotas reales y la política de facturación del cliente. Los simuladores no consumen cuota. Los lanzamientos voluntarios en Herdr sí pueden consumirla.
- Abre un juego independiente con `python harness.py new ../MiJuego --name MiJuego`. Dentro del nuevo juego repite setup y verify. Se reinician las especificaciones, las tareas y los scripts del juego. Los modelos demostrativos quedan disponibles como herramientas de trabajo.

La versión identifica la plantilla. No implica que SUDO Tycoon haya completado sus fases de producción. El flujo de GitHub Actions es manual. El código y los ejemplos pueden usarse localmente sin contratar otra suscripción.
