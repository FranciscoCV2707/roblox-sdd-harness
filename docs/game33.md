# Sesiones cortas con cuatro IA

Para empezar un juego nuevo usa [el inicio rápido](../README.md#usar-las-cuatro-ia). Si tu juego tiene un tablero con `game.plan.json`, consulta [kits por etapa](kit33.md). Trabaja desde la misma copia del proyecto para conservar los recibos.

## Cómo se reparte el trabajo

Al crear un proyecto nuevo el planificador recibe instrucciones para separar contratos comunes, autores y consumidores. El coordinador de `game create` solo inicia tareas con dependencias satisfechas. Herdr abre hasta cuatro clientes con carpetas aisladas. El orden depende de los recibos, la cuota declarada, el presupuesto acumulado y la especialidad. El cliente que escribe el código queda excluido de la revisión de esa tarea. La espera de una respuesta permite procesar las demás. Una revisión aprobada libera sus dependencias. Lune prueba en directorios temporales y el coordinador guarda las ramas y los puntos de recuperación en serie.

El máximo predeterminado de cuatro plazas para Claude Code, Codex, Antigravity y OpenCode Go requiere capacidad, sesión y cuota. Para OpenCode indica al crear el proyecto el modelo incluido con prefijo `opencode-go/`. Si solo hay una tarea disponible, enviar la misma solicitud a cuatro autores consumiría cuota innecesaria. Las tareas antiguas conservan su protocolo original para que reanudarlas no invalide sus recibos. La cola mixta se activa en juegos nuevos de la versión 33.

El perfil de energía de `game` y `kit work` se adapta automáticamente si no elegiste uno. `--power eco` limita la carga. Configurar `--workers 4` fija el máximo. Los perfiles y los recursos disponibles pueden reducirlo. Las reservas se coordinan dentro del mismo proyecto. Evita dos coordinadores sobre las mismas cuentas en distintas copias.

## Poner un límite y volver al mismo juego

Una vez aprobado el plan, después de verificar las cuotas incluidas y desactivar excedentes, prueba una sesión corta. Ejecuta la segunda línea en otra terminal.

```powershell
.\Roblox.cmd game resume mi-juego --minutes 45 --idle-minutes 10 --included --no-overage --no-extra-cost
.\Roblox.cmd game monitor mi-juego
```

- `--minutes N` fija un máximo de 1 a 1440 minutos para iniciar trabajo. `--continuous` permite hasta 24 horas. Ambos respetan permisos, turnos, inactividad, disponibilidad y paradas por fallos.
- `--window 20:00-23:00` restringe el horario local. Admite paso por medianoche. Fuera del horario guarda el estado pendiente y sale. No espera encendido hasta la siguiente ventana.
- `--idle-minutes N` limita la espera sin cambios en los recibos. El valor inicial es 15. `--wait N` limita la espera en segundos y `--poll` realiza una pasada. Un proceso ya iniciado puede terminar más tarde. No se interrumpe una escritura, una compilación ni un cliente por agotar tiempo.
- `--hibernate` es opcional para Windows y Linux con hibernación configurada. Afecta a todo el equipo. Solo se solicita si se alcanza el límite temporal después de trabajar, sin `--studio-qa` y sin paneles pendientes detectados en los juegos y kits de esta copia. Guarda antes tu trabajo en otros programas. No se comprueban otras copias ni aplicaciones. No apaga el equipo, instala tareas ni lo despierta por sí solo.

Para retomar al encender la PC, inicia la misma sesión de Herdr y comprueba las cuotas. Puedes configurar tu programador local para ejecutar desde el proyecto el siguiente comando, sustituyendo `HUELLA` por los 64 caracteres del plan aprobado. Configura la tarea solo si autorizas estas ejecuciones durante el horario indicado.

```powershell
.\Roblox.cmd game resume mi-juego --expected-approval HUELLA --window 18:00-22:00 --minutes 45 --included --no-overage --no-extra-cost
```

Si la huella cambió, se detiene. Una declaración vencida no se renueva automáticamente. Las reservas de envío, incluso tras una interrupción, conservan sus límites. Si un panel quedó en estado incierto inspecciona Herdr antes de actuar. Preserva `.agent-team` y los temporales de los clientes. El equipo apagado no ejecuta tareas locales.

## Leer los resultados

`game monitor` toma el último estado guardado y los recibos disponibles sin reservar clientes. `game status` verifica el contrato, las evidencias y las huellas cuando la sesión está libre. Consulta el resumen en `.agent-team/games/mi-juego/Resumen.html` y el detalle en `audit.json`.

- `queue` resume tareas disponibles, propuestas en revisión y bloqueos por dependencias o pausas. El mínimo teórico de turnos se calcula antes de descontar recibos activos.
- `timing` presenta reservas terminadas, pico de encargos simultáneos observados, bytes de instrucciones y tiempos por cliente. Las duraciones abarcan desde la reserva hasta la lectura de la respuesta. Pueden incluir tiempo con el coordinador apagado. No miden tokens facturados. Las últimas cinco sesiones distinguen espera de Herdr, Lune, compilación y verificación. Los contadores de CPU, memoria y E/S dependen del sistema y del proceso observado.
- La estimación de programación usa el tiempo acumulado de Herdr y Lune por tarea revisada a partir de dos tareas. Omite la verificación final. La complejidad, los bloqueos y la cuota pueden cambiarla mucho. Se oculta sin una base suficiente o si se ha recortado el historial.
- `media_cache` distingue los grupos producidos, reutilizados y validados localmente. Consulta [qué invalida la caché](cache33.md).

Los análisis de kits, la consulta de recibos y las [pruebas rápidas](tests33.md) funcionan sin llamadas a modelos de IA. Al habilitar los clientes se consume cuota incluida. Los topes limitan solicitudes. El harness no verifica la factura ni cambia ajustes de tus proveedores.
