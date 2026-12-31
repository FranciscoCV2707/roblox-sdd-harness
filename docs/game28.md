# De la idea a una partida comprobada

Empieza por [configurar Herdr y las cuatro cuentas](../README.md#usar-las-cuatro-ia). [El flujo de diseño](game27.md) explica el plan, las rutas, los recursos y la aprobación. Los proyectos nuevos a partir de la versión 28 se crean con `game create`. Los contratos guardados de la versión 27 conservan su huella y su interfaz hasta que revises el plan.

Para los nuevos talleres y el contexto opcional por rol, consulta [la versión 29](game29.md).

## Cuota y turnos

`game doctor` comprueba requisitos locales. Declara la cuota de cada cliente únicamente cuando hayas comprobado la suscripción y desactivado recargas, consumo adicional y saldo de pago. Sin `--included --no-overage` no se abren turnos de IA. `--no-extra-cost` está siempre activo. No hay compra de créditos ni publicación automática. Las cuentas y la facturación dependen de cada proveedor.

| Opción o campo | Interpretación |
| --- | --- |
| `--workers 4` | Máximo de clientes simultáneos. Las dependencias, la disponibilidad y el perfil de recursos pueden reducirlo. |
| `--rounds 2` | Hasta dos correcciones después del primer intento por tarea. Admite 0 a 10. También acota los reintentos del plan. |
| `--max-turns 48` | Techo acumulado por ID. Admite 1 a 10 000. No se reinicia al restaurar o corregir el plan. |
| `budget.reserved` | Encargos registrados, incluidos relevos por cuota y envíos inciertos. Leer una respuesta existente no suma otro turno. |
| `budget.remaining` | Margen local para nuevos encargos. Cada cliente puede consumir distintos tokens y operaciones internas. |

Un plan de un bloque con 20 tareas consume al menos 41 turnos si todo sale bien. Para N bloques con N mayor que uno, el plan requiere al menos 2N + 1 turnos antes de implementar. Cada grupo de implementaciones necesita margen para su revisión. Una negativa por cuota puede consumir parte de ese margen. La rotación entre clientes se detiene al llegar al techo. El informe no mide la cuota real en las plataformas.

El texto original se comprueba antes de cortarlo en fragmentos y los encargos se revisan antes del envío. Si `waiting.source` indica `privacy`, prepara una copia compartible sin secretos, correos ni enlaces y usa un ID nuevo para ese documento. Las rutas locales, el diseño y las respuestas son privados. No los subas a GitHub.

## Recuperación con el mismo ID

Usa `game status mi-juego` y abre `.agent-team/games/mi-juego/Resumen.html`. Comprueba las rutas y casos en `audit.json`. Los fallos de compilación con ruta exacta, errores de ejecución atribuibles a scripts verificados y sondas fallidas se remiten a sus responsables. Se conservan las demás fuentes revisadas y se vuelven a comprobar el conjunto y las evidencias del lugar. Una métrica como `error rate 0` por sí sola no dispara reparaciones.

| Estado | Acción |
| --- | --- |
| `diagnosis_required` | Falta un responsable claro o permiso para corregir. Examina el error y las capturas. Para repetir la prueba local sin abrir agentes, usa `game resume mi-juego --studio-qa`. |
| `stalled` | Se recibió código ya intentado. Se evita otra revisión. Da una indicación distinta con `game repair`. |
| `repair_limit` | Revisa `exhausted` y `stalled`. Puedes elevar `--rounds` con `resume` o `repair`. Para una tarea repetida indica también el cambio. |
| `turn_limit` | Solo amplía `--max-turns` si comprobaste la cuota disponible y el trabajo restante. |
| `models_pending` | Revisa el taller y Blender local. Después usa `game resume`. |
| `waiting` o `blocked` | Revisa los recibos, la sesión y los cupos. Una entrega incierta no se reenvía automáticamente. |

`game repair` prepara una corrección local. Elige un `slug` del contrato y describe el fallo sin datos privados. Omitir los parámetros de límites conserva los anteriores. Solo se aceptan aumentos.

```powershell
.\Roblox.cmd game repair mi-juego --task incubadora --rounds 3 --note "Conecta el evento después de crear el modelo y espera la señal del servidor"
.\Roblox.cmd --power auto game resume mi-juego --included --no-overage --no-extra-cost --studio-qa
```

Para volver a un punto anterior del mismo contrato, conserva completas las carpetas `.agent-team/games/mi-juego` y `build/games/mi-juego`. Cada revisión aprobada y cada compilación guardan un índice local. Restaurar sustituye el avance activo por esa selección y descarta propuestas sin revisar. Escoge la copia más reciente que te sirva. Se comprueban las huellas, se conservan los contadores y se descartan las capturas acreditadas y observaciones humanas. Repite las pruebas. No se restauran proyectos ya verificados ni se cambia de contrato con un turno pendiente.

```powershell
.\Roblox.cmd game checkpoints mi-juego
$copia = Read-Host "ID de 64 caracteres del punto elegido"
.\Roblox.cmd game restore mi-juego --checkpoint $copia
.\Roblox.cmd game status mi-juego
```

Para cambiar los requisitos, [edita una copia de game.plan.json](game27.md#corregir-el-plan) y usa `game revise`. Antes de la entrega puedes hacerlo con el mismo ID. Debes aprobar la nueva huella. Se conservan las tareas con igual identidad, contenido, posición y dependencias compatibles. Cambiar el contexto común, la interfaz o los modelos puede obligar a revisarlas todas.

## Partidas e interfaz

Dentro de `criteria` añade una secuencia `steps` y una sonda `probe` que compruebe el resultado. El siguiente ejemplo presupone un botón propio y un contador que aumenta de cero a uno. Sustituye rutas y referencias por las de tu juego.

```json
{
  "accept": "Al abrir un huevo aparece una mascota en el inventario.",
  "test": "Pulsar el botón y esperar la confirmación del servidor.",
  "mode": "studio",
  "refs": ["S00001"],
  "steps": [{"click":"PlayerGui/Criadero/Abrir"}, {"wait_ms":400}],
  "probe": {"path":"PlayerGui/Criadero/Cantidad","property":"Text","equals":"1"}
}
```

Studio MCP debe ofrecer las herramientas de entrada necesarias. Se prueba el arranque en escritorio y teléfono emulado y se inicia una partida nueva por secuencia y perfil. Cada secuencia necesita una entrada y un cambio comprobable posterior. Las capturas se vinculan a la compilación. Si falta una herramienta o la evidencia, el juego queda pendiente. El clic emulado no garantiza que el gesto funcione en un teléfono físico.

- Máximo de ocho secuencias y ocho pasos por secuencia. Cada espera admite 1 a 2000 ms con 5000 ms acumulados. Usa `click` sobre un control visible, `key` con W, A, S, D, E, F, Q, R o Space, y `probe` para estados intermedios.
- Usa un entorno local de desarrollo de confianza, sin compras ni servicios de producción. Para casos que no puedan observarse automáticamente usa [la prueba manual](game27.md#studio-y-entrega).
- El HUD se revisa por pantalla. Debe cubrir hasta el 20 % estimado y respetar el área segura, los textos y objetivos táctiles de 44 × 44 px. Un menú modal del taller o un ScreenGui de menú con atributo booleano `Menu=true` queda exento de la regla de ocupación.
- Especifica en `art` materiales y motivos concretos como pergamino, píxel, acero o neón. El taller adapta paleta, tipografía, contornos y detalles de `interface`. Comprueba `UI.html` y luego las imágenes de Studio. Una interfaz propia programada sin `interface` tiene su propio estilo.
- Los autores reciben guías locales según la tarea, con hasta 300 tokens estimados de guías por encargo. Se distinguen, entre otras, las tareas de nivel, combate, HUD móvil, controles y persistencia.

## Modelos locales

En el primer bloque del plan puedes añadir `models`. Las posiciones globales del modelo y locales de las piezas usan studs. Este ejemplo define un farol con base, poste y luz.

```json
[
  {"id":"Farol","at":[5,0,4],"parts":[
    {"id":"Base","shape":"block","at":[0,0.2,0],"size":[1.4,0.4,1.4],"color":"#354850","material":"Metal","collide":true},
    {"id":"Mastil","shape":"cylinder","at":[0,1.4,0],"size":[0.24,2,0.24],"color":"#AC7D43"},
    {"id":"Luz","shape":"ball","at":[0,2.9,0],"size":[1,1,1],"color":"#FFE68D","material":"Neon"}
  ]}
]
```

El límite es de 12 modelos, 32 piezas por modelo y 128 piezas en total. `Models.server.luau` monta piezas ancladas bajo `Workspace/GameModels`. Guarda el GLB y la vista previa en `models/<id>` dentro de la compilación. Si ya tienes Blender local, añade `--blender` al crear el juego para obtener también el archivo editable, el GLB terminado, vistas y análisis de forma. Estos archivos permanecen en tu equipo. Para una malla publicada que ya tienes autorizada, usa [el manifiesto de recursos](game27.md#pantallas-y-recursos).
