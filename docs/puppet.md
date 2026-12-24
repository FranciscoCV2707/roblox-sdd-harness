# Esqueletos, pesos y prueba de poses

Con Blender instalado localmente, prueba el proceso con una criatura de muestra. El mismo comando admite robots, personajes, animales o mecanismos con un esqueleto personalizado. Puedes empezar con cualquier GLB estático registrado en un encargo. Para una malla ya existente omite el paso de generación.

```sh
python harness.py art init viajera --kind creature --purpose "Indicar el inicio del recorrido" --style "Pelaje en tonos cobre" --signature "Cola en espiral y bufanda verde" --width 3
python harness.py art make viajera tools/art/recipes/moss.json
python harness.py art puppet viajera tools/art/rigs/moss.json --size 256
```

Abre la carpeta indicada en la salida, bajo `build/art/viajera`. Compara las tres imágenes a igual escala. Al saludar, la pata se eleva, la cabeza se inclina y la cola se aleja de la oreja. Los ojos y las pecas deben acompañar a la cabeza. Observa el gesto completo en la línea de tiempo de `puppet.blend`, donde también puedes modificar los pesos. El original permanece intacto. Conserva las fuentes elegidas fuera de build.

## Preparar otro esqueleto

Copia [el ejemplo](../tools/art/rigs/moss.json) y ajusta las proporciones a la geometría. La siguiente variante suave de dos huesos sirve para ensayar la flexión de una forma vertical.

```json
{
  "binding": "smooth",
  "fps": 24,
  "bones": [
    {"name":"Base","head":[0.5,0,0.5],"tail":[0.5,0.5,0.5]},
    {"name":"Tip","parent":"Base","head":[0.5,0.5,0.5],"tail":[0.5,1,0.5]}
  ],
  "poses": [
    {"frame":1,"angles":{}},
    {"frame":9,"angles":{"Tip":[0,0,14]}},
    {"frame":17,"angles":{}}
  ]
}
```

- Define de 1 a 48 huesos. Empieza por la raíz y añade hijos con un padre ya declarado. Cada hueso gira alrededor de su inicio, `head`. Los puntos head y tail se miden en la caja del modelo completo, de 0 a 1 por eje glTF. X va de izquierda a derecha, Y de abajo arriba y Z del fondo al frente. Aplica escalas negativas antes de exportar desde tu editor.
- En `rigid`, cada hijo lleva una región con dos puntos, mínimo y máximo. Las piezas conectadas se asignan al primer hijo cuya región contiene el centro de la caja de la pieza. El resto sigue a la raíz. Las costuras con vértices coincidentes cuentan como uniones dentro de cada malla. Separa piezas que deban moverse por su cuenta. Revisa `unweighted_bones` en report.json si una articulación permanece inmóvil.
- En `smooth`, omite las regiones. Cada vértice toma pesos de hasta cuatro segmentos cercanos por distancia inversa al cuadrado. Esta aproximación puede mezclar dedos, ropa o extremidades próximas. Repasa manualmente la pintura de pesos y la topología en articulaciones.
- Define de 2 a 12 poses entre los fotogramas 1 y 240, de 1 a 60 fps. Comienza en reposo con ángulos vacíos. Cada valor de `angles` es un giro XYZ local en grados, de −180 a 180. Los huesos omitidos vuelven al ángulo local de reposo. La resolución se ajusta entre 96 y 512 píxeles con `--size`.

## Verificar antes de usar

La operación parte de una escena estática de hasta 200 000 vértices, sin otras animaciones, esqueleto ni claves de forma. Exporta un clip en `puppet.glb`, lo reimporta y comprueba la jerarquía, duración, pesos normalizados y movimiento efectivo de los vértices. Cada PNG se renderiza desde el GLB reimportado. El informe mide el desplazamiento máximo respecto al reposo en unidades del modelo. `receipt.json` registra el encargo, la configuración y las huellas de los archivos.

Se miden las poses especificadas. Revisa también los fotogramas intermedios, cruces de superficies, contactos con el suelo y la silueta desde la cámara del jugador. El esqueleto es personalizado y requiere su propia integración en Studio. El proceso deja pendientes la compatibilidad con avatares y R15, la prueba de reproducción en el juego, las licencias y la aprobación de arte. No publica activos.
