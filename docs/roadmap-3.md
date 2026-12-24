# Desarrollo supervisado en Roblox

## 2.2.0 · Instalación por plataforma

En Windows x64 abre CMD o PowerShell en la raíz. Usa Python 3.10 o superior y Git para clonar el proyecto. Ejecuta los pasos que correspondan a tu equipo.

~~~powershell
.\Roblox.cmd doctor --profile base
.\Roblox.cmd install
.\Roblox.cmd doctor --profile studio
.\Roblox.cmd doctor --profile team --json
~~~

El doble clic muestra el diagnóstico. La instalación explícita descarga y verifica Rojo, Lune, Selene, StyLua, Luau LSP y los tipos. Termina con una compilación y pruebas. En Linux y macOS usa python3 harness.py con setup, doctor y verify. Ejecuta setup en cada juego nuevo. Las cachés de .rbx se separan por sistema y arquitectura. Se recuperan archivos antiguos únicamente si coincide el SHA-256. El soporte automático de descargas se limita a x64.

Un código 1 de doctor indica que falta un requisito del perfil. El perfil base comprueba herramientas, studio añade el editor y el puente MCP, team añade Git con historial, ambos clientes para revisión independiente y disco. all combina los tres. La presencia de un programa no acredita una sesión o su cuota. Los agentes y Studio no se inician al diagnosticar. El coordinador Bash con Herdr sigue disponible en Linux y WSL2. El flujo nativo usa Python y ejecutables del sistema.

Para probar el juego abre build/game.rbxlx en Studio y pulsa Jugar. Para automatizar una copia aislada consulta [pruebas de Studio](studio-test.md). La comprobación remota en Windows y Linux requiere lanzar manualmente el flujo de GitHub Actions. Puede consumir minutos.

## 2.3.0 · Presupuesto completo de encargos

Usa `python harness.py brief RBX-001 --role spec --agent codex --offline`. Se reserva primero espacio para requisitos, procedimientos y guías obligatorias. Si no caben, divide la tarea o ajusta --budget. Los tokens son estimados. El texto adicional del cliente, el historial de la conversación y los archivos que el agente abra después no están incluidos. [Detalles](skills.md).

## 2.4.0 · Impacto de cambios

Usa `python harness.py impact src/shared/Spawn.luau`. El mapa recorre dependencias y consumidores de require por rutas relativas y referencias directas de Rojo. Los ciclos terminan al visitar cada módulo una vez. Ante importaciones dinámicas, ambigüedad o archivos nuevos se considera todo el árbol. El índice compara contenido. La memoria de resúmenes omite módulos de src sin relación estática cuando hay un alcance conocido. Declara entradas adicionales para enlaces indirectos por eventos, atributos o recursos. El mapa es una ayuda para decidir qué leer y probar primero. La verificación final sigue siendo completa.

## 2.5.0 · Revisiones seguras de diseño

Ejecuta `python harness.py plan diff propuesta.json --json` y revisa el impacto. Una revisión con tareas afectadas ya revisadas requiere la huella de la vista previa. Los cambios no relacionados se conservan. Consulta los límites de las comprobaciones de coherencia en [plan de juego](gameplan.md).

## 2.6.0 · Primera comprobación local

Antes de pedir cambios a un cliente ejecuta `python harness.py preflight --json`. Usa el ID de la tarea para acotar el análisis. El formato solo se corrige con --format sobre una tarea aprobada y con archivos existentes. El informe indica si el fallo proviene del entorno, la configuración o el código. La prueba rápida no sustituye a verify.

## 2.7.0 · Cola nativa

Usa `python harness.py queue show` para ver tareas, recursos y reservas. Con `queue prepare --agent codex` se valida la siguiente tarea y se prepara su texto sin llamar al proveedor. El orden respeta prioridad, dependencias, aprobaciones y conflictos de rutas. Por defecto hay una sola tarea activa y se exigen 2 GiB disponibles de memoria cuando se puede medir, más 2304 MiB de disco. Consulta [comprobación previa](preflight.md).

Una ronda interrumpida conserva la reserva en .agent-team/native. Después de comprobar que el proceso se detuvo y revisar su copia local, usa `queue recover ID --ticket REFERENCIA`. Si se perdió el recibo durante un envío se considera comprometido todo el presupuesto de esa tarea. No se reutiliza la misma reserva ni se llama automáticamente de nuevo. La revisión de límites y la vigencia de cada suscripción se comprueban antes del envío. Un ejecutable visible en PATH por sí mismo no da permiso de uso. En Windows se requieren clientes .exe nativos para los envíos.

## 2.8.0 · Aceptación del juego

Con `python harness.py delivery matrix` puedes ver qué prueba respalda cada criterio. `delivery sheet` prepara la hoja manual y `delivery check` requiere pruebas vigentes, aprobación y el resultado de Studio. Consulta [los controles de entrega](delivery.md). El harness nunca publica en Roblox.

## 2.9.0 · Evaluación del consumo

Ejecuta `python harness.py metrics benchmark --budgets 800 460 --json`. El ensayo comprueba encargos de tres géneros y cinco fallos inyectados. Con [metrics report y compare](metrics.md) puedes comparar recibos de uso real incluyendo reintentos. No se acredita ahorro si faltan pruebas o mediciones.

## 3.0.0 · Piloto supervisado

Consulta [instalación y uso del piloto](autopilot.md). La vista previa y la preparación de encargos para los cuatro clientes son locales. Solo con autorización explícita se envían módulos de cálculo a dos agentes distintos, se prueban en un worktree y se integran sus commits locales. Los casos de Studio siempre requieren observaciones reales. Con `python scripts/test-autopilot.py` puedes probar la integración en un repositorio desechable sin usar tus cuentas.
