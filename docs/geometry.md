# Geometría de cada pieza

Antes de repetir un modelo, revisa su tamaño y los puntos de contacto cuando ya pasó por el exportador. En una herramienta de mano el agarre debe unirse al cuerpo. En un vehículo flotante puede ser intencional que el casco quede separado de la base. Expresa estas diferencias en el encargo de cada activo.

## Localizar un problema

1. Ejecuta `python harness.py art render guia` para un activo registrado. Sustituye guia por su identificador.
2. Abre `report.json` en la carpeta de esa revisión. Dentro de geometry, consulta objects. Busca por name. Cada fila incluye el nombre de la malla, triángulos, vértices, materiales, capas UV, dimensiones, centro, transformación reflejada y defectos localizados.
3. En faces se muestran hasta ocho ejemplos de triángulos de área mínima, con índices de triángulo, polígono y vértices desde cero. Los índices corresponden a la malla **evaluada en esa revisión**. Una cara de Blender puede dar varios triángulos en el GLB. Corrige la fuente editable y comprueba de nuevo el resultado importado.
4. Para una copia de Blender de confianza, `python harness.py art blend guia modelos/guia.blend` permite contrastar source_qa y exported_qa de inspection.json. Las reglas personalizadas se aplican en la revisión de render.

## Declarar una relación que importa al juego

Agrega el siguiente campo geometry junto a los demás campos de `art/guia/brief.json`. Usa los nombres exactos de las piezas tal como aparecen después de importar el archivo.

```json
{
  "geometry": {
    "closed": ["Cuerpo"],
    "attachments": [
      {"part": "Asa", "support": "Cuerpo", "max_gap": 0.002}
    ],
    "proportions": [
      {"part": "Asa", "axis": "x", "reference": "Cuerpo", "reference_axis": "y", "ratio": 0.75, "tolerance": 0.05}
    ]
  }
}
```

En este ejemplo el cuerpo debe estar cerrado. La distancia admisible entre el asa y el cuerpo es de 0.002 **unidades de la escena importada**, antes de escalar en Studio. El ancho del asa debe estar entre 71.25 % y 78.75 % de la altura del cuerpo. La tolerancia de 5 % se aplica al cociente objetivo. La proporción se calcula sobre las cajas de las superficies visibles, alineadas con los ejes globales del GLB. X mide el ancho, Y la altura y Z la profundidad. Una pieza girada puede cambiar las medidas. Si necesitas medir una pieza alargada en su eje local, enderézala en una copia de evaluación.

Cada lista admite hasta 64 reglas. Sin reglas explícitas, bordes abiertos, superficies reflejadas y triángulos diminutos generan avisos. Las hojas, prendas y planos pueden necesitar bordes abiertos. El taller mantiene sus comprobaciones de caras de área nula y volúmenes invertidos.

| Resultado | Cómo interpretarlo |
|---|---|
| open_edges | Aristas con un solo triángulo adyacente. Se comparan posiciones idénticas dentro de cada objeto para reconocer costuras de UV o normales. |
| inconsistent_edges | Los dos triángulos vecinos recorren la arista en el mismo sentido. Revisa la orientación antes de recalcular normales. |
| nonmanifold_edges | Tres o más triángulos comparten una arista. Comprueba caras internas o superpuestas. |
| near_degenerate | Área menor o igual al cuadrado de la diagonal de la pieza multiplicado por 10⁻¹². Un detalle muy pequeño puede ser intencional. |
| loose_edges y loose_vertices | Aristas ajenas a los polígonos y vértices sin aristas. |
| lower_bound | Las cajas ya demuestran que el hueco supera la tolerancia. La distancia real entre superficies podría ser mayor. |
| vertex, upper_bound u overlap | Se acreditó un contacto por proximidad de vértice a superficie o cruce de triángulos. Inspecciona si hay penetración excesiva. |
| unconfirmed o manual | No se pudo demostrar la unión pedida. Inspecciona la pareja en una copia simplificada o separada. |

## Límites de la comprobación

Las relaciones son entre objetos distintos para cada anclaje. Si toda la figura se exporta como una sola malla, conserva una versión con piezas separadas para verificar los apoyos. Una regla incumplida, un objeto ausente o un contacto solicitado sin confirmar aparecen en issues. El campo measurements identifica cada relación comprobada. Las cajas solo sirven para descartar uniones imposibles. No se garantiza la distancia mínima exacta entre dos aristas oblicuas. Se añade un margen numérico de una diez millonésima de la mayor dimensión de la pareja.

Para acotar tiempo y memoria, las parejas de más de 200 000 triángulos se derivan a revisión manual cuando la caja no resuelve la prueba. El cruce de superficies se consulta cuando el producto de ambos recuentos no excede un millón. Se revisa la pose actual. Comprueba aparte el movimiento, las colisiones, la lectura en móvil y el contacto con los objetos del nivel.
