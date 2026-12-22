---
name: rbx-modelado
description: Construye mallas 3D ligeras y comprueba su importación.
---
Define el tamaño en studs, el frente y el pivote de apoyo. Bloquea la silueta con primitivas y modela solo detalles visibles a distancia de juego. Usa Bob para repetir piezas paramétricas o Blender para editar mallas. En la PC de ejemplo, comprueba la geometría con `python tools/art/build.py --check`.

Revisa escala, normales, triángulos y materiales del archivo exportado. Inspecciona la orientación en el importador de Studio junto a un avatar. Separa la colisión simple del detalle visual y conserva el punto de interacción al cambiar la malla.
