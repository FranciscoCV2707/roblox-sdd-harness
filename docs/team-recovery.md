# Plan de trabajo, cuotas y reanudación

El comando `python harness.py team` prepara encargos manuales para Claude Code, Codex, OpenCode o Antigravity. No inicia clientes, envía mensajes ni modifica suscripciones. Para los lanzamientos de Herdr se mantienen las [reglas del coordinador](team-operations.md) y [la comprobación de sesión y modelo](providers.md). Ambos flujos comparten un bloqueo por tarea.

## Elegir un cliente

En la raíz del proyecto consulta la disponibilidad y sustituye RBX-002 por un identificador de tu tablero.

```sh
python harness.py team quota
python harness.py team plan RBX-002 --json
```

La disponibilidad desconocida deja al cliente fuera de la propuesta. Después de comprobar personalmente que queda cuota incluida y que los excedentes están desactivados, puedes registrar la lectura en la copia principal. Ejemplo con 65 % disponible y una declaración válida durante treinta minutos.

```sh
python harness.py team quota --agent antigravity --state included --left 65 --minutes 30
python harness.py team plan RBX-002
```

`--left` es opcional. Si lo omites, no se inventa el porcentaje. Para indicar agotamiento usa `--state exhausted --minutes 30`. Para retirar la declaración usa `--state unknown`. Estas declaraciones locales sirven únicamente para preparar texto. En sistemas POSIX se respetan también las restricciones de las lecturas locales de Claude y Codex. Una lectura caducada o inválida bloquea la propuesta. La comprobación de la sesión real para el lanzamiento corresponde al coordinador Bash.

La clasificación estima la dificultad por especialidades, prioridad, archivos y dependencias. Revisión, correcciones, datos, seguridad y red se tratan como tareas complejas. El plan compara hasta treinta resultados de cada combinación de cliente, rol, nivel complejo y modelo predeterminado. Primero considera la proporción ajustada de éxitos. En empate, evita cuotas próximas al límite (menos de 5, 10 o 20 % según dificultad), luego compara la mediana de tokens de los éxitos con medición completa y su duración. En igualdad de condiciones usa disponibilidad y afinidad con la tarea. Los resultados de otros modelos no se mezclan con el historial predeterminado. El porcentaje es una señal de margen, nunca una equivalencia entre porcentajes y tokens.

El plan admite `--agent` para fijar un cliente y `--role spec|implement|fix|review`. Para revisión, indica con `--author` cada cliente que implementó el cambio. El coordinador mantiene su propio historial de autoría y sus controles de independencia. Una tarea pendiente admite únicamente especificación. El perfil full y las aprobaciones siguen vigentes. El plan manual conserva el modelo del cliente. Herdr usa los modelos autorizados si activaste expresamente su catálogo y aplica el margen de cuota al elegir entre sesiones aptas.

## Relevar una sesión manual

Primero detén el cliente y conserva los archivos de trabajo. Guarda qué se hizo, qué falta y, si resulta útil, una lección. Cada campo admite una línea de hasta 280 caracteres. Omite credenciales y datos privados.

```sh
python harness.py team checkpoint RBX-002 --agent codex --done "Borrador de lectura del HUD" --next "Comprobar zonas seguras" --lesson "El botón tapaba el saldo en pantallas pequeñas"
python harness.py team resume RBX-002 --agent antigravity
python harness.py team show RBX-002
```

Sin `--agent`, el relevo elige al cliente mejor clasificado con cuota confirmada. `resume` reserva un encargo una vez y muestra una ficha para abrirla en ese cliente. La referencia `ticket` cambia en cada transición. `show` permite recuperar la referencia y el resumen sin reenviar nada. Conserva el mismo directorio de trabajo. La ficha verifica el commit, la tarea y sus requisitos. No respalda archivos sin confirmar. Comprueba `git status` y revisa las diferencias antes de editar.

Si vuelve a interrumpirse la sesión, crea otro `checkpoint` con el agente actual y `--ticket` de la reserva. Cuando el agente esté detenido y hayas recuperado el trabajo, libera el encargo.

```sh
python harness.py team release RBX-002 --ticket REFERENCIA_ACTUAL
```

El cierre libera el bloqueo local, sin marcar avances, aprobar tareas ni acreditar pruebas. Mientras quede un relevo manual abierto, Herdr no inicia esa tarea. Si ya existe una ronda de Herdr, usa `bash scripts/harness team status` y las opciones de recuperación del coordinador. Un lanzamiento incierto debe conciliarse antes de repetirlo. Los registros de los relevos se guardan en `.agent-team/` fuera de Git. Todos los subcomandos aceptan `--json`.
