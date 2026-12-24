# Verification — Cómo demostrar que una feature funciona

> El implementer entrega una feature verificada. El reviewer comprueba por su
> cuenta la misma versión antes de aprobarla.

---

## Comprobaciones de Roblox

Antes de implementar una mecánica, revisa el [plan de juego](gameplan.md) con `python harness.py plan check`. Identifica cada criterio de aceptación y el método de prueba previsto. El porcentaje de cobertura del plan y los resultados de las pruebas se registran por separado.

- Para reglas puras, registra los casos en `rbx.json` e impleméntalos en `tests/luau/run.luau`. Ejecuta `python harness.py test`.
- Para secuencias de acciones, adapta los [bots](bots.md) a tus reglas. El adaptador inicial solo prueba la aparición.
- Ejecuta `python harness.py verify` para comprobar el código y compilar el lugar. Valida la cámara, las entradas, la física y la interacción entre jugadores en [Studio](studio-test.md).

## Qué ejecutar en cada momento

| Momento | Responsable | Verificación |
|---|---|---|
| Arranque de sesión | Leader | `./init.sh --harness-only` comprueba el entorno, las specs, la trazabilidad y el conteo de features. |
| Rojo, verde y refactor | Implementer | Ejecuta los tests del requisito y de los módulos afectados. |
| Entrega de la feature integrada | Implementer | Ejecuta `bash scripts/harness check --fresh` una vez. En el reporte registra el resultado del build y la suite de esa ejecución. |
| Revisión | Reviewer | Ejecuta personalmente `bash scripts/harness check --fresh` y registra su propio resultado antes de aprobar. |
| Cierre administrativo | Leader | Tras actualizar `feature_list.json` y `STATUS.md`, ejecuta `./init.sh --harness-only`. |

Para acortar el resultado de una entrega usa `bash scripts/harness check --fresh --brief`.
El filtro conserva el perfil, los avisos, el recuento de pruebas y el diagnóstico
del fallo. El código de salida del verificador se propaga. Los registros en
`.harness-logs/` siguen sujetos a `LOG_MAX_KIB`. Consulta solo el fragmento
que necesites. Esta opción no cambia las pruebas elegidas ni el perfil.

Durante el desarrollo, `bash scripts/harness check --brief` resume los
recibos usados. Si aparecen `Reutilizados 2 · build, test · pruebas ejecutadas ahora 0`,
el resultado de las pruebas procede de una ejecución anterior. Para obtener
evidencia nueva conserva `--fresh` en la entrega.

Configura en `init.config.sh` el build y la suite completa del proyecto. El
init completo mide instalación, build y tests por separado.

- **Controles obligatorios.** Un comando vacío solo avisa, y `init.sh` acaba
  diciendo `Verde sin: …`. Un verde sin tests no acredita pruebas. En cuanto el
  proyecto tenga tests, el humano pone `REQUIRED_CHECKS="test"` (o más
  controles) en `init.config.sh`. A partir de ahí, dejar vacío uno de esos
  comandos hace fallar `init.sh`.
- **Recibos.** Con `RESULT_CACHE` (build, test, lint, typecheck), un paso que
  ya pasó con el mismo código, comando y perfil no se repite. La clave cubre
  lo versionado, lo cambiado y lo nuevo sin ignorar. No ve variables de
  entorno ni archivos ignorados (`.env`). Nunca se usa en CI, con `full`, con
  `HARNESS_FRESH=1`, al integrar con `agent-team` ni para el revisor: la
  verificación final siempre es completa. Declara los pasos que dependen de
  entradas externas en `EXTERNAL_INPUT_CHECKS`. Se excluyen incluso si
  aparecen en `RESULT_CACHE`. El harness no puede deducir esas dependencias
  de un comando arbitrario. Antes del primer commit, si falla la lectura de
  Git o si el árbol cambia durante la ejecución, no se guarda un recibo.
- **Aprobación firmada.** Con `APPROVERS`, `validate-feature-gates` exige que
  la línea de aprobación haya entrado en un commit con firma válida
  (`git commit -S`) de una de esas identidades.
- **Perfiles.** `HARNESS_PROFILE` (`lite`, `standard`, `full`) fija un
  mínimo de controles: `lite` exige tests; `standard`, build y tests; `full`,
  además lint, typecheck, formato y auditoría. El equipo aplica el máximo
  entre el perfil del proyecto, el del entorno y el guardado para la tarea.
  Una ruta prevista o modificada que coincida con `CRITICAL_PATHS` eleva
  el perfil a `full`. Esa exigencia persiste al cambiar de terminal y se
  aplica al elegir modelo, lanzar trabajadores, revisar e integrar. En Full
  todos los implementadores quedan excluidos de la revisión.
- **Salida compacta para agentes.** `HARNESS_COMPACT=1 ./init.sh` guarda la
  salida de cada paso en `.harness-logs/<paso>.log` (fuera de git). En
  pantalla deja solo el resumen y, si algo falla, las líneas de error y el
  final. Comprueba lo mismo con menos texto para el modelo. Lo que parece un
  secreto (`API_KEY=…`, `Bearer …`, `sk-…`, `ghp_…`, contraseñas en URLs)
  aparece como `[oculto]` en el resumen. Abre el registro local solo si el
  resumen no basta. Si faltan
dependencias para empezar el ciclo TDD, instálalas con el comando del proyecto.

Si cambia el contrato de un RemoteEvent, prueba tanto la validación del
servidor como la interpretación del resultado en el cliente.
Si hay cambios de código, tests o configuración después de la revisión,
verifica y revisa de nuevo la versión que se va a entregar.

---

## Acreditar pruebas obligatorias

Con perfil Lite, Standard o Full, con rutas críticas que activen Full o con
`test` en `REQUIRED_CHECKS`, la suite debe terminar correctamente y generar
un informe en `$HARNESS_TEST_REPORT`. La ruta se crea para cada ejecución y
se elimina al terminar. Se rechazan los recuentos aislados, los resultados
incompletos y las suites sin casos aprobados.

Elige en `init.config.sh` el formato que corresponde al ejecutor. Si usabas
`HARNESS_TEST_COUNT_FILE`, sustituye el adaptador por la generación del
informe. Conserva el código de salida del ejecutor en cualquier envoltorio.

### Roblox con Lune

La configuración inicial en `init.config.sh` usa `TEST_REPORT_FORMAT="tap"` y
`TEST_CMD="python3 harness.py test"`. Los demás formatos de esta guía son
alternativas para proyectos con herramientas adicionales.

### Node.js con TAP plano

```bash
TEST_REPORT_FORMAT="tap"
TEST_CMD='set -o pipefail; node --test --test-reporter=tap | tee "$HARNESS_TEST_REPORT"'
```

El formato predeterminado es TAP plano con plan y casos numerados. El
validador comprueba la secuencia y el plan, y excluye los casos SKIP y TODO.
Contrasta los contadores de Node presentes en el resumen (tests, pass,
skipped, todo, fail, cancelled y suites). En TAP plano las tres últimas cifras
deben ser cero. Rechaza subplanes y resúmenes contradictorios.
Si tu suite produce TAP anidado, usa un adaptador que emita un único plan
con sus casos individuales y conserve los fallos.

### Jest con JSON

```bash
TEST_REPORT_FORMAT="jest"
TEST_CMD='pnpm exec jest --ci --json --outputFile="$HARNESS_TEST_REPORT"'
```

Se necesita Node.js para leer este formato. El validador compara las
aserciones aprobadas con el total y comprueba fallos e interrupciones.
Contrasta cada total adicional que publique el adaptador con el detalle.
Los estados pending, skipped y disabled cuentan como pendientes. Una suite
omitida o con todos sus casos pendientes cuenta como pendiente y nunca
acredita un éxito. Los TODO se cuentan por separado. El informe completo
necesita al menos un caso aprobado.
Los informes pueden contener información privada. No los publiques sin revisión.

El proyecto controla el comando y el informe. Validar su estructura detecta
errores del adaptador, pero no demuestra que un comando de origen desconocido
sea honesto. Revisa el adaptador y conserva la verificación independiente.
Si el control es opcional, solo se comprueba el código de salida y no se
proporciona la ruta temporal. Configura el comando de acuerdo con esa política.

### unittest de Python

El adaptador ejecuta el descubrimiento de pruebas y registra los casos que
observa. Las omisiones de clase o módulo quedan en el diagnóstico del
ejecutor. Cada método cuenta una vez. Si se omite el método o se omiten
todos sus subcasos, TAP lo marca con `# SKIP`. Si hay subcasos aprobados
y omitidos, acredita un método y conserva el diagnóstico de las omisiones.
Una aserción fallida o la ausencia de métodos aprobados bloquea el informe.

Si `tests/` contiene `__init__.py` y tus pruebas importan módulos de la raíz,
declara el directorio superior del proyecto.

```bash
TEST_REPORT_FORMAT=tap
TEST_CMD='python3 -I -B lib/harness/unittest_tap.py discover -s tests -t .'
```

Para una carpeta `tests/` sin `__init__.py`, puedes autorizar explícitamente
las importaciones desde la raíz del proyecto de confianza. La opción añade
esa ruta al final de la búsqueda y mantiene `-I` para ignorar `PYTHONPATH` y
los paquetes del usuario.

```bash
TEST_REPORT_FORMAT=tap
TEST_CMD='python3 -I -B lib/harness/unittest_tap.py --project-root discover -s tests'
```

Si ya instalaste tu paquete en el entorno virtual de pruebas puedes usar
`discover -s tests` sin añadir rutas. El adaptador desactiva la escritura
de bytecode antes del descubrimiento, también en comandos antiguos sin `-B`.
Así evita que los módulos importados dejen archivos `.pyc` en la copia.

### JUnit XML, Go JSON y TRX

Los siguientes lectores utilizan la biblioteca estándar de Python 3.
Conserva el código de salida del ejecutor y genera un informe nuevo en la
ruta exacta. Ajusta las rutas de los tests al proyecto.

| Formato | Ejemplo de `TEST_CMD` |
|---|---|
| `junit` con pytest | `python3 -m pytest --junitxml="$HARNESS_TEST_REPORT"` |
| `junit` con PHPUnit | `vendor/bin/phpunit --log-junit "$HARNESS_TEST_REPORT"` |
| `junit` con Vitest | `pnpm exec vitest run --reporter=junit --outputFile="$HARNESS_TEST_REPORT"` |
| `go-json` | `go test -json ./... >"$HARNESS_TEST_REPORT"` |
| `trx` | Ejecuta `dotnet test` con un logger TRX y copia el único informe recién creado a `"$HARNESS_TEST_REPORT"`. |

JUnit admite `testsuite` y `testsuites` anidados con `testcase` identificados,
incluidas salidas compatibles de Java y Rust con un reportero JUnit.
Rechaza XML con DTD, fallos, errores y recuentos contradictorios. TRX admite
resultados planos identificados como `Passed` o `NotExecuted`. Go requiere
eventos de apertura y cierre de paquetes y casos. Solo acredita las hojas
aprobadas de cada paquete. Por ejemplo, si se omite `TestA/api/v1`, el
contenedor `TestA` aporta cero aprobados aunque falte el evento `TestA/api`. Se rechazan los formatos
no reconocidos o interrumpidos. Comprueba el dialecto de tu ejecutor antes de
activar el perfil obligatorio.

### Cargo y Vitest en un mismo proyecto

Cuando la API utiliza Cargo con archivo de bloqueo y la web ejecuta
`vitest run` con `pnpm test`, configura en `init.config.sh`

```bash
TEST_REPORT_FORMAT=junit
TEST_CMD='bash scripts/test-cargo-vitest api/Cargo.toml web'
```

Si el proyecto comprueba que ambos comandos aparecen en `TEST_CMD`, usa
la forma explícita. El adaptador ejecuta esos argumentos y añade las
opciones de informe. La prueba de cada paquete se ejecuta una vez.

```bash
TEST_CMD='bash scripts/test-cargo-vitest cargo test --locked --manifest-path api/Cargo.toml -- pnpm --dir web test'
```

Ajusta el manifiesto de Cargo y el directorio del paquete web. Instala las
dependencias del proyecto y prepara las bases de datos que requieran sus
pruebas. El adaptador necesita Python 3, Cargo y pnpm. No inicia servicios
ni modifica la configuración de los ejecutores.

El adaptador ejecuta `cargo test --locked` con el formato `pretty` de libtest
sin color. Contrasta los nombres y resultados individuales con el plan y el
resumen de cada binario, incluidos los doctests. Solo acepta suites completas,
sin filtros ni pruebas de rendimiento. Los casos ignorados cuentan como
omitidos. Un ejecutor Rust personalizado o una salida desconocida requieren
su propio adaptador. Después ejecuta el script `test` del paquete web con
el reportero JUnit de Vitest. Si falla un proceso, se conserva el error.
Cada componente debe acreditar al menos un caso aprobado para publicar el
informe combinado.

El lector procesa Cargo por líneas y recibe el XML de Vitest por una tubería
con nombre (FIFO) en un directorio privado de `TMPDIR`. Requiere un sistema de
archivos compatible con FIFO. Mantiene en memoria los datos necesarios para
validar y combinar los resultados. `TEST_REPORT_MAX_KIB` (16 384 KiB por
defecto) se aplica por separado a la salida estándar de Cargo, el XML de
Vitest y el JUnit final. Si se supera uno de estos límites o se interrumpe
una suite, el paso falla y descarta el informe incompleto. `LOG_MAX_KIB`
controla el registro compacto de forma independiente.

### Procesos auxiliares de una prueba

Cargo y Vitest se ejecutan en sesiones separadas, incluso bajo supervisión.
El adaptador retira los auxiliares de Cargo antes de iniciar Vitest y
los de Vitest antes de validar el informe final. Así un proceso residual
de la primera etapa no sigue escribiendo durante la segunda.

El adaptador combinado usa además un grupo propio cuando hay supervisión.
Al terminar el proceso que publica el informe, sus auxiliares disponen
de 150 ms para salir. Si siguen activos, el supervisor envía `TERM` al
grupo y después de 100 ms usa `KILL` para retirar a los que queden.
Un fallo detectado antes de publicar cancela el grupo de inmediato.

Un adaptador de otro lenguaje puede optar por el mismo comportamiento.
En `TEST_CMD`, sustituye `mi-adaptador` por el ejecutable del proyecto.

```bash
TEST_CMD='python3 -I lib/harness/supervisor.py --adapter mi-adaptador'
```

El ejecutable debe esperar a que acaben las pruebas, cerrar el informe y
devolver el código del resultado. El plazo empieza cuando sale ese proceso.
Si encadenas varias etapas de otro lenguaje, usa `--adapter` en cada una
y espera su salida antes de iniciar la siguiente. Mantén los servicios
persistentes en otro grupo. Los comandos ordinarios
del proyecto conservan su política de supervisión habitual. Los límites de
disco se miden por intervalos y todavía conviene reservar espacio libre.

### Un solo informe para varios paquetes

Si tienes dos ejecutores con salida JUnit, configura `TEST_REPORT_FORMAT=junit`.
En un script de pruebas con `set -euo pipefail`, genera los informes en un
directorio temporal exclusivo y termina con:

```bash
python3 -I lib/harness/reports.py merge-junit "$tmp/api.xml" "$tmp/web.xml"
```

Enumera todas las suites obligatorias. El adaptador escribe en
`HARNESS_TEST_REPORT` una vez validados los documentos. Cada entrada debe
tener algún caso aprobado. Una entrada fallida, omitida por completo, ausente
o repetida por identidad bloquea el conjunto. El adaptador requiere archivos
nuevos por ejecución. Una salida de consola sin detalle estructurado sigue
sin acreditar pruebas.

## Tamaño de registros y consumo de los trabajadores

`LOG_MAX_KIB` limita cada registro compacto y los de instalación e integración
del equipo a 4096 KiB por defecto. Se conserva el final del último intento.
El registro de arranque de Herdr conserva el principio para diagnosticar el
inicio del servidor. Las métricas y el historial del proyecto se mantienen
por separado. El límite se aplica por archivo y por copia.

En procesos con `HARNESS_WORKER`, `WORKER_JOBS` fija el paralelismo solicitado
a Cargo y CMake. Otros comandos pueden leer `HARNESS_BUILD_JOBS`. Por defecto
se pide un trabajo por compilador. Los límites opcionales
`WORKER_CPU_SECONDS` y `WORKER_VMEM_MIB` usan `ulimit` por proceso para
los comandos del proyecto. Un valor de 0 deja el límite del sistema.
Si el sistema no admite un límite solicitado, falla el paso. La memoria
virtual puede superar ampliamente la RAM usada, especialmente en Node.js.

Estos valores no limitan la suma de todos los procesos ni las sesiones de IA
externas. Para imponer cuotas globales, ejecuta el equipo en un entorno con
límites de grupo. Mantén los mínimos de memoria y disco previos a cada fase.

## Disciplina TDD

Cada requisito sigue este ciclo de verificación.

1. **El implementer escribe el test ANTES que el código.** Por cada requisito
   `R<n>` de `specs/<feature>/requirements.md`: primero un test que falla
   (rojo), después la implementación mínima que lo pasa (verde), después
   refactor manteniendo los tests en verde. Esto es exactamente el checklist
   de `specs/<feature>/tasks.md`.
2. **Cada test nombra su requisito.** Usa un código estable en TAP, por
   ejemplo `ok 1 - RUTA-R1 Rechaza saltar un punto de control`. Consulta
   las [convenciones](conventions.md).
3. **El reviewer verifica en el diff/historia** que los tests existen y
   nombran los R-ids correctos — no le basta con que "algo" tenga cobertura.
   Si una feature no tiene tests que nombren sus requisitos, el reviewer
   **rechaza**, sin excepción.
4. **`specs/<feature>/traceability.md` se actualiza en cada commit**, nunca
   al final: cada fila pasa de "pendiente" a `test::nombre` + `hash commit`
   tan pronto ese requisito queda verde.

---

## Verificación por feature (a rellenar por el proyecto)

<!-- Cuando el proyecto tenga features concretas, añade aquí un bloque de
     verificación manual por feature (curl, comandos de CLI, pasos de UI),
     análogo a:

### Feature <id> — <nombre>

```bash
# pasos de verificación manual específicos de esta feature
```
-->

---

## Notas para el implementer

- No declares done solo porque el build pasa. Prueba los casos edge (errores,
  permisos, condiciones límite).
- Los scripts de verificación manual (curl, CLI, etc.) no sustituyen a los
  tests automáticos exigidos por la disciplina TDD.
- Si alguna verificación falla, documenta por qué en `progress/impl_<feature>.md`
  antes de reportar al leader.
