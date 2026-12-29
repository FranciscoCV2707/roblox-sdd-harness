# Simular el balance opcional de un juego

Omite esta herramienta si el diseño no usa economía. La opción `--demo` se utiliza exclusivamente en la copia del ejemplo creada con `new ../Demo --example sudo-tycoon`.

`python harness.py economy --demo` ejecuta en Lune los módulos reales de pedidos y configuración de la demo. Repite el cobro para comprobar que se rechaza y verifica la compra de Pico. Los segundos corresponden solo al procesamiento. No incluyen el trayecto del jugador o el tiempo de interacción. La plantilla limpia no requiere esos módulos.

```sh
python harness.py economy --config tools/economy/example.json --players 100 --seed 42 --compare --csv
```

La segunda prueba es un modelo hipotético, independiente del juego. Usa enteros, compra cada mejora una vez en el orden indicado, redondea hacia abajo las ganancias y hacia arriba los costes. Al reiniciar pierde el remanente y las mejoras. El bono permanente aumenta de forma lineal y el coste del siguiente reinicio crece de forma compuesta. La duración suma procesamiento y un viaje aleatorio uniforme por pedido. La semilla permite repetir los resultados. No simula decisiones de abandono ni concurrencia.

Compara costes al 80 %, 100 % y 120 % en `build/economy.csv`. P50 indica la mediana por rango y P90 el tiempo en que el 90 % de la muestra completó la vuelta. La salida JSON incluye el retorno en pedidos por mejora y avisos si la mediana sale del intervalo objetivo o la mejora no se amortiza antes del siguiente reinicio según el ritmo actual. Ajusta la configuración en una copia. No modifica el juego, compras reales ni perfiles de Roblox.

## Precios por nivel con Lune

Para un tycoon o simulador con una mejora repetible, empieza con la [curva de ejemplo](../tools/economy/pacing.json). Ejecuta `python harness.py setup` una vez. Después la simulación funciona sin red.

```sh
python harness.py economy --pacing --compare
python harness.py economy --pacing --config tools/economy/pacing.json
```

Cada escenario modela un jugador con ingresos continuos. La mejora añade `incomePerLevel` por segundo. El precio del nivel siguiente equivale a la parte entera de `baseCost × costGrowth ^ niveles adquiridos`. La espera termina al alcanzar el coste exacto. `levels` admite de 1 a 1000 y `rebirth.count` de 1 a 100. Los ingresos iniciales deben ser positivos. Se rechazan curvas que rebasen el rango de enteros exactos de Luau.

- `--compare` usa el 80, 100 y 120 % del precio inicial y el primer requisito de reinicio. El precio mínimo es una unidad. Las tres curvas se calculan en un único proceso de Lune.
- `upgrade_seconds` suma las esperas hasta el nivel máximo sin reinicios. `spikes` señala una espera que duplica o supera la anterior dentro de cada serie.
- `rebirths` aísla el tiempo para reunir cada requisito desde saldo cero a nivel máximo. Aumenta el multiplicador de forma lineal. Si un reinicio elimina niveles hay que modelar la reconstrucción por separado.
- `offline_cap` estima el pago máximo de una ausencia a nivel máximo sin reinicios. No lee perfiles, concede monedas ni activa ventas.

El módulo puro [economy_math.luau](../tools/pacing20/economy_math.luau) y [sus pruebas](../tools/pacing20/test_economy_math.luau) se incluyen sin cambios desde [roblox-simulator-economy](https://github.com/gamedev-skills/awesome-gamedev-agent-skills/tree/07bce98d05ba2a91b191a1e5fc543d9ea53dc6d1/skills/other-engines/roblox-simulator-economy/scripts) bajo [Apache 2.0](../skills/guides20/LICENSE.md). Conserva el [aviso de autoría](../skills/guides20/NOTICE.md) al distribuirlos. El adaptador propio produce JSON y ejecuta la misma aritmética que puedes reutilizar en un ModuleScript del servidor.
