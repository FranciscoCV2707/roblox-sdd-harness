# Escenarios con piezas de Roblox

Desde la raíz del juego, elige una carpeta nueva para cada resultado. El generador usa Python sin complementos ni servicios de pago.

```sh
python harness.py scene create "Cyber cafe retro"
python harness.py scene create "Centro de datos" --stations 12 --seed 25 --out build/racks
python harness.py scene create "Piso 3" --layout arcade --stations 4 --out build/arcade
```

El título orienta la distribución. Palabras como `rack` y `servidor` eligen la sala de servidores. `arcade` o `maquinita` eligen las recreativas. El resto usa el ciber. Para forzar un diseño admite `--layout cafe`, `--layout server` o `--layout arcade`. La semilla varía los indicadores de los equipos. El número de estaciones, entre 1 y 48, determina las filas, las columnas y el tamaño del local.

## Resultado

- `build/scene/scene.rbxmx` contiene un modelo de Roblox con un grupo para la sala y otro para cada estación. Todas las piezas son bloques anclados y solo las piezas grandes tienen colisión. No contiene código, compras ni recursos en la nube.
- `build/scene/preview.svg` muestra la sala en perspectiva isométrica sin el frente ni el muro derecho. La imagen es una aproximación geométrica para revisar la distribución.
- `build/scene/scene.json` describe el diseño y cada pieza con tamaño y centro en studs, función de color, material y colisión. Los 12 triángulos por bloque son una aproximación geométrica para planificar.

## Revisión

Inserta el archivo de modelo en una copia local de Studio o monta su ruta con Rojo en una propiedad de Workspace. El piso termina en Y = 0 y el acceso se abre hacia +Z. Revisa el recorrido con un avatar, la separación del mobiliario y el costo de mostrar la sala completa. Mueve el grupo si se superpone al mapa. Estas piezas son decorativas. No sustituyen las estaciones interactivas del ejemplo ni crean lógica de juego o puntos de aparición.
