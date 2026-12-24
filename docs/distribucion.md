# Roblox SDD Harness 4.0.0

Para compilar las tres plantillas en proyectos temporales usa `python harness.py factory examples`. La [guía de entrega](factory.md) explica cómo probarlas y cómo desarrollar tu propio plan.

## Crear un juego

Con Python 3.10 o posterior, elige una sola opción y una carpeta de destino nueva.

| Objetivo | Comando desde el repositorio |
| --- | --- |
| Empezar con un borrador propio | `python harness.py new ../Juego --name Juego` |
| Probar un plan de plataformas | `python harness.py new ../Islas --plan examples/plans/obby.json` |
| Explorar la demo opcional de SUDO Tycoon | `python harness.py new ../Demo --example sudo-tycoon` |

Entra en la carpeta del proyecto vacío, completa el [plan de juego](gameplan.md) y ejecuta `python harness.py plan check`. Resuelve los pendientes antes de ejecutar `python harness.py plan apply`. También puedes aplicar un archivo propio con `python harness.py plan apply mi-plan.json`. Si usaste `new --plan`, el proyecto ya contiene las tareas del plan.

## Comprobar la distribución

Desde la raíz del proyecto, ejecuta las siguientes órdenes. En Windows puedes usar `py -3` y en Linux `python3`.

```sh
python harness.py --version
python harness.py setup
python harness.py release-check
```

`setup` necesita internet para descargar binarios y definiciones fijados en el proyecto. `release-check` no inicia clientes de IA ni invoca Blender, Bob o Studio. Repite los controles locales y prepara un lugar de QA independiente. Este proceso renueva el identificador de la copia en `build/studio-test.rbxlx`. Termina cualquier sesión anterior antes de repetirlo. Conserva las fichas manuales.

El informe en `build/release.json` separa la verificación del proyecto actual y la de una plantilla limpia. La segunda se crea en una carpeta temporal y recibe solo las herramientas de desarrollo ya verificadas. La prueba prepara encargos sin red para los cuatro clientes y vuelve a crear otro proyecto para detectar estado heredado. El comando no publica nada. Ante un fallo se retira el informe anterior.

La [guía del panel](panel-visual.md) incluye la creación de escenarios, el panel visual y el recorrido de prueba de la plantilla. La biblioteca compartida permanece fuera del proyecto. Los modelos de terceros requieren revisión antes de usarse.

## Elegir la herramienta

| Objetivo | Comando desde la raíz |
| --- | --- |
| Consultar los símbolos de Luau | `python harness.py index Spawn` |
| Encontrar guías locales | `python harness.py skills --query "Crear un puente en Blender" --offline --context` |
| Listar las tareas del plan aplicado | `python harness.py status` |
| Revisar cuotas sin iniciar agentes | `python harness.py team quota` |
| Comprobar la cobertura del plan | `python harness.py plan check` |
| Crear un mapa inicial | `python harness.py scene create "Mapa"` |
| Ver el tablero sin compilador | `python harness.py panel --json` |
| Abrir el monitor de terminal con rustc | `python harness.py panel` |
| Generar la referencia técnica | `python harness.py reference` |
| Detectar cambios desde la generación | `python harness.py reference --check` |

Consulta la [referencia automática](referencia.md), el [flujo de revisión de guías](skills.md) y la [recuperación de sesiones](team-recovery.md). La consulta de sugerencias públicas se realiza al seleccionar guías salvo que se indique `--offline` o `RBX_SKILLS_OFFLINE=1`.

## Validación antes de usar con jugadores

- Prueba [la copia local con dos clientes](studio-test.md) en Studio. Reporta fallos del HUD, entrada táctil, tiempos, uso de memoria y aislamiento de jugadores. Revisa las capturas con una cámara y una resolución reproducibles. Comprueba en Studio los criterios del plan que requieran observar la partida.
- Confirma la conexión con el servidor [MCP de Studio](studio-mcp.md) en la máquina donde está abierto el editor. Las pruebas incluidas usan un servidor de protocolo simulado y no acreditan compatibilidad con una instalación específica.
- Para el flujo de equipo, revisa las cuotas reales y la política de facturación del cliente. Los simuladores no consumen cuota. Los lanzamientos voluntarios en Herdr sí pueden consumirla.

La versión identifica la plantilla. Antes de publicar un juego, revisa sus propios criterios de aceptación y las pruebas realizadas. El flujo de GitHub Actions es manual. El código y los ejemplos pueden usarse localmente sin contratar otra suscripción.
