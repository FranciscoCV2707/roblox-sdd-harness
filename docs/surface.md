# Acabados PBR, UV y retopología asistida

Parte de una malla GLB estática registrada con [art init](art.md). Con Blender en el PATH ejecuta el siguiente ensayo desde la raíz de un juego.

```sh
python harness.py art init vitrina --source assets/pc-beige/pc.glb --style "Plástico mate y acero" --purpose "Recoger encargos en un terminal" --signature "Teclas claras y cerco oscuro" --width 4
python harness.py art surface vitrina --quads
```

La salida indica la ruta de una nueva carpeta dentro de build/art/vitrina. Contiene una copia editable surface.blend, una exportación surface.glb, report.json con nombres de los materiales y medidas antes y después, y receipt.json con huellas de entrada y salida. Este paso deja intactos el proyecto y su aprobación.

### Pintar materiales

Para probar, guarda este JSON como art/vitrina/acabados.json.

```json
{
  "shell": {"color": "#DFCFAC", "roughness": 0.62, "metallic": 0.0},
  "rim": {"roughness": 0.33, "metallic": 0.75}
}
```

Ejecuta `python harness.py art surface vitrina --quads --finish art/vitrina/acabados.json`. Cada clave debe corresponder a un material de Blender. Ajusta las propiedades que quieres reemplazar. El resto continúa conectado al shader. Para una textura usa estas propiedades con rutas PNG relativas al proyecto.

| Propiedad | Preparación |
|---|---|
| color_map | Color sRGB en lugar de color hexadecimal. |
| mr_map | Datos lineales con rugosidad en verde y metal en azul, en lugar de roughness y metallic. |
| normal_map | Mapa de normales tangentes con Y positivo y datos lineales. |

Los mapas se leen localmente. Usa PNG RGB o RGBA de 8 bits sin entrelazado, como máximo 2048 por lado y 8 MiB por imagen. Registra la procedencia de los mapas antes de distribuir. Revisa los canales tras la importación en Studio, donde la asignación de materiales puede diferir. Con iluminación lateral comprueba costuras y rugosidad. Coloca desgaste únicamente en zonas que sufrirían contacto.

### Qué automatiza

- Si ya hay UV se conservan. Para una paleta por color, los UV pueden ocupar solo un punto por cara. Antes de pintar detalles prepara un desplegado nuevo en otra capa y transfiere los colores manualmente.
- Blender proyecta juntas las mallas únicas sin UV en el espacio 0–1. Comprueba distorsión, separación y tamaño de islas antes de pintar.
- Con --quads se unen pares de triángulos casi coplanares compatibles respetando costuras, aristas marcadas y materiales. Se omiten conversiones que Blender identifica como inválidas. El número joined_pairs indica la cantidad de uniones en la copia editable. El GLB final vuelve a triangular. Revisa el flujo de las aristas antes de animar articulaciones.
- Se rechazan entradas con esqueleto, animación o claves de forma. Ejecuta este paso antes de montar un personaje. La revisión valida la reimportación, las caras degeneradas y el presupuesto. Para adoptar el resultado, conserva la fuente y registra el GLB elegido en assets con su propio encargo. Vuelve a renderizar y probar en Studio.

### Preparar un atlas de color para pintar

Añade `--bake-color 1024` a `art surface` para hornear el color base con Cycles. Admite 128, 256, 512, 1024 y 2048. En una segunda copia crea la capa UV HarnessAtlas, conserva las coordenadas originales para leer la paleta y transfiere el color sin sombras ni iluminación. La salida adicional incluye `albedo.png` y `atlas.blend` con el color ya conectado. `surface.glb` conserva las UV principales y los materiales anteriores al horneado.

Usa materiales Principled BSDF con color base. Revisa las islas diminutas, las costuras y el filtrado a distancia antes de exportar desde atlas.blend. El horneado transfiere solo color. Los canales de opacidad, rugosidad, metal y normales conservan su configuración de origen. Si necesitas un único juego de UV para todos ellos, transfiérelos antes de importar al motor.
