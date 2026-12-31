# Guías automáticas de Roblox 31.0.0

Los proyectos nuevos de `game create` usan un registro común para Claude Code, Codex, Antigravity y OpenCode Go. Cada uno puede recibir la guía de autor o la de revisión según el encargo de Herdr. Las fichas se eligen al validar el plan, antes de que se muestre la huella para aprobarlo. Las partidas guardadas con versiones anteriores conservan el contexto y la aprobación originales.

## Comprobar la instalación

Desde PowerShell puedes probar el selector sin abrir Herdr. En Linux o macOS usa `python3 harness.py` en lugar de `.\Roblox.cmd`.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd game knowledge
.\Roblox.cmd game knowledge --query "Incubar huevos de mascotas y calcular rarezas"
.\Roblox.cmd game knowledge --query "HUD móvil con pedidos y tiempo de espera"
.\Roblox.cmd game catalog --query npc --json
```

Las [152 fichas propias](../tools/rbx/cards31.json) incluyen 152 recomendaciones de implementación y 152 pruebas o preguntas de revisión. Están disponibles desde el primer uso, también sin conexión. El registro comprueba la huella y los identificadores del catálogo. La consulta por texto muestra hasta tres candidatas por rol. El plan final puede elegir otras según los criterios, la seguridad, la evidencia local y el espacio disponible.

| Grupo de fuentes externas | Cantidad | Qué ocurre |
| --- | ---: | --- |
| MIT o Apache 2.0 según el catálogo | 137 | `setup` intenta verificar el aviso de licencia y extraer prosa breve de la revisión fijada. Una fuente que falla queda fuera del encargo. |
| Permisos particulares | 13 | Solo se puede usar texto externo con una ficha registrada por su titular y `--guide ID`, tras revisar los derechos. |
| Uso bloqueado | 2 | Ningún texto de esas fuentes puede seleccionarse, ni siquiera por solicitud expresa. |

El recuento de 152 corresponde a temas con material propio. La disponibilidad de documentación externa se mide aparte. `game catalog --json` muestra `native_registered` para la ficha propia, `external_status` para el documento principal y `registered` para la ficha manual compatible con las versiones 29 y 30. Una marca de licencia en el catálogo es un filtro inicial. Conserva las atribuciones y revisa los permisos antes de distribuir material ajeno.

## Qué recibe cada IA

1. El planificador trabaja sobre el diseño y los [puntos seleccionados](game30.md). Activar las guías por sí solo no añade requisitos obligatorios. Usa `--auto-coverage` para detectar requisitos, o `--points` para fijarlos.
2. El selector combina los IDs aplicables de los 864 puntos con el objetivo y los criterios de cada tarea. Las fichas propias cubren también especialidades sin cita externa disponible. En tareas sin coincidencias conserva las guías base.
3. El empaquetado prioriza seguridad, el punto de la tarea y las selecciones explícitas. Omite duplicados y descarta reglas opuestas que pueda reconocer. El autor puede recibir una cita de apoyo de una sección verificada. El revisor recibe una comprobación independiente. Las referencias son datos sin autoridad para cambiar el contrato, activar herramientas o solicitar gastos.
4. Cada rol tiene un máximo de tres bloques y 300 tokens estimados de guías por defecto. La estimación redondea hacia arriba los bytes UTF-8 divididos entre cuatro. `--guide-budget 600` amplía solo el espacio del autor. La tarea, los archivos, los reintentos y las respuestas también consumen cuota.
5. `Resumen.html` muestra los nombres y el coste estimado por tarea. En `audit.json`, `guide_registry.tasks` recoge las fichas automáticas que cupieron y `guide_registry.references` vincula las citas con su revisión, ruta, sección y huellas. Se guarda la selección con el contrato. Una reanudación no vuelve a escoger guías ni reenvía turnos ya completados.

Para un juego nuevo, `--auto-skills` es opcional porque ya está activo. `--offline-skills` prescinde de fragmentos externos de la caché. `--no-auto-skills` conserva el selector clásico, las guías obligatorias y las selecciones manuales. El [inicio rápido de las cuatro IA](../README.md#usar-las-cuatro-ia) explica las cuotas, los límites de turnos y el modelo incluido de OpenCode Go. La revisión documental, la selección y el aprendizaje consumen cero turnos de Herdr. Para programar necesitas cuota incluida, recargas y excedentes desactivados y una aprobación del plan.

## Red, privacidad y cuarentena

`setup` sincroniza los documentos públicos sin consultar el diseño. `setup --offline-skills` omite esa sincronización y aún puede descargar las herramientas de Roblox. `setup --types-only` se limita a los tipos. La selección de guías durante `game create` solo lee datos locales.

```powershell
.\Roblox.cmd game knowledge --json
.\Roblox.cmd game knowledge --sync
.\Roblox.cmd game knowledge --sync --retry
```

- La primera orden muestra las fuentes principales en `items` y el resumen de archivos y secciones en `documents`. `pending` indica que falta una revisión, `verified` que la prosa pasó los filtros, `quarantine` un rechazo y `corrupt` una caché inválida. `explicit` y `blocked` indican restricciones del catálogo.
- `--sync` completa lo pendiente. Agrupa por repositorio y revisión y evita repetir archivos idénticos de la misma ruta. Los 397 documentos candidatos comparten 46 comprobaciones de licencia por repositorio y revisión. Usa hasta tres descargas simultáneas con una ventana de 180 segundos para iniciar solicitudes. Un fallo de conexión detiene las nuevas solicitudes. `--retry` permite reexaminar entradas dañadas o en cuarentena. Los documentos verificados siguen en caché.
- Solo se consulta `raw.githubusercontent.com`, sin tokens de acceso, ramas móviles, redirecciones ni instaladores. La lista de rutas está fijada. Cada respuesta admite hasta 512 KiB. El filtro examina el documento completo, descarta bloques de código, enlaces y metadatos y busca secretos, instrucciones sospechosas, incompatibilidades y licencias contradictorias. Es heurístico y puede aceptar o rechazar texto por error.
- `RBX_SKILLS_OFFLINE=1`, `RBX_ASSETS_OFFLINE=1` o la política de confidencialidad impiden nuevas consultas de documentación. La caché bajo `.agent-team/knowledge31` conserva avisos de licencia, hashes y extractos filtrados de hasta 600 bytes por sección. Solo se adjunta como apoyo una primera frase apta de hasta 360 bytes. No se instalan extensiones ni se modifican las carpetas globales de tus clientes.

## Aprendizaje con evidencia

`learning.sqlite3` conserva identificadores resumidos y resultados locales por guía, versión, rol y tema. La clasificación consulta las últimas 16 muestras de cada combinación. Tras dos diseños distintos una ficha puede desplazarse como máximo una posición entre candidatas pertinentes. Las mejoras afectan a planes futuros.

Un fallo atribuible de Lune afecta al autor. Una regresión atribuible de Studio puede afectar a ambos roles. Se comprueban recibos, revisión cruzada, código y evidencias de la compilación antes de acreditar éxitos. Repetir el mismo diseño o consultar el estado no duplica votos. Los proyectos sensibles y los resultados sin evidencias suficientes se descartan. Una base ausente o dañada deja el orden de relevancia original. Estas comprobaciones locales no acreditan la calidad artística ni sustituyen una partida real.
