# Arte 3D para el juego

Para esculpir modelos de cualquier género, comparar renders y validar capturas usa el [taller de arte](art.md).

Parte de la dirección visual y el presupuesto del [plan de juego](gameplan.md). Define el tamaño en studs, el punto de apoyo, el frente, la colisión y cuántas veces se verá cada modelo en el mapa.

1. Prueba el recorrido con bloques en un [escenario](scene.md).
2. Busca modelos reutilizables con `python harness.py assets resolve "puertas"`, sustituyendo la consulta por el objeto del plan. Verifica la fuente y la licencia de cada [recurso](reuse.md).
3. Si creas o modificas una malla, revisa el [presupuesto de rendimiento](performance.md) y la escala en Studio antes de repetirla.

## Ejemplo opcional de geometría propia

![Computadora de escritorio beige con monitor CRT y teclado, renderizada en Blender](../assets/pc-beige/preview.png)

La PC beige es un modelo original de referencia con 1,456 triángulos. El monitor, las teclas y el símbolo de terminal se construyen a partir de [model.json](../assets/pc-beige/model.json). Las piezas usan colores planos y el símbolo tiene material emisivo en el GLB. La plantilla no incorpora esta malla al lugar de Roblox.

### Cambiar el modelo de referencia

Desde la raíz del repositorio, edita el JSON y ejecuta lo siguiente con Python 3.

```sh
python tools/art/build.py
python tools/art/build.py --check
python -m unittest discover -s tests -p test_art.py
```

El primer comando escribe `assets/pc-beige/pc.obj` y `pc.mtl`. Conserva ambos juntos. El segundo vuelve a calcular la geometría en memoria y compara los archivos de texto, tolerando cambios de fin de línea. Rechaza materiales sin definir, dimensiones inválidas, triángulos degenerados, sólidos abiertos o con volumen invertido y excesos del presupuesto local de 1,900 triángulos. Cada elemento se verifica por separado, así que dos piezas pueden encimarse. El presupuesto es una decisión de diseño del ejemplo.

| Campo del JSON | Uso |
| --- | --- |
| `palette` | Colores en hexadecimal. Cambia `phosphor` para editar el símbolo de la pantalla. |
| `profiles[].rings` | Cada sección contiene profundidad Y, centro Z, ancho, alto y bisel. Ordena de frente a fondo, con Y creciente. |
| `blocks[]` | Cada bloque tiene centro `origin` y dimensiones `size` en X, Y y Z. `count` y `step` repiten teclas y ventilas. `slope` inclina la superficie respecto a Y. |

El JSON usa Z vertical. Las exportaciones usan Y vertical y miran a +Z. El gabinete ocupa unas 3.34 unidades de ancho y el teclado está incluido en la malla.

### Exportar para revisión

Con el ejecutable `blender` en el PATH, este comando regenera OBJ, MTL, [GLB](../assets/pc-beige/pc.glb) y la vista previa PNG.

```sh
python tools/art/build.py --blender
```

Se probó con Blender 4.3.2 en Linux, con Cycles por CPU y cuatro hilos. La exportación conserva una sola malla con varios materiales. El fondo y las luces se agregan después de guardar el GLB. El render puede variar entre versiones. Si modificas el JSON y usas solo Python, el GLB y el PNG quedarán desactualizados. Regénéralos antes de compartirlos. El [control de exportaciones](assets.md) coteja geometría, materiales y huellas de los archivos. Usa la comparación de capturas para revisar diferencias visuales.

## Probar en Studio

1. Abre una copia local de prueba. Inspecciona el GLB en el importador 3D y verifica la orientación, el tamaño y los colores. Evita cualquier carga a la nube sin autorización.
2. Si el importador divide los materiales, agrupa las piezas, ancla el conjunto y revisa el costo de repetirlo en el mapa. Si hace falta, reasigna el color de la pantalla o usa una textura horneada.
3. Usa una caja de colisión simple y conserva el punto de interacción previsto en el diseño. No elimines el objeto que controla la lógica del juego al reemplazar la decoración.
4. Prueba la interacción desde el frente y mira la pantalla en un dispositivo móvil. El render de Blender sirve de referencia visual y no acredita una prueba dentro de Studio.
