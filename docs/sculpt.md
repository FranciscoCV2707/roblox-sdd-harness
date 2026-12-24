# Escultura paramétrica para juegos de Roblox

Define primero la silueta reconocible a distancia, un detalle visible de cerca y una función jugable. Elige proporciones propias con una referencia de escala, por ejemplo un avatar al lado del vehículo. Una receta controla perfiles y acabados. Las piezas se funden visualmente en un solo recurso estático de una malla y un material. Si habrá articulaciones, haz una receta por segmento o crea un rig en Blender.

## Prueba rápida sin instalar paquetes

Desde la raíz del juego, con Python 3, genera uno de estos modelos originales. Cada comando reemplaza el GLB indicado si la receta pasa las comprobaciones. Los archivos de esta demostración se guardan en build. Antes de entregar, usa una ruta propia en assets y registra su procedencia.

```sh
python tools/art/sculpt.py tools/art/recipes/beacon.json build/lantern.glb
python tools/art/sculpt.py tools/art/recipes/kestrel.json build/racer.glb
python tools/art/sculpt.py tools/art/recipes/moss.json build/pet.glb
```

| Receta | Qué enseña | Qué revisar al cambiarla |
|---|---|---|
| [Luciernaga](../tools/art/recipes/beacon.json) | Varillas y filigrana radial, esmalte, cristal luminoso, borla asimétrica | El asa debe caber en la mano. Comprueba que el brillo no borre la estrella. |
| [Aguijon](../tools/art/recipes/kestrel.json) | Fuselaje por secciones, cabina, alas, toberas duplicadas en espejo | Revisa ancho de pista y espacio para la cámara. Separa los elementos móviles antes de animar. |
| [Bellotita](../tools/art/recipes/moss.json) | Volumen orgánico, cara, cola curva y broche | Prueba si las cejas y las orejas se leen desde la cámara real. Esta figura todavía es estática. |
| [Umbral del Alba](../tools/art/recipes/arch.json) | Portal modular con motivo solar y hojas en las juntas | Prueba el paso con un avatar. Separa las colisiones en dos columnas y dintel para no cerrar el hueco. |

## Escribir otra receta

Esta vasija usa el eje Y hacia arriba y el frente en +Z. Cada pieza tiene un campo de forma. Los nombres entre proyectos y las paletas son libres.

```json
{
  "name": "Vasija",
  "budget": 900,
  "pivot": [0, 0, 0],
  "palette": {"clay": "#bc623d", "rim": ["#f0c465", 0.41, 0.6, 0]},
  "parts": [
    {
      "lathe": [[0, 0.24], [0.1, 0.34], [0.32, 0.39], [0.52, 0.21], [0.65, 0.26]],
      "segments": 14,
      "material": "clay",
      "bands": ["clay", "clay", "clay", "rim"]
    },
    {
      "sweep": [[0.19, 0.57, 0, 0.036], [0.36, 0.55, 0, 0.04], [0.45, 0.45, 0, 0.04], [0.33, 0.29, 0, 0.035]],
      "material": "rim",
      "mirror": "x"
    }
  ]
}
```

Usa un nombre de hasta 64 letras ASCII, dígitos, guiones o guiones bajos. Elige de 1 a 32 colores. Un acabado de la paleta admite un hexadecimal o una lista con color, rugosidad, metal y emisión, los tres últimos de 0 a 1. El atlas de 128 × 64 asigna cada cara a una muestra de color. El GLB incluye texturas de color, rugosidad y metal, y emisión. Para pintar motivos sobre una superficie necesitarás desplegar UV en un editor. Prueba los canales importados en Studio y ajusta los materiales que lo necesiten.

| Forma | Parámetros |
|---|---|
| lathe | Filas [Y, radio] o [Y, radio X, radio Z] con desplazamientos X y Z opcionales al final de la segunda forma. De 3 a 64 lados. |
| loft | Filas [Y, ancho, fondo, radio de esquina], opcionalmente seguidas por desplazamientos X y Z. El radio es positivo y menor que la mitad del lado más corto. |
| block | [ancho, alto, fondo, bisel] centrado. El bisel positivo debe medir menos de la mitad del lado más corto. En loft y block, elige de 1 a 8 segmentos por esquina. |
| sweep | Filas [X, Y, Z, radio] para una curva con grosor variable. Usa de 3 a 32 lados y evita giros bruscos o puntos repetidos. |

Para las tres formas por secciones usa entre 2 y 96 filas. Las alturas de lathe y loft siempre crecen. La opción segments controla el número de lados o segmentos por esquina. El ángulo crease suaviza las normales vecinas entre 0 y 85 grados, por defecto 42. Usa 0 para facetas nítidas. material identifica las tapas y el acabado general. bands admite un material por intervalo si quieres distinguir franjas.

1. Define un objeto forms con nombres de piezas y sus parámetros completos. En parts, usa use con el nombre de una forma y sustituye campos puntuales. No se admiten referencias recursivas.
2. Aplica scale positiva, luego rotate en grados X, Y, Z y finalmente at como posición. Los tres campos son vectores de tres números.
3. Con radial genera de 1 a 48 copias alrededor del eje Y. mirror añade sus reflejos respecto a un eje x, y o z. Evita repetir la misma superficie exacta. El pivote global pivot se resta al final.
4. Decide tu presupuesto. El generador limita la receta a 1 MiB, 512 piezas y 30 000 triángulos. Usa límites menores según el número de copias, dispositivos y cámara del proyecto. Son controles del generador.
5. Comprueba las [vistas del taller](art.md) y la silueta del modelo de fondo. La validación rechaza triángulos degenerados y volúmenes no positivos por pieza. Puede haber intersecciones, piezas flotantes o una escala inadecuada. Inspecciona el resultado en Studio y usa una colisión sencilla independiente.

Cada GLB se genera en local, sin cargar scripts de las recetas ni enviar archivos a terceros.
