---
name: rbx-pruebas
description: Reproduce fallos y cubre reglas con Lune y pruebas de integración.
---
Escribe un caso por requisito con estado inicial, acción y resultado observable. Para reglas temporales inyecta un reloj y prueba antes, justo en el límite y después. Comprueba el estado completo al rechazar y al repetir una operación.

En Luau enlaza el identificador de `rbx.json` con una aserción real en `tests/luau/run.luau`. Emite la línea TAP al pasar el caso y ajusta el plan total. Ejecuta `python harness.py test`. Reserva para Studio las comprobaciones de física, entrada y replicación. Guarda por separado el resultado observado en cada entorno.
