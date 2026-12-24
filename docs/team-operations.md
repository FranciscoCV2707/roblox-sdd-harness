# Operación del equipo y presupuesto

Al instalar o actualizar, consulta primero `bash scripts/harness team quota`.
El [modo de suscripción](providers.md#antes-de-lanzar-el-equipo) pausa los
lanzamientos si falta una declaración vigente del titular. La medición se
activa para las rondas nuevas. Se conserva la suite completa.

El coordinador ajusta las plazas para nuevos trabajos según la RAM disponible
sobre el mínimo y la carga media del último minuto. Por defecto en suscripción
reserva 512 MiB por plaza y limita el equipo a una plaza si la carga alcanza el 90 %
del número de procesadores disponibles. Este indicador incluye procesos en
espera. Ajusta `TEAM_RAM_PER_AGENT_MIB` y `TEAM_LOAD_CEILING_PERCENT` en
`init.config.sh` o usa 0 para desactivar cada ajuste. Se mantienen los mínimos
de RAM y disco y se dejan terminar los trabajos activos. Consulta el límite
actual con `bash scripts/harness team resources`.

El informe distingue el límite total, las plazas ocupadas y las libres.
Las reanudaciones, los relevos y los reinicios comprueban el mismo límite
antes de reservar una ronda. Una tarea detenida deja libre su plaza salvo
que tenga un lanzamiento sin confirmar. El cambio de rol de una tarea
ocupa una sola plaza.

Si falta memoria para la primera reserva, quedan cero plazas nuevas. Por
ejemplo, con un mínimo de 1024 MiB y una reserva de 512 MiB hacen falta
1536 MiB disponibles. `team run` devuelve **3** si queda trabajo aprobado
sin iniciar por falta de memoria o espacio. El resumen indica el motivo de
cada espera. Las tareas pendientes de especificación o aprobación no ocupan
plazas y por sí solas no causan ese código. Un 0 indica que la cola ejecutable
terminó. Comprueba también el estado de las especificaciones antes de entregar.

## Cuotas del equipo en Linux

Si necesitas límites conjuntos, habilita una o más de estas opciones.

```bash
TEAM_CPU_PERCENT=150
TEAM_MEMORY_MIB=4096
TEAM_TASKS_MAX=256
```

En este ejemplo, el conjunto dispone de hasta un núcleo y medio de tiempo
de CPU, 4096 MiB de memoria y 256 tareas, incluidos los hilos. Ajusta los
valores al proyecto. Una cuota demasiado baja puede interrumpir procesos.
Los mínimos de memoria y disco libre y los límites por proceso se siguen
comprobando. Consulta [los controles individuales](verification.md).

Se requiere Linux con cgroup v2, systemd de usuario, `systemd-run`, `systemctl`
y `busctl`. Inicia el equipo fuera de una sesión externa de Herdr. Se crea un
grupo temporal por directorio de proyecto y se verifican los límites efectivos
en `cpu.max`, `memory.max` y `pids.max` cuando se solicitan. Un proceso posterior
vuelve al grupo activo. Si no puede hacerlo, se detiene. Cierra la sesión
propia antes de cambiar cuotas. El grupo incluye al coordinador, el servidor
que inicia y sus descendientes que permanecen en el grupo. No cubre servicios
remotos, procesos independientes ni otras máquinas.

## Continuar tras un corte

Si repetiste `bash scripts/agent-team review a codex` mientras Codex seguía
revisando la misma versión de `a`, el coordinador muestra el panel y la ronda
actuales. Conserva la reserva incluso cuando el cliente espera una respuesta.
Si no puede confirmar la copia, la sesión o el panel, consulta
`bash scripts/agent-team status` y comprueba la actividad en Herdr antes
de reintentar. Una pausa deliberada se reanuda con `start`.

Si pides `bash scripts/harness team stop a` durante las pruebas de
integración, espera la confirmación. La prueba en curso puede terminar.
Una vez confirmada la pausa, el equipo conserva la copia y las reservas
existentes. Tanto el cierre manual como `team run` quedan detenidos para
esa tarea, incluso si la prueba falla. `team start a` reanuda explícitamente
el rol detenido y puede reservar otro turno.

Cuando el coordinador ya ha registrado el inicio de la entrega, `stop`
avisa de que no pudo confirmar la pausa. Revisa el historial de Git y
`team status` antes de intervenir. Si falla el cierre del espacio de Herdr,
comprueba su ruta y repite `stop` para completar la pausa solicitada.

Antes de repetir una corrección, consulta `bash scripts/harness team status`.
Si la misma ronda sigue trabajando sobre la misma versión, `team fix`
muestra el panel existente y conserva su reserva. Ante un cambio de versión
o una respuesta incierta, comprueba la copia y el panel antes de continuar.

Si el autor de una especificación se bloquea, resuelve el motivo de
`.agent-team/bloqueo.md` en su copia, retira ese aviso al resolverlo y usa
`bash scripts/harness team specs <tarea>` para seguir con el borrador.
`team fix` no cambia la fase de especificación. Para implementar, el archivo
`requirements.md` aprobado y guardado en Git debe coincidir en ambas copias.

El revisor escribe una sola línea `Veredicto: APROBADO` o
`Veredicto: RECHAZADO` en la cabecera del informe, antes del análisis.
Se admiten el título `# review: <tarea>`, la fecha y las negritas.
El coordinador ignora los ejemplos de código sangrados o delimitados,
también dentro de citas y listas, y los comentarios HTML. Otro campo de
veredicto en el cuerpo, incluso en una lista numerada o una casilla de
tareas, detiene la entrega. El texto `<!--` dentro de código en línea
no abre un comentario. Un comando entre tres acentos graves en la misma
línea tampoco oculta lo que sigue. Los ejemplos de una cita o de un
elemento de lista terminan al salir de ese contenedor. Una línea vacía
puede seguir dentro del ejemplo si el texto posterior conserva la sangría.
Un comentario sin cerrar requiere aclaración.
Si el revisor aclara el informe en su copia, puede volver a intentarse el
cierre con la misma ronda. Pedir otro turno con `team review` consume una reserva.

Tanto `team integrate <tarea> --strict` como `team run` consultan el commit
base antes de preparar el cierre. La tarea debe conservar su nombre e
identificador, seguir en `spec_ready` en la base y tener todas sus dependencias
en `done`. El estado `in_progress` del agente pertenece a su propia copia.
Si la tarea volvió a `pending`, confirma con el equipo que deba reanudarse.
Si falta una dependencia, el aviso indica cuál. Una vez resuelta en la base,
repite la integración con la revisión vigente. Conserva la copia del agente.

El coordinador también verifica la identidad, el estado y las dependencias
antes de reservar una implementación, revisión, corrección o reanudación.
Los borradores de `team specs` siguen su propio flujo.

Antes de probar el candidato, el coordinador comprueba el índice de la
copia principal. Si hay cambios preparados, revísalos con
`git diff --cached --name-only`. Guárdalos en su propio commit o retira
del índice únicamente los que decidas conservar sin preparar. El equipo
no ejecuta `reset` sobre tu rama.

Para entregar código, el coordinador prepara un commit de fusión con el
árbol exacto que pasó las pruebas. Git comprueba la base esperada y bloquea
la referencia mientras el coordinador actualiza la copia de trabajo y el
índice. Se necesita Python 3 y una versión de Git con `git hook run` y
transacciones de `git update-ref --stdin`. Si aparece una nueva reserva
del índice o cambia la rama, la entrega se detiene. Si se interrumpe la
publicación y el resultado es incierto, revisa `git status`, `git log`
y `.agent-team/merge.log` antes de continuar.

Si la base avanza durante las pruebas, el coordinador deshace el cierre
que preparó en la copia cuando puede identificarlo y sigue intacto.
Repite `team integrate <tarea> --strict` o, en modo automático, `team run`
para probar de nuevo el conjunto con la base actual.
Si hubo cambios manuales o hay dudas sobre el commit,
inspecciona `git status`, `git diff` y `git log` en la copia conservada.
Si el aviso identifica una colisión de rutas, revisa y respalda el archivo
local antes de apartarlo. Vuelve a integrar para probar el conjunto otra vez
con las mismas reservas.

La revisión queda vinculada a la versión completa de `requirements.md`,
incluida la aprobación humana. Si los requisitos cambian, guarda la nueva
aprobación en Git y sincroniza el archivo en la copia del agente cuando
su panel esté inactivo. Comprueba el diff de la copia. Si solo cambiaron
los requisitos y el informe desde que comenzó la revisión, pide otra con
`bash scripts/harness team review <tarea>`. El coordinador vuelve a validar
ambas copias antes del cierre y de integrar.

Tras una aprobación, `team fix` abre manualmente otra ronda de implementación.
Consume una reserva y exige otra revisión. La reapertura queda en el registro
de eventos y conserva el historial del autor anterior sin atribuirle un rechazo.

Vuelve a ejecutar `bash scripts/agent-team run`. Si se estaban preparando
especificaciones, repite `bash scripts/agent-team specs --all` o la selección
original. No se instala ningún servicio de arranque al iniciar el sistema.

- El coordinador consulta las copias, los informes y las ramas existentes.
  Si el agente sigue trabajando, espera. Si se perdió el servidor y la copia
  conserva su identidad y el commit inicial sin cambios, puede relevar al
  agente usando el mismo límite de rondas. En suscripción puede reiniciar
  al mismo implementador y reservar al otro cliente para la revisión.
  También puede reiniciar al revisor original si sigue siendo independiente
  de todos los autores. Se vuelven a comprobar el equipo autorizado, las
  plazas, la cuota y el presupuesto. El reinicio consume una ronda.
  El coordinador repite la consulta de espacios tras un error de conexión.
  Antes de sustituir un servidor propio comprueba el PID registrado en
  `.agent-team/server-pid` y si aún responde el espacio anterior. Solo
  publica otra identidad de sesión cuando Herdr vuelve a responder.
  Si el servidor sigue activo, falta el registro de una sesión antigua o
  quedan cambios sin acreditar, se conserva el turno. Comprueba el panel
  y el proceso antes de intervenir. Evita borrar los registros a mano.
  Un trabajo detenido por el usuario queda detenido.
- Los identificadores de Herdr solo son válidos en la sesión que los emitió.
  Si `stop` encuentra una tarea de otra sesión, la pausa localmente y avisa
  de que no pudo confirmar el cierre anterior. Cuando Herdr informa la ruta,
  debe corresponder a la copia esperada. Si la generación cambió, `cleanup`
  conserva la copia para revisión incluso si su espacio figuraba como cerrado.
- Si la integración quedó confirmada en la rama base, el coordinador recupera
  el cierre sin repetir el merge ni duplicar su entrada en el historial.
  Si no puede comprobar el estado, conserva la copia. Revisa el mensaje,
  `git status`, `git worktree list` y el historial de ambas ramas.
- El equipo serializa las ejecuciones que asignan trabajo. En sistemas sin
  `flock`, conserva el PID del titular y evita reclamar un bloqueo ambiguo.
  El bloqueo protege a los coordinadores que usan este mecanismo. Evita
  modificar manualmente las mismas copias durante la integración.

### Panel y recuperación

`bash scripts/harness status --json` proporciona el esquema 1 con los recuentos
de features, las tareas, las copias retenidas, los recursos, las cuotas locales
y los recibos ya incorporados. `bash scripts/harness watch` muestra un resumen.
La consulta no abre clientes ni actualiza las ventanas. La cuota declarada y
el porcentaje observado son datos separados. Una ventana ausente o caducada
no confirma saldo. `resources.can_start` solo refleja la capacidad local.
En una pausa, `resources.pause_reason` distingue `memory`, `disk`,
`concurrency` y `unavailable`. La autorización, los revisores y el presupuesto se evalúan al lanzar.

Si aparece `unconfirmed`, ejecuta `bash scripts/harness team reconcile <feature>`.
Comprueba la rama, la identidad de Git, la sesión, el espacio de trabajo y el
panel. La orden puede confirmar un turno existente. Nunca reenvía el encargo.
Cuando falta evidencia conserva el estado pendiente y la reserva.

Si se reduce el número de plazas, el coordinador puede terminar una tarea ya
admitida cuando los otros paneles están confirmados como inactivos. Así se
pueden integrar dos revisiones aprobadas en serie. Una tarea nueva o reanudada
sigue teniendo que esperar su plaza. Una sesión dudosa sigue ocupando la suya.

Para automatizar el cierre usa `bash scripts/harness team integrate <feature> --strict`.
Si se envía una corrección y la tarea sigue abierta, devuelve 3. Una integración
puede requerir otra ronda de agente. Comprueba la tarea y el historial de Git
antes de reintentar tras un error de conciliación.

### Arranques y reservas pendientes

Si se agotan los recursos, la pausa solicitada con `stop` sigue vigente.
Para reanudar esa tarea usa `bash scripts/agent-team start <feature>`.
El coordinador confirma la ronda, su contador de correcciones y la huella
del fallo al acreditar el arranque. El estado compartido solo guarda la huella.
El detalle depurado se consulta en la copia del agente.

Antes de enviar un arranque, el coordinador puede reutilizar su reserva por
identificador. Vuelve a sumar el consumo actualizado y las reservas pendientes,
incluida una sola vez la del reintento, tanto para tokens como para dinero.
Si se supera un límite, mantiene la reserva sin enviar el trabajo.
Una vez enviado, al repetir la orden consulta el panel de la
misma sesión. Si no puede verificarlo, se detiene. Contrasta `launch_id`,
`pane` y `workspace` de `.agent-team/launch-<feature>` con Herdr y con la fila
de `.agent-team/usage/rounds.tsv` si hay medición. Conserva la reserva mientras
haya dudas. Una fecha UTC inválida bloquea la admisión incluso en registros
históricos. Corrige la fila indicada a partir del registro original.

### Inventario y vista previa de disco

```bash
bash scripts/harness team inventory
bash scripts/harness team cleanup --dry-run
```

Ambas órdenes leen el inventario sin cerrar sesiones ni retirar archivos.
Muestran las copias activas, pausadas o retenidas y el último motivo de
conservación registrado. Los tamaños se calculan en KiB con `du` en el
volumen de cada ruta. Son medidas puntuales. La ocupación máxima durante
una compilación y las cachés externas requieren medición adicional.

Cada copia nueva recibe una ejecución en `.agent-team/runs/run.*/`.
El registro incluye la tarea, la fecha, la ruta canónica de `output/`, el
propietario, el dispositivo y el inode. Las rondas de esa copia comparten
`HARNESS_RUN_DIR` durante la instalación, el trabajo y la integración.
Un adaptador puede dirigir allí resultados propios si la variable tiene
valor y el cliente tiene permiso para escribir. Las copias antiguas y los
comandos fuera del equipo pueden carecer de esta variable.

La vista indica si se cerró la copia y cuánto ocupan sus salidas. Los archivos
ignorados dentro de la copia siguen protegidos, cualquiera que sea su nombre.

### Salidas por adaptador

En un script de compilación que se ejecute desde la raíz de una copia activa,
elige solo las líneas de tu herramienta. Usa `set -e` para detener el script si
no se puede confirmar la identidad del directorio.

```bash
set -e
if [ -n "${HARNESS_RUN_DIR:-}" ]; then
  CARGO_TARGET_DIR="$(python3 -I lib/harness/artifacts.py --build-dir cargo)"
  export CARGO_TARGET_DIR

  build="$(python3 -I lib/harness/artifacts.py --build-dir cmake)"
  cmake -S . -B "$build"
  cmake --build "$build"

  VITEST_CACHE_DIR="$(python3 -I lib/harness/artifacts.py --build-dir vitest)"
  export VITEST_CACHE_DIR
fi
```

Para Vitest, el proyecto debe conectar `cacheDir` con
`process.env.VITEST_CACHE_DIR` en su configuración. Cada etiqueta identifica
una carpeta dentro de la ejecución. El adaptador crea la carpeta y comprueba
su identidad al volver a usarla. Rechaza carpetas preexistentes sin registro.

Consulta los KiB de cada adaptador con `bash scripts/harness team inventory`.
Mover salidas permite retirar una copia limpia, pero los datos siguen ocupando
espacio. Los directorios de compilación se conservan para revisión manual.
Solo los archivos registrados mediante `--store` pueden optar a la retirada
automática. `team artifacts` separa ambos grupos. Muestra los bytes que se
pueden retirar y, aparte, los bytes de compilación conservados por adaptador.
Una carpeta registrada con `--build-dir` no impide retirar los archivos
desechables de la misma ejecución. Una carpeta de adaptador sustituida, un
enlace o un archivo desconocido como `.env` impiden retirar el conjunto. Las
ejecuciones activas también se conservan.

En Linux, el adaptador marca sus carpetas con el atributo extendido
`user.harness.build`. Así detecta sustituciones aunque el sistema reutilice
el inodo. Si el volumen no admite esta marca o la carpeta es anterior a la
actualización, se conserva la ejecución para revisión manual.

`team inventory` mide cada carpeta por separado con `du`. En el total de
`team artifacts`, si varios nombres apuntan al mismo archivo, sus bloques se
atribuyen una sola vez al primer adaptador encontrado por orden de ejecución
y etiqueta. El espacio de compilación conservado no se suma al liberable.

### Supervisar recursos

Desde la copia principal, abre otra terminal y ejecuta
`bash scripts/harness team resources --watch 10`. Sin `--watch 10` se toma
una sola muestra. Ctrl+C cierra la vista. El comando lee la configuración
del proyecto, así que úsalo en proyectos de confianza.

La vista muestra memoria disponible, núcleos, tamaños de las copias y salidas,
y espacio libre por ruta. En Linux añade la carga del sistema. Si está activo
el grupo de systemd del equipo, también muestra su tiempo de CPU acumulado,
memoria actual y número de tareas. El muestreo con `du` puede ser costoso en
árboles grandes. Ajusta el intervalo en segundos.

En `init.config.sh`, define `TEAM_CACHE_DIRS` con una ruta existente por línea.
Por ejemplo, en una máquina que ya tiene ambas cachés:

```bash
TEAM_CACHE_DIRS="$HOME/.cache
/volumen/compilador"
```

El coordinador comprueba el espacio de las cachés, las copias activas, la
raíz y las salidas antes de admitir trabajo, incluso con la vista cerrada.
Una caché declarada que falte bloquea la admisión. Para ejecuciones con
`HARNESS_RUN_DIR` el supervisor comprueba el espacio libre al inicio, durante
el comando y al terminar. Vigila la instalación, las verificaciones de los
trabajadores y el candidato de integración. Incluye el directorio temporal
y las cachés configuradas. Si se cruza `MIN_FREE_DISK_MIB` o se supera un
tope, interrumpe el grupo del comando y devuelve 75. Espera a que dejen de
ejecutarse los miembros del grupo aunque el proceso principal termine antes.
Usa `/bin/ps` para comprobar el grupo y conserva el identificador del líder
hasta terminar las comprobaciones y el envío de señales. En integración esto
detiene la entrega sin enviar una ronda correctiva. Revisa el registro de
la copia y el espacio disponible antes de reintentar.

Si Cargo o pnpm fallan, un informe es inválido o se supera `TEST_REPORT_MAX_KIB`
en una etapa o al combinar el JUnit, el adaptador avisa al supervisor para
cancelar los procesos de prueba. Se conserva la primera
causa y se informa por separado de cualquier exceso de disco detectado al cerrar.
En modo compacto, la captura se ejecuta fuera del grupo cancelado y dispone
de hasta tres segundos para publicar el registro y su resumen. Con un registro
incompleto o un fallo del lanzador sin diagnóstico, revisa la ejecución antes
de pedir otra corrección. Para decidir si el fallo se repite se comparan
el nombre de la prueba y la causa disponible. El aviso genérico `ELIFECYCLE`
por sí solo requiere revisión humana. El filtro quita los colores ANSI al
analizar el texto y conserva la salida original en el registro local.
Las líneas `PASS`, los casos `PASSED` de pytest y los recuentos
de cero fallos pueden aparecer al final del resumen como contexto.
Por sí solos tampoco justifican gastar otra ronda.

| Opción en `init.config.sh` | Efecto |
|---|---|
| `TEAM_WORKTREE_LIMIT_MIB` | Tope de la copia completa, incluido su contenido inicial. Cero desactiva este tope. |
| `TEAM_OUTPUT_LIMIT_MIB` | Tope separado de las salidas de la ejecución. Cero lo desactiva. |
| `WORKTREE_GROWTH_MIB=auto` | Guarda el pico observado de copia y salidas. Reserva por plaza el máximo de las últimas 20 ejecuciones cerradas con medición más un 25 %, redondeado hacia arriba. Sin muestras aporta cero. |

Para una primera compilación grande conviene fijar un margen numérico.
La medición de tamaños recorre los archivos con `du` y puede tardar. El
supervisor espera aproximadamente un segundo entre comprobaciones. Se puede
rebasar un tope entre muestras. Quedan fuera los comandos independientes del
agente y los procesos que abandonen el grupo. Para límites estrictos usa cuotas
del sistema. El supervisor conserva los archivos incluso al interrumpir.

### Salidas desechables

Por defecto el equipo conserva los resultados. Para marcar una salida propia
como desechable, el adaptador puede enviarla directamente por entrada estándar.
Este ejemplo registra una lista de archivos versionados en una copia de trabajo.

```bash
if [ -n "${HARNESS_RUN_DIR:-}" ]; then
  set -o pipefail
  git ls-files | python3 -I lib/harness/artifacts.py --store lista
fi
```

Cada ejecución de `--store` crea un fichero exclusivo con sufijo aleatorio
y registra su identidad, tamaño y SHA-256. Úsalo solo para ficheros
reproducibles. Si se escriben directamente otras salidas en el directorio,
se conserva el conjunto entero. Se pueden comparar la vista previa y la
retirada con los mismos umbrales.

```bash
bash scripts/harness team artifacts --older-hours 168 --min-kib 1024
bash scripts/harness team artifacts --older-hours 168 --min-kib 1024 --apply
```

La edad se cuenta desde el cierre confirmado y el tamaño se aplica al
conjunto de ficheros de cada ejecución. Los totales muestran bloques
asignados. El espacio que devuelve el sistema puede variar por compresión,
instantáneas o bloques compartidos. Mide el volumen de nuevo con `resources`.
Quedan intactos la carpeta y sus metadatos de inventario.

Para incluir esta revisión en cada `team cleanup`, configura
`ARTIFACT_RETENTION_HOURS=168`. Con cero o sin definir está desactivada.
`cleanup --dry-run` sigue mostrando el inventario general. Usa `artifacts`
sin `--apply` para examinar la elegibilidad de los ficheros.

Se requiere Python 3 para registrar y consultar las salidas desechables.
La retirada requiere Linux, `lsof` y un volumen compatible con bloqueos
exclusivos de archivo mediante `F_SETLEASE`. Si no se puede verificar la
actividad, la identidad, los enlaces o el contenido, se conservan los
archivos. No se adoptan directorios por su nombre ni se limpian cachés.
No modifiques manualmente las salidas durante la operación.

## Pruebas por impacto solo durante el desarrollo

Define `IMPACT_TEST_CMD` como el comando que acepta una lista de rutas al final.
Por ejemplo, para Node.js con TAP plano y pruebas obligatorias, configura:

```bash
TEST_REPORT_FORMAT=tap
TEST_CMD='node --test --test-reporter=tap >"$HARNESS_TEST_REPORT"'
IMPACT_TEST_CMD='node --test --test-reporter=tap >"$HARNESS_TEST_REPORT"'
TEST_IMPACT_BASE=HEAD
```

Guarda en `docs/test-impact.tsv` una regla por línea. Separa el patrón y la
ruta a la prueba con un tabulador real. Incluye todas las dependencias
indirectas que deban probarse. Por ejemplo:

```text
src/orders/*	tests/orders.test.js
src/orders/*	tests/billing.test.js
src/billing/*	tests/billing.test.js
```

El equipo del proyecto mantiene este mapa. Conviene versionarlo y revisarlo
cuando cambien las dependencias. No se infiere un grafo automáticamente.
Con `HARNESS_DEVELOPMENT=1 bash init.sh` se combinan las pruebas de las reglas
que coinciden con los cambios desde la base común con `TEST_IMPACT_BASE`.
Con `HEAD` se consideran cambios locales, incluidos archivos nuevos sin ignorar.
Para incluir commits de una rama de trabajo, configura su rama base.

Si falta cobertura, no hay cambios, faltan pruebas o Git no puede calcular la
diferencia, se ejecuta la suite completa. También se conserva la suite completa
en Full, CI, los trabajadores del equipo y una verificación fresca. El resumen
parcial no sirve como evidencia de cierre. No exportes el modo de desarrollo
de forma permanente. Para la entrega usa `HARNESS_FRESH=1 bash init.sh`.

## Contexto de Roblox en Herdr

Antes de reservar cada ronda, la copia principal ejecuta una vez
`python3 harness.py skills <tarea> --context --role <rol> --agent <cliente>`.
La tarea es el nombre del tablero. Los roles son `spec` para redactar,
`implement` para implementar, `fix` para corregir o reabrir y `review`
para revisar. La selección se adjunta a `.agent-team/encargo.md` en
la copia del agente. No hace falta volver a buscar ni sincronizar todas las
guías. Para trabajar sin red, usa `RBX_SKILLS_OFFLINE=1` en la terminal del
coordinador. Si el selector detecta un fallo de integridad, detiene la
ronda antes de reservarla y conserva su diagnóstico.

Si otra ronda podría aprovechar un hallazgo, el agente puede dejar una nota
local de hasta 280 caracteres sin secretos. Por ejemplo, para un proyecto
con la tarea `hud-movil`, podría anotar una decisión de diseño con
`python3 harness.py handoff hud-movil --agent codex --note "Comprobar que el botón táctil deja visible el saldo"`.
Comprueba cada nota contra la especificación vigente. El revisor mantiene
su verificación independiente y las pruebas se ejecutan en fresco.

## Tokens y coste

La [guía de proveedores](providers.md) explica cómo elegir modelos, medir
consultas, conciliar cargos y habilitar OmniRoute o sccache.

La plantilla establece un presupuesto local de 100 000 tokens por tarea y
una reserva estimada de 10 000 por ronda, incluida la revisión. Estas cifras
iniciales permiten diez rondas sin recibos por tarea. Son ajustables en
`init.config.sh` o mediante las variables de entorno del coordinador.
El informe de `bash scripts/harness team report` separa reservas y consumo
medido. Si vienes de una versión con reservas a cero, concilia los recibos
pendientes antes de aplicar el límite a esas tareas. Revisa también las
reservas iniciadas antes de cambiar su tamaño. Las cifras son independientes
de los límites de cada suscripción.

El perfil `full` conserva el nivel `complex` y todas sus pruebas. De inicio
se mantiene el modelo de cada cliente. Para indicar los modelos permitidos,
define `docs/team-models.json` como explica la guía de proveedores y cambia
`TEAM_MODEL_ROUTING` a 1. Con ese permiso y `TEAM_ADAPTIVE_ROUTING=1`, los
perfiles menos exigentes pueden escalar un nivel tras dos fallos en las tres
últimas rondas comparables.

En modo externo, para medir sin presupuesto activa `TEAM_TRACK_USAGE=1`. Para controlar la
admisión de nuevas rondas, configura uno o ambos límites con su reserva.

```bash
TEAM_BUDGET_PERIOD=project
TEAM_TOKEN_BUDGET=100000
ROUND_TOKEN_RESERVE=10000
TEAM_COST_BUDGET_MICRO_USD=5000000
ROUND_COST_RESERVE_MICRO_USD=500000
```

Un dólar equivale a 1 000 000 micro-USD. El ejemplo reserva 10 000 tokens y
0,50 USD antes de cada ronda, con un presupuesto de 100 000 tokens y 5 USD.
Los valores son ilustrativos. Elige un período:

| Valor | Rondas contabilizadas |
|---|---|
| `project` | Todo el historial registrado en esta copia del proyecto |
| `feature` | Todas las rondas de la funcionalidad |
| `day` | Rondas iniciadas durante el día UTC |
| `month` | Rondas iniciadas durante el mes UTC |

Para el adaptador TSV tradicional, cada lanzamiento registrado recibe la ruta `HARNESS_USAGE_FILE` en su entorno.
El adaptador de confianza del cliente debe escribir allí, al terminar la ronda,
una sola línea con tres enteros no negativos separados por tabuladores.
Los campos son tokens de entrada, tokens de salida y coste total en micro-USD
según el proveedor. Publica el archivo de forma atómica. Por ejemplo, tras
obtener las cifras reales del proveedor:

```bash
if [ -n "${HARNESS_USAGE_FILE:-}" ]; then
  tmp="$(mktemp "$HARNESS_USAGE_FILE.XXXXXX")" || exit 1
  printf '%s\t%s\t%s\n' "${input_tokens:?}" "${output_tokens:?}" "${cost_micro_usd:?}" >"$tmp" &&
    mv "$tmp" "$HARNESS_USAGE_FILE"
fi
```

Si el adaptador no dispone de alguna cifra, deja el recibo pendiente.
No sustituyas los datos desconocidos por ceros. No concedas al modelo acceso
a credenciales para producir recibos. El adaptador debe poder escribir en
la ruta asignada bajo `.agent-team/usage/` de la copia principal.

`bash scripts/agent-team report` muestra los importes registrados y las
reservas pendientes del historial completo. Cada fila por tarea y rol separa
los tokens de entrada y salida de las rondas medidas. Si aparece «incompleto»,
los totales medidos excluyen los recibos pendientes. Su reserva aparece
aparte. Una entrega integrada puede tener consumo pendiente. El coordinador conserva la reserva
si el cliente no informa o si el lanzamiento se interrumpe. Una evidencia
inválida bloquea nuevas reservas. Para conciliar las pendientes, consulta
`.agent-team/usage/rounds.tsv` y usa los datos reales del proveedor.

El presupuesto evita iniciar otra ronda que no cabe en el saldo. Una ronda en
curso puede gastar más que su reserva. Para imponer un máximo de facturación,
configura además los límites disponibles en el cliente o proveedor. El
harness no consulta cuentas ni precios y no calcula tokens a partir de logs.
