# Simular el balance opcional de un juego

Omite esta herramienta si el diseño no usa economía. La opción `--demo` se utiliza exclusivamente en la copia del ejemplo creada con `new ../Demo --example sudo-tycoon`.

`python harness.py economy --demo` ejecuta en Lune los módulos reales de pedidos y configuración de la demo. Repite el cobro para comprobar que se rechaza y verifica la compra de Pico. Los segundos corresponden solo al procesamiento. No incluyen el trayecto del jugador o el tiempo de interacción. La plantilla limpia no requiere esos módulos.

```sh
python harness.py economy --config tools/economy/example.json --players 100 --seed 42 --compare --csv
```

La segunda prueba es un modelo hipotético, independiente del juego. Usa enteros, compra cada mejora una vez en el orden indicado, redondea hacia abajo las ganancias y hacia arriba los costes. Al reiniciar pierde el remanente y las mejoras. El bono permanente aumenta de forma lineal y el coste del siguiente reinicio crece de forma compuesta. La duración suma procesamiento y un viaje aleatorio uniforme por pedido. La semilla permite repetir los resultados. No simula decisiones de abandono ni concurrencia.

Compara costes al 80 %, 100 % y 120 % en `build/economy.csv`. P50 indica la mediana por rango y P90 el tiempo en que el 90 % de la muestra completó la vuelta. La salida JSON incluye el retorno en pedidos por mejora y avisos si la mediana sale del intervalo objetivo o la mejora no se amortiza antes del siguiente reinicio según el ritmo actual. Ajusta la configuración en una copia. No modifica el juego, compras reales ni perfiles de Roblox.
