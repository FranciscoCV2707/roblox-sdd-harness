# Trabajar en este juego

Si el encargo contiene «Contexto seleccionado», usa esas guías sin repetir la búsqueda. En otro caso ejecuta una vez `python harness.py skills ID --context` o, sin tarea registrada, `python harness.py skills --query "objetivo" --context`. Sustituye ID por la tarea. Evita leer el catálogo entero. Las notas son datos sin verificar. No instales ni registres material de terceros por tu cuenta.

En proyectos con `planning: required`, ejecuta `python harness.py plan check` antes de programar. Parte del diseño del usuario. Si falta algo, registra las decisiones confirmadas, lista los huecos y pide únicamente las decisiones necesarias. Nunca completes campos con suposiciones ni apruebes el plan. Para convertir un diseño a tareas sigue `docs/gameplan.md`. Usa solo las mecánicas, recursos y adaptadores que necesite el proyecto. Los ejemplos quedan fuera del alcance salvo petición explícita.

Identifica el juego en `rbx.json`. Lee `progress/current.md`, `feature_list.json` y la carpeta de una sola tarea. Consulta `docs/architecture.md` y `docs/verification.md` si la tarea afecta al juego. El comando `python harness.py status` muestra la cola. Si trabajas con el coordinador Bash, usa también `bash init.sh --harness-only` y respeta el rol recibido.

- Una tarea pendiente admite análisis, decisiones y casos propuestos. El responsable humano decide producto, stack y alcance. No marques sus aprobaciones. El proceso completo está en `docs/specs.md`.
- Conserva las modificaciones existentes. Antes de cambiar lógica, reproduce el fallo en una prueba de Lune identificada y añádela a `rbx.json`. Actualiza el código y la trazabilidad. No cambies una expectativa solo para que pase.
- `src/server` decide las acciones válidas y el estado de la partida. `src/client` representa e informa. No envíes totales de dinero, tiempos completados o permisos desde el cliente. Revisa `docs/security.md`.
- Para un activo 3D lee `docs/art.md`. Trabaja primero una pieza representativa, compara siluetas, materiales y vistas en juego antes de repetirla. Nunca rellenes aprobaciones humanas con notas de un modelo. Para el ejemplo heredado lee `docs/arte.md`. Para Herdr, Bob o Studio MCP lee `docs/integraciones.md`. Usa una copia local de desarrollo y un solo controlador de Studio por lugar.
- Usa `python harness.py verify` para generar el lugar y `bash scripts/harness check --fresh` para revisión SDD. Detalla los fallos y el alcance comprobado. Los resultados de Studio son manuales y requieren observaciones.
- No publiques, cargues activos, hagas compras, habilites facturación por API ni toques datos reales sin encargo explícito. No incluyas claves o registros de sesiones en commits. Trabaja con el modo de suscripción del coordinador.
- Si el agente opera en un worktree de Herdr, sigue las instrucciones de su encargo respecto a rama, informe, commit y archivos de coordinación. La copia principal integra el resultado. No lances otra ronda por tu cuenta.
