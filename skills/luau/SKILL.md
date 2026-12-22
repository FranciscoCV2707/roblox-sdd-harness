---
name: rbx-luau
description: Escribe módulos Luau tipados y separa el dominio del motor.
---
Usa `--!strict` y tipos explícitos para estado, configuración y resultado. Crea una tabla de estado por jugador. Evita compartir tablas mutables entre sesiones a través del valor de retorno de `require`.

Aísla la regla en una función que reciba el instante y sus dependencias. Resuelve los rechazos antes de mutar y completa la transición sin ceder el hilo. Mantén las conexiones y el acceso a instancias en el adaptador del motor. Desconecta los eventos al retirar el objeto. Prueba dos estados intercalados y revisa con `python harness.py typecheck`.
