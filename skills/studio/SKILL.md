---
name: rbx-studio
description: Verifica mapas Rojo, escenas y sesiones de juego en Studio.
---
Comprueba en `default.project.json` los servicios de destino y las rutas de los scripts. Respalda los cambios del editor antes de conectar Rojo. Si usas MCP, confirma el identificador del lugar y el estado de simulación antes de actuar.

Abre en Studio el `build/game.rbxlx` recién generado. Pulsa Jugar para observar las instancias creadas en tiempo de ejecución. Reaparece y repite con dos clientes si hay estado compartido. Distingue errores de cliente y servidor en la consola. Registra versión, dispositivo, pasos y resultado en la ficha de `python harness.py studio`.
