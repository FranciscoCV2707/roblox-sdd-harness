# Kits largos con cuatro clientes en Herdr

Empieza por medir las dependencias. Una sola tarea disponible solo admite un autor, aunque tengas cuatro clientes abiertos. La revisión de otra tarea puede aprovechar un segundo cliente.

## Medir y consultar sin usar cuota

Desde la raíz del harness, en PowerShell, con un ZIP local que contenga un único `game.plan.json`, ejecuta estas consultas.

```powershell
$kit = ".\Turno-de-Barrio-8.0-Harness.zip"
.\Roblox.cmd kit analyze $kit --workers 4
.\Roblox.cmd kit brief $kit --task RBX-024 --role spec --chunk 1
.\Roblox.cmd kit optimize $kit --workers 4 --export --json
```

También puedes usar `python harness.py` en lugar de `.\Roblox.cmd`, pasar la carpeta del kit o un plan JSON y omitir la ruta para usar el plan del directorio actual. Estas operaciones no inician clientes, extraen archivos en tu proyecto ni ejecutan código del paquete.

- `analyze` muestra la cadena más larga de tareas dependientes y las tandas posibles. Con `--json` consulta `before.waves`, las tareas por tanda, y `spec_batches`, una división para preparar borradores. Las estimaciones abarcan todo el plan. En un proyecto aplicado revisa además `already_done`, `in_progress` y `ready_for_checks`.
- `brief` reúne una tarea con sus archivos, contratos previos y criterios por ID. Cambia el rol a `author` o `review`. Si existe un índice compatible, incluye números de página e identificadores de referencia. Solo con `--chunk N` lee hasta cuatro páginas vinculadas del manual por consulta, tras verificar su huella. Empieza por 1. Usa ese texto privado solo en local.
- `optimize` propone cambios sin aplicarlos. Con `--export` escribe `proposal.json`, `report.json` y, cuando corresponde, un índice actualizado en `.agent-team/kits/<huella>/`. Mantén estas copias y el ZIP fuera de Git.

En una prueba local de planificación de Turno de Barrio 8.0, las 69 tareas conservaron los 383 criterios Luau y 81 de Studio en 17 etapas. La cadena más larga pasó de 65 a 44 tareas en el borrador. El máximo simultáneo pasó de dos a cuatro. La propuesta contiene 12 grupos que requieren revisión. Las 18 tandas posibles de preparación de especificaciones son independientes de la programación. El cálculo supone tareas de igual duración y omite esperas y correcciones. El tiempo real requiere una ejecución medida.

## Revisar la propuesta antes de adoptarla

En `edits` compara cada lista de dependencias y en `forks` revisa el punto donde los trabajos vuelven a unirse. El análisis busca tramos lineales dentro de una etapa y descarta rutas solapadas, menciones explícitas, la primera etapa y ciertas tareas sensibles. Las etiquetas son indicios. Comprueba las lecturas entre módulos, eventos, migraciones, orden de arranque y datos compartidos. Por ejemplo, si para diseñar la recepción hace falta el mapa terminado, conserva ese orden con `--keep recepcion` y repite la revisión.

```powershell
.\Roblox.cmd kit optimize $kit --keep recepcion --export
```

Puedes repetir `--keep` con un identificador o nombre de tarea para conservar también sus predecesoras. Con un tablero local coincidente, se protegen automáticamente las tareas que ya salieron de `pending` y sus predecesoras. Usa el plan del proyecto para analizar el progreso. Un ZIP de origen desconoce el trabajo posterior.

**Para un kit con manual, etapas y manifiestos como Turno 8**, tras revisar todo el cambio, usa la huella completa de la propuesta y los mismos parámetros. El ejemplo usa la variable `$huellaRevisada` que contiene ese valor.

```powershell
.\Roblox.cmd kit optimize $kit --keep recepcion --fork-zip $huellaRevisada
```

Obtendrás otro ZIP local en `.agent-team/kits/`. Comprueba las sumas de `integridad.json` y `paquete-completo.json`, actualiza el plan, mapa, CSV y referencias de dependencias en las etapas reconocidas, y vuelve a calcular las sumas. Admite archivos no vacíos de hasta 16 MiB cada uno y 128 MiB descomprimidos en conjunto, sin entradas de directorio ni enlaces. Las sumas verifican coherencia interna. El ZIP conserva también los scripts de origen. Verifica su procedencia antes de usar el procedimiento del kit en una carpeta nueva. Mantén juntos el plan y sus documentos correspondientes.

**Para un proyecto con solo el contrato SDD**, usa la ruta devuelta por `--export` en `python harness.py new ../MiJuego --plan RUTA_PROPUESTA`. En un proyecto existente, revisa `python harness.py plan diff RUTA_PROPUESTA` y, si decides adoptar los cambios, usa `plan apply` con esa ruta y la revisión que solicite. Vuelve a obtener las aprobaciones necesarias. No mezcles un plan revisado con la trazabilidad de otro contrato.

## Encargar una tanda a Herdr

Trabaja desde el proyecto creado con el plan aplicado. Revisa el plan, las especificaciones y la autorización de uso de los datos. Para previsualizar tareas aptas sin gastar turnos ejecuta lo siguiente.

```powershell
.\Roblox.cmd plan check
.\Roblox.cmd kit work --workers 4
.\Roblox.cmd kit work --task RBX-032 --task RBX-033
```

Para ejecutar, configura Herdr y los clientes como indica el [README](../README.md). Verifica primero en cada cuenta la cuota disponible y los excedentes desactivados. Usa en `$modeloGo` el nombre completo del modelo incluido, con prefijo `opencode-go/`. Solo si autorizas el envío del contexto y ese uso de cuota, ejecuta la tanda.

```powershell
.\Roblox.cmd kit work --agents claude,codex,antigravity,opencode --session roblox --workers 4 --opencode-model $modeloGo --max-turns 48 --run --included --no-overage --no-extra-cost --wait 900
```

El tope de turnos corresponde al plan e incluye las revisiones. Conserva los mismos límites, modelo y sesión al reanudar. El campo `budget` muestra el límite, lo reservado y lo que queda. Para aumentarlo de forma explícita, comprueba primero las cuotas y utiliza durante una tanda `--extend-from 48 --max-turns 60` en lugar de `--max-turns 48`. En las siguientes indica `--max-turns 60`. El valor de partida debe coincidir con el tope actual. Aumentar ese límite conserva las reservas y los topes por cliente. En 69 tareas nuevas se necesitarían al menos 138 encargos de autor y revisor si todas pasaran por Herdr. Puedes trabajar por etapas y reservar las IA para tareas concretas.

La espera se expresa en segundos. El valor cero permite volver a consultar más tarde. Cada tarea elegible obtiene un autor y un revisor distinto. El cliente recibe la especificación de esa tarea, las fuentes asignadas y referencias compactas. Los resultados quedan como candidatos privados en `.agent-team/kit-work/`. Revisa el código y las pruebas antes de integrarlos. La tanda no aprueba tareas, ejecuta pruebas sugeridas, modifica el juego ni publica. Los clientes usan cuota real. Si no puedes confirmar cobertura, mantente en la vista previa.

El campo `bridge` de los informes contiene comandos por si ya trabajas con el flujo Bash. Usa `bash scripts/agent-team specs NOMBRE1 NOMBRE2` solo para borradores ausentes, con producto aprobado y contratos previos disponibles. Para implementar en ramas con ese flujo, revisa `bash scripts/agent-team plan` antes de `bash scripts/agent-team run`. Si tu proyecto cumple las restricciones de `crew`, `python harness.py crew start` permite previsualizarlo. Elige un solo coordinador por proyecto. Las alternativas conservan sus propios permisos y límites.

## Probar por incremento y cerrar una etapa

```powershell
.\Roblox.cmd --measure quick --level edit
.\Roblox.cmd --measure quick --level module
.\Roblox.cmd --measure quick --level integration
.\Roblox.cmd kit check --stage 6
.\Roblox.cmd verify
```

Usa `edit` durante la escritura y `module` al terminar un módulo. Usa `integration` para obtener un TAP nuevo y compilar el juego. No omitas los controles adicionales del kit original.

En un plan aplicado y aprobado con objetivos numerados desde E01, `kit check --stage 6` exige los IDs Luau de E01 a E06 en `rbx.json` y en el TAP recién ejecutado. En Turno 8 son 61 casos acumulados. También ejecuta formato, análisis, tipos, auditoría y compilación. Con `--json` devuelve las rutas y huellas de los resultados. Si faltan IDs, indica cuáles deben registrarse. La prueba de Studio sigue pendiente. Antes de entregar, conserva el control de evidencias del kit, las partidas reales en Studio y `verify`.
