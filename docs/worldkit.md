# Rondas modulares y jugables

[Ejemplo de diseño](../examples/production/ruta.md) · [Reglas del servidor](../tools/worldkit/Rules.luau)

El constructor escribe un proyecto Rojo independiente, con código Luau en `src`, pruebas ajenas al lugar en `tests/luau` y configuración en `src/shared/Config.luau`. La ruta recorre de 1 a 128 estaciones, en orden. Cada jugador puede seguir su propia ronda. En modo cooperativo todos comparten el progreso de un servidor. La capacidad de jugadores se configura también en Roblox.

Cada objetivo tiene un identificador, un rótulo y una acción. `count` pide de 1 a 30 acciones. Al terminar el objetivo, se descuenta `cost` de los materiales, se suman los materiales `grant` y se anotan los puntos `reward`. La validación impide que una estación necesite más recursos de los que se pueden conseguir hasta ese momento. Los puntos de una ronda se reinician tras la victoria, con una espera configurable de 1 a 300 segundos. Las recompensas de perfil las gestiona el adaptador de persistencia solo para quienes participaron en el objetivo. En cooperativo la victoria se acredita a quienes realizaron al menos una acción válida en la ronda y siguen en la partida. Quien ayudó en objetivos anteriores conserva la victoria sin cobrar otra vez. En el reinicio se asignan posiciones distintas a los miembros del equipo.

| Acción | Interacción |
| --- | --- |
| `collect`, `quest`, `trade` | Recoger, entregar o intercambiar mediante la acción cercana de Roblox. Combina costes y entregas para diseñar cadenas de misiones. |
| `craft`, `build` | Mantener la acción para transformar materiales. Al terminar una construcción aparece una torre durante la ronda. |
| `dialogue` | Interactuar con un personaje y mostrar `line` en el HUD. |
| `combat` | Acercarse y golpear al guardián, que inflige daño periódico mientras el jugador esté cerca. |
| `race` | Alternar la meta y la placa de retorno. El servidor comprueba la posición. |
| `drive` | Subir al vehículo y acelerar por un circuito guiado. Cada vuelta completa cuenta. Saltar permite bajarse. |
| `survive` | Permanecer dentro de la zona durante intervalos de un segundo. |
| `puzzle`, `stealth` | Activar la señal o cruzar durante la ventana indicada en el HUD. |

El servidor comprueba vida, distancia, sesión, estación activa, tiempo y materiales. El control de conducción transmite solo la intención de acelerar. El servidor valida ocupante, frecuencia y caducidad de la entrada y calcula el desplazamiento y las vueltas. La progresión la transmite mediante atributos del jugador. El HUD señala la siguiente meta y los botones de proximidad se adaptan a los controles disponibles.

Estas mecánicas son componentes de un recorrido secuencial. Una simulación de conducción libre, un inventario con tipos distintos, un mundo abierto o una conversación ramificada necesitan sus propios módulos. Revisa estos límites con el diseño antes de entregar.

Desde el proyecto generado, ejecuta `lune run tests/luau/run.luau` y `rojo build default.project.json -o juego.rbxlx` con las herramientas preparadas. Los cinco casos de reglas prueban recorridos completos, acciones inválidas, aislamiento, reinicio y falta de materiales. Abre una copia local en Studio para comprobar física, entradas, reproducción de audio y sincronización real.
