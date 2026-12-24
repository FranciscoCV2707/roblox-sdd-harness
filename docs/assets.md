# Producción de modelos y comparación visual

`python harness.py assets audit` verifica las dos referencias del proyecto sin abrir Blender, Bob ni Roblox Studio. La salida JSON contiene dimensiones en los ejes X, Y y Z, orientación, apoyo en el suelo, materiales y triángulos. El lugar de ejemplo conserva sus piezas nativas. El flujo genera archivos locales y no importa ni publica modelos en Roblox por cuenta propia.

## Generar una serie de computadoras

```sh
python harness.py assets batch --count 15 --out build/serie-obj
python harness.py assets batch --count 15 --blender --out build/serie-glb
python harness.py assets audit build/serie-glb
```

El primer comando genera únicamente con Python los diseños JSON, mallas OBJ y materiales MTL. El segundo añade un GLB y una vista previa PNG por modelo con el ejecutable `blender` disponible en PATH. Selecciona entre 1 y 15 variantes. Se generan en orden, con una sola instancia de Blender por turno y cuatro hilos de render. Si falla un paso se descarta la carpeta temporal. El destino final debe ser nuevo.

La serie combina tres proporciones de monitor, gabinete y teclado con cinco paletas. Cada carpeta es independiente. Por ejemplo, abre `build/serie-glb/pc-15/preview.png` para revisar la variante Panorama en la paleta Abismo. Las 15 variantes parten del mismo diseño y mantienen 1,456 triángulos cada una en la receta incluida.

| Proporción | Números de carpeta | Ancho × alto × profundidad del ejemplo |
| --- | --- | --- |
| Retro | 01 a 05 | 3.351 × 3.315 × 3.840 |
| Compacta | 06 a 10 | 2.948 × 3.050 × 3.226 |
| Panorama | 11 a 15 | 3.853 × 2.984 × 3.533 |

Las medidas corresponden a las unidades de archivo. Verifica la conversión a studs con un avatar de referencia en Studio. Comprueba también el frente, la caja de colisión y el alcance del aviso de interacción. La vista rápida de 420 × 340 usa 16 muestras y puede mostrar ruido. La referencia de la PC usa 840 × 680 y 80 muestras. Consulta [el diseño original](arte.md) antes de cambiar la receta.

## Crear un switch de red

Con [Bob](integraciones.md#modelos-3d) en PATH, elige entre 4 y 12 puertos.

```sh
python harness.py assets switch --ports 8 --out build/red-8
python harness.py assets audit build/red-8
```

El modelo queda en `build/red-8/switch/switch.glb`. La exportación de Bob incluye cámara y luces para la vista previa. Para el uso en el juego importa solo las mallas. El ancho previsto en metros se calcula como 0.092 más 0.029 por puerto. El presupuesto inicial de 1,000 triángulos aumenta en 100 por puerto por encima del sexto. La referencia de seis puertos tiene 808 triángulos. Los presupuestos del proyecto se pueden revisar en el código al cambiar el diseño.

## Evitar exportaciones viejas

[El manifiesto de referencia](../assets/pipeline.json) registra las huellas SHA-256 de recetas y derivados, incluidos los scripts generadores de la PC. El texto normaliza CRLF a LF. Las imágenes y GLB se comparan byte por byte. Cada lote guarda su propio `pipeline.json` y se audita con la versión actual de los generadores. Conserva el commit del proyecto si necesitas reproducir un lote antiguo.

Después de cambiar `assets/pc-beige/model.json`, el generador Python por sí solo deja pendientes GLB y PNG. Tras cambiar una fuente, ejecuta **únicamente** la orden de regeneración correspondiente. Estos comandos reemplazan los derivados de referencia y actualizan su entrada en el manifiesto. Revisa la diferencia en Git.

```sh
python harness.py assets export pc
python harness.py assets export switch
python harness.py assets audit
```

La orden histórica `python tools/art/build.py --blender` también actualiza el manifiesto de la PC. El inspector de GLB se limita a los dos formatos exportados por este proyecto. Lee las posiciones e índices internos, verifica dimensiones, nivel de apoyo, materiales y presupuesto. Para la PC coteja las caras orientadas y los colores con la receta. Para el switch comprueba el tamaño según los puertos y que los conectores miren hacia +Z. Un manifiesto local puede detectar cambios accidentales. Revisa visualmente la exportación antes de aceptar un cambio intencional.

## Comprobar una captura de Studio o render

```sh
python harness.py assets diff build/base.png build/captura.png --tolerance 8 --max-percent 1 --out build/diferencias.png
```

Usa PNG RGB o RGBA de 8 bits sin entrelazado, con el mismo tamaño, hasta 8,294,400 píxeles. Fija cámara, resolución, iluminación, animación y estado del juego. Un píxel cambia si algún canal supera la tolerancia absoluta elegida de 0 a 255. El resultado falla si el porcentaje de píxeles cambiados supera `--max-percent`. Ambos límites valen cero de inicio. El ejemplo admite hasta un 1 % de píxeles con alguna diferencia mayor que 8.

El informe indica el cambio máximo de canal, el número y el porcentaje de píxeles distintos. La imagen opcional de diferencias marca en naranja los cambios sobre un fondo transparente. Usa una ruta nueva. Si la comparación falla, guarda también el informe y la imagen para depurar. Este control compara píxeles, ignora los metadatos y no demuestra que el juego funcione.
