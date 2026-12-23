# Cómo verificar una entrega

La comprobación portátil es `python harness.py verify`. Usa `bash scripts/harness check --fresh` para la revisión completa de especificaciones y coordinación en Git. En la plantilla Python comprueba también los casos de la herramienta y los recursos de ejemplo. El plan de Luau en `rbx.json` evita que una salida sin pruebas o con un caso obligatorio eliminado pase por verde.

| Regla de la demo | Evidencia automática en tests/luau/run.luau |
| --- | --- |
| Estado inicial | PICO-R1 |
| Orden y rechazo de estaciones | PICO-R2 |
| El primer proceso de la PC dura 4 s | PICO-R3 |
| Una única entrega por pedido | PICO-R4 |
| No comprar a Pico con 20 | PICO-R5 |
| Saldo 0, ventas 30 y una sola compra | PICO-R6 |
| Aislamiento de dos estados en memoria | PICO-R7 |

## Ficha de la partida

Ejecuta `python harness.py studio` después de `verify`. Abre el JSON cuya ruta devuelve. Conserva las huellas y las instrucciones. Escribe un alias en tester, el equipo en device y lo que viste en observed para cada prueba. Solo cuando un caso pase, cambia su passed a true. Revisa el archivo mediante `python harness.py evidence build/studio-XXXXXXXXXXXX.json` usando la ruta real. Otra sesión de la misma compilación crea una ficha con sufijo único sin reemplazar la anterior. Los datos viven en build y no se suben a Git.

La herramienta comprueba que la ficha corresponde al código, al plan y al lugar verificados. No controla Studio ni acredita por sí misma una observación. Para compartir resultados, añade un resumen sin datos personales a progress/. Repite la partida si el lugar ha cambiado.

## De una propuesta a su implementación

1. Selecciona una tarea en feature_list.json. En la demo RBX-001 corresponde a specs/pico-rutas/. Lee las reglas y cambia lo necesario antes de aceptar.
2. El responsable revisa docs/product.md y docs/stack.md. Si acepta, cambia el estado de cada uno a approved y marca y fecha su casilla. Haz lo mismo con docs/visual-direction.md para el trabajo visual. No se han preaprobado decisiones.
3. Para la tarea elegida, aprueba con fecha requirements.md y cambia su estado a approved. Pon la tarea en spec_ready en feature_list.json. Mantén en STATUS.md el contador de tareas terminadas y el total. Guarda esas decisiones en un commit de tu rama.
4. Desde la copia principal usa `bash init.sh --harness-only`, y si usas Herdr, `bash scripts/harness team plan`. Solo deben avanzar las tareas con sus dependencias listas. Para la ejecución consulta integraciones.md.
5. Al cerrar, revisa la trazabilidad, las pruebas y la evidencia de los requisitos en Studio. Las casillas son una convención de trabajo. Para exigir firmas de Git consulta la opción APPROVERS de la guía de verificación.

La ficha incluye mediciones concretas. Consulta [pruebas de dos clientes](studio-test.md) para los valores, la copia de QA y sus límites.
