# Crear el plano de cualquier juego

Primero identifica las zonas, recorridos y alturas que pide el plan. Si aún no hay geometría definida, crea una plataforma neutra de 80 × 80 studs, con la superficie a la altura cero.

```sh
python harness.py scene create "Mapa principal"
python harness.py scene audit build/scene
python harness.py panel --html
```

El título solo nombra el modelo. La distribución inicial se llama `graybox`. Elige una carpeta nueva para cada resultado.

## Definir zonas propias

Guarda el siguiente ejemplo como `zonas.json`. Contiene dos plataformas y una señal. Puedes cambiar o ampliar estos bloques para un circuito, un bosque, una arena o cualquier otro escenario.

```json
{
  "zones": [
    {
      "name": "Punto de partida",
      "parts": [
        {"name": "Puente", "position": [0, -0.5, 0], "size": [8, 1, 12], "role": "floor"}
      ]
    },
    {
      "name": "Isla",
      "origin": [0, 2, 13],
      "parts": [
        {"name": "Base", "position": [0, -0.5, 0], "size": [10, 1, 10]},
        {"name": "Luz", "position": [0, 2, 0], "size": [1, 4, 1], "role": "signal", "collidable": false}
      ]
    }
  ]
}
```

```sh
python harness.py scene create "Islas" --zones zonas.json --out build/islas
python harness.py scene audit build/islas --zones zonas.json
python harness.py scene style build/islas --palette eclipse --out build/islas-noche
python harness.py performance build/islas-noche/scene.json --target low
python harness.py panel --html --scene build/islas-noche
```

- Las listas de tres números indican X, Y y Z en studs. Cada posición representa el centro del bloque respecto a `origin`. El origen se omite cuando vale `[0, 0, 0]`.
- Define nombres únicos para las zonas y para las piezas de cada zona. Los nombres admiten de 1 a 64 caracteres visibles.
- El tamaño de cada lado admite entre 0.05 y 2048 studs. La herramienta limita las posiciones a ±100,000 studs, el número de zonas a 128 y los bloques a 1,200 por archivo.
- La colisión está activa por defecto. Cada pieza usa el rol de color `surface` salvo que definas otro de la [paleta](scene-style.md). El rol `signal` usa Neon.
- La receta se conserva en la escena. La auditoría con `--zones` también comprueba que siga coincidiendo con el archivo de diseño. Si cambias una posición o un nombre, regenera la escena.

## Archivos resultantes

- `scene.rbxmx` contiene modelos de Roblox por zona y bloques anclados. Solo hay geometría, sin código ni interacciones.
- `preview.svg` muestra una proyección isométrica aproximada. Comprueba espacios, pendientes y recorridos en Studio con el avatar objetivo.
- `scene.json` describe los parámetros de diseño y las piezas exportadas. La estimación de 12 triángulos por bloque ayuda a calcular el [presupuesto](performance.md).

Inserta el modelo en una copia de Studio o monta su ruta en Workspace con Rojo. El comando deja el archivo en disco. No publica ni reemplaza el lugar de trabajo.

## Ejemplos opcionales

```sh
python harness.py scene create "Sala" --layout cafe --stations 6 --out build/sala
python harness.py scene create "Centro de datos" --layout server --stations 12 --seed 25 --out build/equipos
python harness.py scene create "Piso 3" --layout arcade --stations 4 --out build/arcade
```

Estos tres diseños prefabricados admiten de 1 a 48 estaciones y una semilla para sus indicadores. La opción de compatibilidad `--layout auto` conserva la selección por título para los ejemplos reconocidos. Para reproducir una escena antigua con nombre ambiguo, especifica su distribución. Las zonas propias solo se usan con `graybox`.
