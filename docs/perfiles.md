# Perfilar las pruebas y la generación

Para editar mientras usas Studio o varios agentes, empieza con Eco. Desde la raíz de tu juego en PowerShell puedes medir una iteración nueva y otra con los mismos archivos.

```powershell
.\Roblox.cmd perf set eco
.\Roblox.cmd --measure quick --fresh
.\Roblox.cmd perf report
.\Roblox.cmd --measure quick
.\Roblox.cmd perf report
```

En Linux y macOS sustituye `.\Roblox.cmd` por `python3 harness.py`. Las opciones globales `--power`, `--engine` y `--measure` van **antes** del comando. Todo se ejecuta localmente. No se instalan herramientas ni se invocan servicios de IA para medir.

## Elegir un perfil

| Perfil | Objetivo de CPU | Referencia de RAM | Trabajos de simulación simultáneos | Rondas rápidas por plantilla |
| --- | ---: | ---: | ---: | ---: |
| ultraeco | 15 % | 1 GiB | 1 | 5 |
| eco | 25 % | 2 GiB | 1 | 10 |
| balanceado | 50 % | 4 GiB | 2 | 50 |
| rendimiento | 85 % | 8 GiB | 4 como máximo | 100 |

Con `perf set auto` el coordinador elige entre estos cuatro perfiles al inicio de la ejecución según memoria disponible, núcleos y carga de CPU. Si faltan datos de RAM o CPU, elige Ultra Eco. `autoproduce` también admite `--power` después del comando.

Los valores de RAM orientan las decisiones de admisión. El consumo real puede superarlos. Si hay presión antes de una fase compatible se reduce el trabajo futuro a un hilo y se vuelve a comprobar el margen. El límite nativo de CPU conserva su valor inicial. Si no hay espacio o memoria suficiente tras tres consultas, revisa `build/performance/paused.json`, libera recursos y repite la orden. Los resultados anteriores válidos se conservan.

Windows empieza en Eco. Los demás sistemas empiezan en Balanceado. `perf status` muestra el perfil configurado y si se encontró Luau CLI en el PATH. `perf set balanceado` guarda la elección en `.agent-team/power.json` de esa copia del proyecto. `--power rendimiento` la cambia durante una sola ejecución. El perfil de calidad SDD y las cuotas de agentes siguen siendo independientes.

- **Windows** usa Job Objects para limitar el proceso y sus hijos cuando el sistema admite la asignación. Eco y Ultra Eco también intentan bajar la prioridad y activar EcoQoS. Si una política impide aplicar el límite se imprime un aviso. Comprueba `limits.hard_cap` en el informe.
- **Linux** usa afinidad con las CPU permitidas, consulta las cuotas visibles del cgroup y deja como mínimo una CPU. Eco intenta aplicar nice 10. La afinidad limita los núcleos utilizables. El porcentaje de uso puede variar.
- **Otros sistemas** conservan el control del trabajo paralelo sin aplicar un límite nativo. Se respeta un límite de hilos existente si es menor. Selene, Blender y la generación en paralelo ajustan su trabajo al perfil.
- En Windows las operaciones pesadas que usan el coordinador comparten un turno por usuario entre proyectos. Un segundo proceso espera hasta 30 segundos. Los procesos hijos reutilizan el turno. En otros sistemas cada invocación tiene su presupuesto. En una misma copia se rechazan simulaciones duplicadas y tareas que compiten por la compilación o el informe de pruebas. El sistema libera los bloqueos cuando termina el proceso. El generador conserva sus bloqueos propios.
- Con `produce --open` o `autoproduce --open` en Windows, un proceso separado compila el juego y el lanzador comprueba la huella antes de abrirlo en Studio. Los flujos que controlan directamente Studio o activan agentes externos omiten el límite nativo para evitar que lo hereden esas aplicaciones. Se informa como `interactive`.

## Medir en tu computadora

```powershell
.\Roblox.cmd perf bench
.\Roblox.cmd perf game eco --example restaurant
.\Roblox.cmd perf history
.\Roblox.cmd --power eco --measure produce --design examples/venues/restaurant.json --commercial --no-extra-cost
.\Roblox.cmd perf report
```

`perf bench` ejecuta una vez cada perfil con semilla 42 y **50 rondas nuevas** por cada una de las tres plantillas, en procesos separados. Guarda los resultados en `build/performance/bench.json`. Repite con la misma carga de fondo para comparar. Es una medición corta, sensible a otros procesos y al calentamiento del equipo. Compara por separado el tiempo transcurrido, el tiempo de CPU y el pico de memoria por herramienta. Reducir el uso simultáneo puede prolongar la espera.

`perf game eco --example restaurant` compara una producción nueva y una repetida en un proyecto temporal. Verifica que ambos lugares coincidan y guarda `build/performance/game.json`. Admite `tycoon`, `horror` y la opción `--render` con Blender. `perf history` resume hasta 32 mediciones de la copia actual.

`--measure` guarda el último resumen en `build/performance/latest.json`, incluso en caso de fallo. Los comandos JSON mantienen su salida habitual. El informe no guarda el texto de las órdenes, las rutas del juego ni las salidas de las herramientas.

| Campo | Interpretación |
| --- | --- |
| `seconds` | Tiempo dentro de la ejecución medida, excluyendo el arranque del CLI. |
| `harness_cpu_seconds` | Tiempo de CPU del coordinador Python. |
| `tools` | Llamadas de trabajo instrumentadas, fallos, duración acumulada, CPU y máximo de memoria por ejecutor. Excluye las consultas de versión. |
| `cpu_percent` | Uso medio relativo a las CPU lógicas del sistema durante las llamadas medidas. |
| `peak_mib` | Mayor pico individual observado en MiB. El sistema puede incluir memoria heredada. |
| `measured` | Número de llamadas con medición de CPU disponible. `null` significa dato no disponible. |

En Windows cada herramienta muestra su proceso directo. Cuando el Job está disponible, `counters` añade CPU, E/S y pico de memoria comprometida del grupo. En Linux los tiempos incluyen hijos ya finalizados y recogidos. El pico RSS corresponde al coordinador. Los contadores por fase pueden incluir fases interiores. Evita sumar grupos anidados o picos de RAM. Las pruebas Python se registran como un proceso de suite. Los registros temporales se eliminan al finalizar. El modo de medición no realiza sondeos continuos.

## Qué se repite

`quick` valida las fuentes y el mapa de Rojo en cada ejecución. Reutiliza solo éxitos de la suite Luau y de cada simulación. La huella incluye los archivos pertinentes, el motor y su contenido, la versión, y el código de la simulación con sus rondas y semilla. Un módulo ambiguo o dinámico impide reutilizar el resultado de la suite. `quick --fresh` y `stress --fresh` recalculan las entradas. Con `quick --python test_stress --python test_perf14` se agrupan los módulos Python solicitados. Los éxitos se reutilizan por contenido de los módulos y sus entradas comunes. Los marcadores están en `build/performance/cache`. Puedes borrarlos para empezar de nuevo.

El selector automático busca el ejecutable opcional `luau` en directorios absolutos del PATH externos al proyecto. Usa únicamente un PATH de confianza. `setup` sigue instalando Lune con su versión fijada. `--engine lune` fuerza Lune y `--engine luau` exige el CLI para los casos portables. La simulación cooperativa depende de `@lune/roblox` y conserva Lune. Si el motor seleccionado falla se informa el error. No se reintenta en otro para ocultar un fallo.

La verificación de herramientas mantiene la comprobación SHA-256 del ZIP y el binario. En el mismo proceso se evita repetir la extracción y la consulta de versión para contenido fijado ya validado. No se confía en fechas de modificación para determinar la integridad.

## Antes de entregar

```powershell
.\Roblox.cmd stress --full
.\Roblox.cmd --measure verify
```

La primera orden es opcional si vas a ejecutar la segunda. `verify` ejecuta Python, los casos Luau, las tres simulaciones de **100 rondas nuevas**, formato, lint, tipos, auditoría y compilación con Rojo. Ignora los aciertos de `quick` y registra las simulaciones en `build/verification.json`. `release-check` repite la validación en proyectos generados. La simulación prueba las plantillas y la lógica local. El dispositivo real, las físicas, las compras y el multijugador siguen necesitando las comprobaciones correspondientes.
