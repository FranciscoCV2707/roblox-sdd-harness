# Jugadores simulados en Lune

Ejecuta `python harness.py setup` una vez. Repite una prueba con la misma semilla, reglas y versión del código.

```sh
python harness.py bots --players 16 --rounds 2 --seed 42
python harness.py bots --players 16 --rounds 2 --seed 42 --trace
```

El comando intercala acciones de 1 a 128 perfiles en cada una de 1 a 32 rondas independientes. La semilla va de 0 a 2147483645. La prueba corta a los 60 segundos. Usa únicamente código local de confianza.

## Elegir las reglas del juego

Declara `adapters.bots` en `rbx.json`. La plantilla usa `base` para comprobar la geometría de aparición de `Spawn.centerY`. La demo opcional usa `pico` junto a sus propios módulos de pedidos. Los proyectos de la versión 2.0 sin `adapters` conservan la selección anterior por identificador de prueba. Si no hay un adaptador compatible, la simulación se detiene.

Para probar una carrera, un obby, un puzzle u otro género, configura `"adapters": {"bots": "custom", "studio": "game"}` manteniendo las demás claves del archivo. Escribe un módulo en `tests/luau/Bots.luau` que devuelva una función. Cada llamada representa un jugador en una ronda. Este ejemplo presupone un módulo propio `src/shared/Track.luau` con una función pura `canPass` que acepta únicamente el punto siguiente.

```lua
--!strict
local Track = require("../../src/shared/Track")

type Check = (string, boolean, boolean) -> ()

return function(player: number, round: number, roll: (number) -> number, check: Check)
    local current = roll(5)
    check("avanzar", Track.canPass(player, round, current, current + 1), true)
    check("saltar un punto", Track.canPass(player, round, current, current + 2), false)
end
```

La función recibe dos índices desde 1, un generador determinista `roll(n)` de 1 a n y el verificador `check(acción, observado, esperado)`. Compara booleanos de aceptación o una propiedad observable de tus reglas. Usa de 1 a 64 comprobaciones por recorrido. Para probar aislamiento, conserva estados por jugador en el módulo y reinícialos al cambiar de ronda. Las acciones omitidas o los resultados inesperados hacen fallar la prueba. Los casos de aceptación normales siguen en `tests/luau/run.luau`.

## Interpretar el informe

Lee el resumen JSON o abre `build/bots.json`. El comando retira el informe anterior al iniciar. `completed` cuenta perfiles que finalizaron una ronda y `rejected` cuenta rechazos previstos. Con `--trace`, cada evento incluye índice, ronda, jugador, tipo, resultado y detalle. La simulación usa las reglas programadas en memoria. Comprueba física, red, FPS y entradas reales en la [copia de Studio](studio-test.md).
