# Entrega del juego con la versión 4

## Ver los tres ejemplos

Con las herramientas de la plantilla instaladas, ejecuta `python harness.py factory examples`. Crea tres proyectos temporales desde los planes de referencia y verifica cada uno con la batería del propio proyecto. Ejecuta también la simulación de reglas. Guarda los lugares normales en `build/examples/` y las huellas, las pruebas y los límites de la simulación en `report.json`. Los lugares contienen los scripts del juego, sin el controlador de QA, la tienda ni aprobaciones de titular.

| Archivo | Cómo iniciar en Roblox Studio |
| --- | --- |
| `obby.rbxlx` | Abre el archivo y pulsa Jugar. Salta en orden hasta la quinta isla y repite el recorrido. |
| `creativo.rbxlx` | Usa un solo cliente. Acepta el aviso, coloca una baldosa y prueba deshacer y la vista panorámica. |
| `cooperativo.rbxlx` | En la prueba de servidor y clientes inicia dos clientes. Cada buzo comparte su símbolo y confirma el que recibió. |

Tienes también `rules` para las siete pruebas Luau y `stress --rounds 500 --seed 0 --json` para la [simulación repetible](stress.md). Estos dos comandos prueban las plantillas incluidas. Usa `verify` para el código del juego que estás desarrollando.

## Entregar un proyecto

1. Crea una carpeta mediante `new`, instala las herramientas y prepara el [plan](gameplan.md). Revisa su contenido, aplica los cambios y autoriza su huella con `plan approve --digest HUELLA` si estás de acuerdo.
2. Si usas uno de los tres planes intactos en un proyecto limpio, revisa `playable --json` y usa `factory build --install HUELLA` una sola vez. Compila las mecánicas completas del ejemplo. En ejecuciones posteriores utiliza `factory build`.
3. Para un diseño propio, registra el proyecto en un repositorio de Git independiente. Define las rutas de cada archivo y los protocolos de red en el plan. Usa [blueprint](blueprint.md) para revisar el lote y sus pruebas. Revisa la [configuración de cuentas y cuotas](crew.md). Comprueba `crew doctor`, `crew start` y `cycle` antes de enviar solicitudes.
4. Si quieres ejecutar el lote autorizado, inicia Herdr en la misma máquina y sesión. Ejecuta `factory build --execute --session roblox --workers 2 --rounds 3`. Este modo usa los [ciclos acotados](cycle.md), integra solo los cambios aceptados, verifica la compilación y vuelve a calcular pendientes. Con `factory build` sin opciones se omite el envío a agentes. No mezcles el instalador de ejemplos y el equipo de IA sobre la misma base de trabajo.
5. Abre `build/HANDOFF.md` para saber qué quedó listo y qué probar en `build/game.rbxlx`. El informe JSON incluye la huella del lugar, los criterios, los bloqueos y, si existe, la captura de arranque correspondiente. Los ejemplos instalan además `build/rehearsal.rbxlx`. Faro prepara también `build/studio-test.rbxlx`. Usa [los ensayos de Studio](rehearsal.md) en las copias de QA. Repite la preparación si vuelves a compilar.
6. Registra una observación con `factory feedback RBX-002-R1 "El panel tapa la pista cuando giro el teléfono"`. Se guarda como propuesta local en `build/feedback/`, con el procedimiento original y las rutas potencialmente afectadas. Revisa el cambio antes de convertirlo en una modificación del plan.
7. Ejecuta `factory check` para actualizar el informe de la revisión verificada. Se requiere que estén presentes los archivos del plan y registradas las pruebas Luau. Esto habilita la prueba humana, sin certificar que se hayan implementado las reglas de manera satisfactoria.

## Antes de vender

Revisa la [procedencia de los recursos](rights.md) y, si el diseño lo permite, la [tienda](shop.md). Las pruebas de recibos se ejecutan localmente cuando está instalada. Revisa el catálogo, los precios, la titularidad de las experiencias y los requisitos de publicación de tu cuenta. Completa la trazabilidad de las tareas y la [ficha de Studio](delivery.md) para esa misma revisión.

`factory check --commercial` exige que coincidan el lugar, las evidencias, los derechos declarados y el resultado de la tienda cuando existe. Cualquier pendiente produce código 1. Repetir la verificación puede requerir renovar las evidencias. El estado de candidato comercial no habilita ventas, publica en Roblox ni garantiza ingresos o derechos de terceros. La plantilla conserva la decisión final del titular.


## Activos 3D registrados

A partir de 5.0.0 revisa [el taller de arte](art.md) antes de la entrega comercial. Los bloqueos de art status --studio se agregan a commercial_gaps. El informe JSON muestra las revisiones vigentes en art. El estado playtest permite seguir probando. El registro de arte revisa únicamente los encargos declarados y complementa el control general de licencias.
