# Crear y combinar versiones de un juego en la 24.0.0

Elige **autónomo** para dejar trabajando el equipo sin depender de una sesión externa. Elige **diversidad** si además quieres comparar propuestas originales de otras herramientas. Los dos modos compilan el diseño en proyectos Rojo independientes que comparten un núcleo local. El número de proyectos no indica cuántas IA participaron.

Los ejemplos usan PowerShell en la raíz del juego. En Linux y WSL sustituye `.\Roblox.cmd` por `python3 harness.py`. Haz `setup` una vez para instalar las herramientas locales del proyecto. Para un torneo nuevo elige un identificador de hasta 40 letras minúsculas, números o guiones, comenzando por una letra. Cada torneo ocupa también el ID de `variants`. Conserva ese ID para consultar o reanudar.

## Dejarlo trabajando en local

```powershell
.\Roblox.cmd tournament run cocina --design examples/venues/restaurant.json --count 6 --autonomous --auto-collect --auto-merge --auto-fix --no-extra-cost
.\Roblox.cmd tournament audit cocina
.\Roblox.cmd tournament visual cocina
```

El último comando muestra las copias que necesitaría abrir para la [prueba visual](visual24.md). No arranca Studio. Para una revisión de dos versiones con el editor ya preparado, usa `.\Roblox.cmd tournament visual cocina --slots a final --open --execute`. La simulación multijugador local no demuestra el funcionamiento en dispositivos reales.

- Usa `--design PROMPT-MAESTRO.md` o un JSON compatible con [las recetas de producción](contract.md). Para prototipos puedes sustituir el diseño por `--query "Restaurante cooperativo para cuatro"`. El intérprete de texto usa reglas y admite un catálogo de mecánicas. Revisa los requisitos que quedaron sin representar antes de dar el juego por terminado.
- En un documento extenso incluye una sola receta JSON en un bloque de Markdown etiquetado `roblox`. El archivo puede ocupar hasta 16 MiB y la receta hasta 256 KiB. Si el documento supera 256 KiB solo se compila ese bloque. Se conserva la huella del documento completo. No se envía el documento a los proveedores.
- `--count auto` adapta el número de proyectos de 3 a 6 al perfil de recursos. También puedes fijar `3`, `4`, `5` o `6`. Se compila en serie. `--clients 2` hasta `--clients 8` selecciona los participantes de la simulación. `--git` conserva revisiones locales de los lugares. No hace push.
- `--private` y la política de confidencialidad bloquean las solicitudes externas. Sin objetivo público, el modo de diversidad también trabaja en local. No hace falta activar ninguna integración para obtener una entrega.

## Comparar otros autores

Usa una sesión aislada por autor y únicamente la parte de la idea que autorizas compartir. `--brief` y cada `--accept` deben ser líneas de lenguaje natural sin código, enlaces ni credenciales. El harness añade un enfoque distinto a cada encargo. Ninguno recibe las otras propuestas por el puente. Las aplicaciones externas conservan los permisos que les hayas concedido en tu equipo.

```powershell
.\Roblox.cmd tournament run feria --design examples/venues/restaurant.json --count 6 --diversity --brief "Atiende un restaurante en equipo" --accept "Dos jugadores no pueden cobrar la misma mesa" --wait 3600 --fallback
```

La opción `--max-diversity` equivale a `--diversity`. Mientras espera, usa otra terminal para consultar `.\Roblox.cmd tournament status feria` y conectar solo los autores que vayas a utilizar. Si prefieres revisar las letras antes de conectar, omite `--wait 3600 --fallback` en la primera orden. El proceso devuelve `waiting` y puedes arrancar el vigilante después con `.\Roblox.cmd tournament watch feria --seconds 3600 --fallback`.

| Plaza con seis | Autor previsto | Trabajo de esa plaza |
| --- | --- | --- |
| A | Codex | Turno nativo opcional. Si falta autorización o cuota, se genera en local. |
| B | Claude Code | Un turno nativo independiente sujeto a los mismos controles. |
| C | OpenCode Go | El cliente conectado escribe el XML o los scripts Luau en su proyecto vacío. |
| D | PromptBlox | El cliente usa el MCP del proveedor para crear una propuesta y descargar el XML en la ruta asignada. |
| E | RoPilot | El cliente utiliza el proyecto aislado o la copia de Studio vinculada. |
| F | Rebirth | Tú inicias el encargo desde su plugin y confirmas que terminó. Studio guarda la copia en la bandeja. |

Con tres plazas en diversidad corresponden A a PromptBlox, B a RoPilot y C a Rebirth. Con cuatro se añade OpenCode al principio y con cinco también Claude. Para cambiar la asignación usa, por ejemplo, `--author c=local --author f=local` en el torneo de seis. El autor `local` se puede repetir. Cada proveedor externo admite como máximo un encargo por torneo. Comprueba siempre `jobs` antes de elegir una letra.

### Turnos nativos opcionales

Antes de usar clientes verifica que el plan incluye el trabajo, desactiva los cargos por excedente y retira las variables de facturación por API. Los turnos nativos requieren un proyecto con su [plan](gameplan.md) aplicado y aprobado cuando el proyecto lo exige. Declara solo la cuota que hayas comprobado. La declaración caduca y no consulta el saldo remoto.

```powershell
.\Roblox.cmd team quota --agent codex --state included --minutes 30
.\Roblox.cmd team quota --agent claude --state included --minutes 30
.\Roblox.cmd tournament run equipo --design examples/venues/restaurant.json --autonomous --count 3 --brief "Restaurante cooperativo con reinicio" --native --included --no-overage
```

Esto autoriza hasta una respuesta XML por cliente disponible, en una carpeta temporal sin acceso a herramientas del juego. Un cliente puede agotar su ventana de salida, responder con XML incompleto o fallar. Una respuesta incierta se sustituye por trabajo local sin reintento automático. Revisa el consumo de la cuenta antes de iniciar otro torneo. Se conserva `sent` en nulo si hubo una interrupción que impide confirmar el resultado.

### Puente MCP y plugin de Studio

1. Consulta la [configuración por cliente](connect24.md). El servidor `tournament-mcp` es local y se limita a una plaza. El cliente necesita tener disponible el servicio correspondiente. El puente no instala ni configura el MCP de un proveedor.
2. En la sesión de esa plaza solicita al agente que consulte `tournament_status`, tome una sola tarea con `tournament_task`, cree el juego desde cero en su destino y llame a `tournament_finish` solo cuando haya terminado. Con PromptBlox, detén el encargo si no puede descargar el proyecto en la ruta local. En RoPilot declara las Actions incluidas y elige el destino antes de pedir la tarea.
3. Para Rebirth sigue [la guía de la copia de Studio](studio24.md). La reserva prepara una consigna para el plugin. Solo el usuario opera la interfaz de Rebirth. El guardado con MCP comprueba el identificador de la ventana y el marcador local. Si Studio no ofrece guardado por MCP, conserva el archivo de la copia y usa la recuperación documentada.
4. El vigilante valida las entregas completas bajo bloqueo. No se requiere mover archivos ni usar `authors receive`. Un XML colocado directamente en la bandeja sin el recibo de la sesión se rechaza. Los tiempos de espera no cancelan operaciones ya iniciadas en otras aplicaciones.

## Reanudar, comprobar y recuperar

| Situación | Operación |
| --- | --- |
| Ver plazas pendientes y motivo del reemplazo | `tournament status feria` |
| Volver a leer las entregas disponibles | `tournament resume feria` |
| Terminar ahora con alternativas locales para las pendientes | `tournament resume feria --collect --fallback` |
| Esperar hasta un día y luego completar en local | `tournament watch feria --seconds 86400 --fallback` |
| Revisar antes de fusionar | Inicia con `--no-auto-merge`. Al llegar a `built` usa `tournament resume feria --merge`. |
| Reservar la lectura para una orden explícita | Inicia con `--no-auto-collect`. Usa `resume feria --collect` dentro de `tournament` antes de cerrar la ronda. |
| Conservar un error de integración para diagnosticarlo | Inicia con `--no-auto-fix`. La corrección habitual descarta un cambio fallido y conserva la última selección válida. |
| Validar archivos, fuentes, informe y reproducción del XML | `tournament audit feria` |

La espera admite de 0 a 604800 segundos. Sin `--fallback`, las plazas pendientes se conservan después del plazo. Con `--fallback` y sin espera, la sustitución es inmediata. Un resultado tardío no reemplaza la entrega cerrada. Si la energía o la red fallan, vuelve a ejecutar `resume`. El programa reutiliza la copia del diseño y comprueba las huellas de las compilaciones almacenadas. Ante cambios en los originales o en los archivos de salida se detiene. Conserva los archivos y usa un ID nuevo para una ronda distinta.

## Qué abrir al terminar

Busca `phase` igual a `done`. En PowerShell puedes leer las rutas así.

```powershell
$r = .\Roblox.cmd tournament status cocina | ConvertFrom-Json
$r.result
Invoke-Item $r.result.summary
```

- `result.summary` abre `Resumen.html` con la selección por pieza, los aportes y los enlaces a la entrega.
- `result.export` apunta a `Juego.rbxlx`. Abre una copia en Studio.
- `result.bundle` apunta a `Versiones.zip` con los proyectos locales y la versión final. `result.board` abre la comparación local en HTML. `result.selection` indica la procedencia de cada pieza.
- `result.report` contiene las señales de los aportes externos, las decisiones de la segunda ronda, las pruebas y los puntos pendientes. `donor_count` indica cuántas entregas externas válidas se pudieron comparar. `jobs` muestra cuáles faltaron y por qué.
- [La síntesis](synthesis24.md) intenta reproducir las preferencias observables con módulos propios compatibles. Un sistema externo sin equivalente queda pendiente de implementación. La carpeta privada `.agent-team/tournaments/` conserva los XML en cuarentena, sus huellas, los borradores y los puntos de recuperación. Evita compartirla.

## Cuotas y publicación

El límite de gasto adicional autorizado siempre es cero. `--no-extra-cost` es explícito y no existe una opción para permitir pagos en estos comandos. No se compra crédito, se contrata un plan ni se publica en Roblox. Un turno que autorices puede consumir la cuota de tu plan o una reserva de la herramienta. El harness no controla la facturación de servicios externos. Si no puedes confirmar el cupo y bloquear los cargos, usa el modo autónomo sin `--native`.

Las reservas de RoPilot y Rebirth son locales y no se devuelven automáticamente por un fallo o por vencimiento. Revisa y concilia el registro con el consumo real. Consulta [presupuesto](presupuesto19.md), [privacidad](privacidad19.md) y [derechos de uso](variantes19.md). Los resultados técnicos no certifican licencias, estabilidad de red, accesibilidad, diversión ni autorización para publicar.
