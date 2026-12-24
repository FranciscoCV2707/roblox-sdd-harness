# Medir el consumo por tarea aceptada

El objetivo es completar el mismo trabajo con menos tokens, incluidas las correcciones y revisiones. Compara ejecuciones del mismo conjunto de tareas y usa un archivo local distinto por ejecución. No compartas prompts, conversaciones, claves o identificadores de cuenta.

## Ensayo reproducible sin agentes

```sh
python harness.py metrics benchmark
python harness.py metrics benchmark --budgets 800 620 460 --json
```

Se crean copias temporales independientes de los planes de plataformas, cooperación y construcción libre. La herramienta prepara nueve encargos de especificación para Codex en modo local sin red. Comprueba los objetivos, las rutas, las dependencias, las guías de seguridad previstas, los criterios y los procedimientos. Cada muestra se mide en bytes UTF-8 divididos entre cuatro y redondeados hacia arriba. Las solicitudes que no caben quedan bloqueadas. El resultado de un conjunto incompleto muestra `estimated_tokens` como `null` para evitar atribuir un ahorro a las tareas omitidas.

También se prueban cinco fallos deliberados en el validador TAP y en las dependencias. Un caso omitido, uno saltado, uno duplicado, un ciclo y una dependencia inexistente deben rechazarse. Se comprueban primero entradas positivas. La primera configuración debe entregar los nueve encargos completos. Las siguientes pueden bloquear un presupuesto insuficiente. Cualquier procedimiento perdido silenciosamente o fallo deliberado inadvertido hace que el comando termine con código 1. Estos resultados miden la preparación local y el funcionamiento de los validadores. El consumo de una sesión real se mide con recibos.

## Registros de llamadas reales

Guarda cada intento en orden cronológico en un archivo JSONL UTF-8 de hasta 16 MiB. Usa una línea por llamada, incluso si fue fallida o se agotó la cuota. El directorio `build/` es local. Conserva los recibos fuera de los archivos que se suben al repositorio. Ejemplo sintético de dos rondas de la misma tarea.

```jsonl
{"id":"i1","task":"RBX-001","agent":"codex","model":"modelo-a","role":"implement","status":"ok","input_tokens":720,"output_tokens":280,"cached_tokens":120,"seconds":60,"suite":"islas-v1","cache":"cold"}
{"id":"r1","task":"RBX-001","agent":"claude","model":"modelo-b","role":"review","status":"accepted","input_tokens":410,"output_tokens":90,"seconds":30,"suite":"islas-v1","cache":"cold","checks":["RBX-001-R1","RBX-001-R2"],"faults":["faro-fuera-de-orden"]}
```

| Campo | Significado |
| --- | --- |
| `id`, `task` | ID único por evento y tarea estable. Incluye el proyecto en la clave si agrupas varios juegos. |
| `agent`, `model` | Cliente y modelo efectivos. Usa los mismos identificadores entre campañas. |
| `role` | `spec`, `implement`, `fix` o `review`. |
| `status` | `ok`, `failed`, `blocked`, `rejected` o `accepted`. Solo una revisión puede aceptar. |
| `input_tokens`, `output_tokens` | Datos medidos de cada llamada. Usa `null` si la fuente no aporta la cifra. El cero indica consumo cero comprobado. |
| `cached_tokens`, `seconds` | Opcionales. La entrada ya incluye los tokens en caché. El tiempo sumado corresponde a las llamadas y puede superar el tiempo de reloj con paralelismo. |
| `suite`, `cache` | Para comparar, usa etiquetas estables en todas las líneas. Identifica la misma revisión del conjunto de ejercicios y las condiciones de caché. |
| `checks`, `faults` | Listas de identificadores aprobados y fallos deliberados detectados en la última ronda de cada tarea. Usa casos de QA realmente ejecutados en un entorno desechable. |

```sh
python harness.py metrics report build/base.jsonl --json
python harness.py metrics compare build/base.jsonl build/candidata.jsonl --target 20 --json
```

El numerador suma entradas y salidas de todas las rondas, incluidas las tareas sin aceptar. El denominador cuenta tareas cuya última implementación o corrección fue exitosa y cuya última ronda es una aceptación de un cliente distinto a todos los implementadores. Una reapertura invalida esa aceptación hasta la siguiente revisión. En el ejemplo el resultado son 1,500 tokens por tarea aceptada. Si falta una medición o ninguna tarea ha sido aceptada, se informa un costo desconocido. El informe también separa resultados por cliente y modelo.

La comparación exige las mismas tareas, clientes y modelos por función, condiciones declaradas equivalentes, medición completa y referencia positiva. No admite perder tareas aceptadas ni evidencias del conjunto inicial. Si falta la referencia de cobertura o de fallos detectados, devuelve `comparable=false` y omite el ahorro. El código de salida 1 indica que faltan condiciones o que el resultado no alcanza el objetivo de ahorro, inicialmente 20 %. Para comparar modelos distintos, revisa los informes individuales por separado.

Las cifras se calculan a partir de los registros suministrados. El comando no autentica al emisor, no comprueba que el registro externo incluya todos los intentos y no publica resultados ni cambia las aprobaciones.
