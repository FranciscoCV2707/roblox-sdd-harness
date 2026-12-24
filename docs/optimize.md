# Optimizar utilería estática

Desde la raíz, usa un GLB revisado y un directorio nuevo. La preparación es local y requiere Blender en PATH. Se verificó con Blender 4.3.2 por CPU. El comando conserva el original, genera los derivados en una carpeta temporal y solo entrega la carpeta final si pasan los controles.

```sh
python harness.py assets optimize assets/pc-beige/pc.glb --target mobile --triangles 1200 --lod --preview --out build/pc-mobile
```

| Perfil | Triángulos por modelo con sus instancias | Lado máximo de textura |
| --- | ---: | ---: |
| mobile | 1500 | 512 px |
| desktop | 6000 | 1024 px |

Son presupuestos de diseño. Ajusta `--triangles` para el objeto y comprueba en Studio el costo de la escena completa. El proceso reduce la geometría compartida una sola vez por malla, mantiene instancias y reescala texturas grandes conservando su proporción. Las texturas se exportan comprimidas en el GLB. El resultado puede ocupar más bytes si cambia la codificación.

## Qué revisar

- `lod0.glb` contiene la malla preparada. Con `--lod` se incluye `lod1.glb` con un presupuesto de la mitad de los triángulos de la primera exportación, con un mínimo de 12. El comando falla si no se puede alcanzar el presupuesto o si el primer nivel ya tiene 12 triángulos o menos. Elige qué nivel usar en tu escena.
- `collision.glb` contiene una caja de 12 triángulos, separada y alineada a los ejes del original. Puedes crear una Part equivalente. Revisa dimensiones y posición al convertir a studs, sobre todo en piezas planas, puertas y objetos huecos.
- `report.json` registra huellas, tamaños, conteos y límites de la malla en ejes GLB con Y vertical. Conserva junto a él el comprobante de licencia del original y sus texturas.
- `--preview` genera vistas de 320 × 320 de la entrada y el primer nivel, más una imagen de diferencias. Usa `--max-change 5` para rechazar más de 5 % de píxeles cambiados con tolerancia de 8 por canal. La vista lateral, la trasera y el nivel distante requieren inspección aparte.
- `--strip-interior` elimina piezas desconectadas en la misma malla que están estrictamente dentro de un sólido convexo cerrado. Solo para objetos opacos que nunca se abren. Omite mallas de más de cinco millones de pares cara y vértice, con vértices sin soldar que impidan demostrar un cierre o sin una envoltura apta. Si hay materiales con transparencia declarada, rechaza la operación.

## Alcance

Acepta GLB 2.0 de hasta 64 MiB con una escena estática, triángulos y recursos internos PNG o JPEG. Rechaza referencias URI, animaciones, esqueletos, morphs, mallas comprimidas y archivos fuera de los límites. Las comprobaciones previas y desactivar la ejecución automática de Blender reducen riesgos. Siguen haciendo falta fuentes confiables, licencias comprobadas y una versión actualizada del importador. El programa no sube recursos ni modifica tu juego.

Para incluir la prueba integral de Blender, define la variable de entorno `RBX_TEST_BLENDER=1` y ejecuta `python -m unittest discover -s tests -p test_optimize.py -v`. Prueba dos instancias, piezas interiores, una textura de 1024 píxeles, una caja de colisión y la reducción visual de la computadora.
