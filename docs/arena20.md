# Comparación de arenas

El taller genera un proyecto Rojo por mapa y conserva el juego original. La simulación y la comparación usan Python. La compilación requiere las versiones de Lune y Rojo de `python harness.py setup`. Los comandos funcionan sin servicios externos, cuentas, plugins o reservas de créditos.

```sh
python harness.py gamekit simulate --seed 42 --size 15 --units 4 --style forest
python harness.py gamekit compare --seed 42 --units 4 --max-parts 200
python harness.py --power eco gamekit build ensayo --seed 42 --units 4 --four
```

En Windows cambia `python harness.py` por `.\Roblox.cmd`. Para trabajar sin compiladores añade `--source-only` al último comando. Si repites el ensayo, elige otro ID para conservar las ediciones.

## Cómo leer los resultados

Abre `build/gamekit/ensayo/comparison.html` para ver los muros, las posiciones iniciales y las cifras de cada alternativa. El informe `report.json` conserva la semilla de cada mapa, el criterio que lo bloqueó si lo hubiera y el resultado de compilación. `place` apunta a la arena recomendada. Encontrarás las fuentes de Rojo debajo de A, B, C y D. Prueba una copia según [los controles del juego](gamekit20.md).

- `simulate` predice una ronda sin intervención humana. La prueba de Lune reproduce la ronda sobre la misma cuadrícula y verifica el resultado, el movimiento, los disparos y los supervivientes. Otro caso comprueba permisos de disparo.
- `compare` genera cuatro mapas con semillas consecutivas. Tras 2147483647 vuelve a cero. Para comparar usa diez fases de combate por mapa con la misma distribución de obstáculos. Son todas las combinaciones de dos órdenes de iniciativa y cinco patrones de acierto del simulador. El informe conserva la ronda base en `metrics` y los diez resultados agregados en `outcomes`.
- `build` genera A. Con `--four` genera las cuatro y ejecuta Lune y Rojo secuencialmente por cada candidata válida. Una falla de compilación cancela el lote sin dejar una entrega parcial. `--source-only` deja las pruebas y la compilación pendientes.
- Se excluye un mapa si rompe la conectividad, rebasa `--max-parts` (300 por defecto) o las diez rondas empatan. La clasificación prioriza menos empates, menor diferencia de victorias y menos piezas, en ese orden. En empate exacto conserva la primera letra. Si todas fallan, `compare` muestra los motivos y `build` se detiene.

Estas rondas permiten encontrar rutas y ventajas de un bando. No miden diversión, FPS, latencia ni equilibrio con personas. La cifra de piezas excluye efectos temporales. Usa el mismo estilo, tamaño y número de unidades para aislar el efecto del diseño del mapa y cambia un parámetro por ensayo. Prueba después el mapa elegido con dos clientes y en pantalla pequeña.

## Relación con el resto del harness

El taller compara geometría conservando el mismo combate. Para combinar mapas, mecánicas e interfaces de juegos compatibles sigue [las variantes de producción](variantes19.md). Las arenas se conservan como proyectos independientes, sin sustituir las fuentes de ninguna campaña ni modificar el presupuesto de un proveedor. Las fichas `game-ai`, `ai-behavior-trees-utility-ai`, `camera-systems`, `game-feel` y `fps-shooter` también están disponibles para juegos propios.
