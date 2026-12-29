# Arena táctica local

En esta plantilla eres artillero de una brigada que avanza por sí sola. Puedes cambiar de unidad, tomar el control de la mira y disparar para abrir una ruta. Gana la primera brigada que llegue a la base contraria o elimine a los rivales. Hay empate tras 120 turnos. La próxima ronda empieza automáticamente.

## Primera prueba

```sh
python harness.py gamekit simulate --seed 42 --size 15 --units 4 --style forest
python harness.py gamekit build practica --seed 42 --size 15 --units 4 --style forest --four
```

Abre una copia de `build/gamekit/practica/A/game.rbxlx` en Roblox Studio y pulsa **Jugar**. Consulta [comparación de arenas](arena20.md) para revisar las otras tres. Usa `--source-only` al construir si solo quieres las fuentes. Cada proyecto se genera con sus propios archivos de Rojo. La simulación en Python funciona sin Studio, modelos externos ni proveedores de pago.

| Acción | PC | Mando | Táctil |
| --- | --- | --- | --- |
| Disparar | Clic en el rival o espacio en la mira | R2 | Tocar el objetivo |
| Apuntar | Arrastrar con botón derecho al hombro o en primera persona | Palanca derecha | Arrastrar |
| Cambiar de cámara | C | Y | Botón de cámara |
| Siguiente unidad viva | Q | X | Unidad |
| Reducir efectos | R | B | Efectos |
| Silenciar | M | L1 | Sonido |

En vista táctica, el contorno amarillo identifica a tu artillero. Las otras dos cámaras siguen su avance. La del hombro acorta la distancia ante obstáculos. Si la unidad cae, pasas a otra de tu equipo. Al reducir efectos se desactivan el retroceso visual, los trazos y las partículas. El indicador de acierto sigue disponible.

## Cómo adaptar el proyecto

- **Terreno.** Usa un tamaño impar entre 9 y 31, entre 1 y 10 unidades por lado y una semilla de 0 a 2147483647. Cada casilla mide 10 studs. El generador refleja los muros con un giro de 180 grados, reserva las dos franjas de aparición y descarta obstáculos que dejen alguna casilla libre aislada. Guarda la configuración y la semilla para repetir el recorrido.
- **Arte.** `forest`, `desert` y `arctic` cambian el suelo, las paredes, los remates y la iluminación. Se conservan los colores de equipo. Los modelos son piezas geométricas sencillas. Al sustituirlas conserva el pivote, la silueta visible desde arriba y las dimensiones de impacto. El presupuesto máximo actual es de 265 piezas persistentes para el escenario y los dos equipos.
- **IA.** `src/server/Battle.luau` elige objetivos por distancia, salud, cobertura y objetivo compartido. Comprueba la visibilidad incluso al pasar por una esquina. Si no ve un rival a diez casillas de distancia Manhattan, avanza hacia la base enemiga siguiendo el mapa de distancias y favorece posiciones junto a un muro. La cobertura reduce el daño en ocho puntos. El orden de iniciativa alterna en cada turno.
- **Disparo manual.** `src/server/Arena.server.luau` asigna equipo y valida fase, frecuencia, unidad, vida y dirección. Hay una espera de 0.35 segundos por jugador. El servidor calcula la intersección desde el artillero hasta 100 studs. Una pared o un compañero pueden bloquear el tiro. Cada impacto manual resta 42 puntos antes de descontar cobertura.
- **Presentación.** `src/client/Controls.client.luau` maneja las entradas, el encuadre y la señal de impacto. Da prioridad al acierto propio y limita los trazos ajenos a seis por ventana de 250 ms. La señal usa un sonido empaquetado con el cliente de Roblox. Comprueba su reproducción en los dispositivos objetivo.

Esta plantilla independiente desactiva la aparición de avatares para controlar las unidades desde la cámara. Para aprovechar sus reglas en un juego existente, separa `Battle.luau` y los datos de `src/shared/Config.luau`. Conserva el controlador de personajes de tu proyecto. Las rutas de la cuadrícula son para unidades que avanzan por casillas.

## Evidencia y límites

El archivo `simulation.json` describe una partida de bots sin entrada humana. `path_length` cuenta pasos mínimos entre bases. `reachable_pct` y `cover_pct` usan como denominador las casillas libres. `parts_estimate` excluye efectos temporales, HUD y recursos que añadas después. Ni el tiempo de proceso ni el número de piezas miden los FPS del dispositivo.

Desde la carpeta del proyecto exportado puedes repetir `lune run tests/luau/run.luau` y `rojo build default.project.json -o prueba.rbxlx`. El primer caso verifica ocupación, resultado, tiempo en turnos, disparos, aciertos y supervivientes contra la referencia de Python. El segundo comprueba que las unidades eliminadas, rivales o inexistentes no puedan disparar y que la partida concluida rechace órdenes.

En Studio prueba **Servidor y clientes** con dos jugadores. Comprueba que cada uno vea asignada una brigada distinta, que un disparo detrás del muro no reduzca la vida, que la cámara encuentre un sustituto al perder una unidad y que se reinicie la ronda. Repite en móvil con los efectos reducidos. Registra el dispositivo, semilla, controles y resultado observados. El informe inicial conserva `studio_verified: false`.
