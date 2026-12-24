# Taller de arte 3D

Cada proyecto decide su género, lenguaje visual y presupuesto. Prueba primero una pieza que se vea de cerca. Define qué hace, qué la distingue de otras piezas y desde dónde se reconoce. El contrato toma el estilo del campo art del plan o de una decisión explícita. No autoriza el juego.

## 4.1.0 · Dirección por activo

```sh
python harness.py art init guia --kind creature --purpose "Indicar por donde continuar" --style "Papel recortado con sombras planas" --signature "Cola plegada en forma de flecha" --width 3 --budget 5000
python harness.py art brief guia
```

Se crea `art/guia/brief.json` una sola vez. Edita allí el encargo. Usa `--source assets/guia.glb`, `--copies 8`, `--camera "Cenital a 24 studs"`, varios `--color "#AACC44"` y hasta seis `--reference ruta/local.png` según tu diseño. Todas las rutas parten del proyecto. El límite de triángulos es una decisión por activo. Los tipos prop, character, creature, environment, vehicle y other ajustan las pruebas sin restringir el género. Las referencias locales requieren permiso de uso. La huella cambia con las referencias, el encargo y la dirección del proyecto.

## 4.2.0 · Entrada de mallas

`python harness.py art inspect guia` examina un GLB 2.0 triangulado con datos incrustados en un único búfer, sin compresión de geometría ni accesores dispersos. Incluye instancias de la escena activa y estima el coste de dibujar todas las copias. Revisa los avisos de materiales y UV. El análisis previo tiene límites y no sustituye el importador. Trabaja con fuentes de confianza.

Para entrega guarda el GLB en `assets/`. El indicador tracked_by_rights solo identifica la carpeta que recorre [rights](rights.md). Revisa autor, permisos, modificaciones y créditos antes de distribuir.

## 4.3.0 · Turno de Blender

`python harness.py art render guia --size 384 --ratio 0.45` abre una copia del GLB en Blender con ajustes de fábrica, cuatro hilos y sin autoejecución. Busca el ejecutable en PATH y en la instalación habitual de Windows. Produce frente, tres cuartos, lateral y miniatura con cámara fija en `build/art/guia/<revisión>/`. La miniatura simula distancia. No mide un teléfono. El tamaño en studs usa el ancho previsto, eje Y arriba y frente +Z.

Solo para mallas estáticas compatibles intenta una reducción. Compara malla reimportada, dimensiones, centros, UV y materiales antes de guardar lod.glb y lod.png. Inspecciona la silueta antes de usarla. Con ratio 0 omite la reducción. Mantén la original y el rig. Las revisiones se conservan y el puntero se actualiza al completar las comprobaciones. Un cambio en el encargo o modelo exige renderizar de nuevo.

## 4.4.0 · Evaluación visual

`python harness.py art review guia` comprueba las vistas registradas y mide la intersección sobre unión de la silueta original y reducida. Una relación inferior a 0.90 genera un aviso. Una silueta idéntica no garantiza que el color o los detalles se conserven. Los resultados quedan en inspection.json junto a los renders. La [crítica semántica](eyes.md) es opcional y se pide con `--vision modelo:etiqueta`. Incluye las imágenes de referencia y se guarda en vision.json. La inspección offline nunca fabrica una nota.

## 4.5.0 · Rúbrica y prueba jugable

1. Ejecuta `python harness.py art sheet guia` y abre la ruta indicada. El responsable anota su nombre en reviewer, puntúa los seis criterios según los máximos impresos, registra observaciones y cada prueba de checks. Anota los defectos graves en blockers. Solo el responsable puede poner approved en true. La opinión de la IA queda aparte.
2. `python harness.py art check guia` exige controles técnicos, 85/100 o más, ningún bloqueo y decisión humana. Devuelve código 1 si falta evidencia. Revisa la primera pieza antes de repetirla.
3. Tras integrar el modelo, ejecuta `python harness.py verify` y juega esa compilación en Studio. Guarda tres PNG locales distintos sin información privada. Ejecuta `python harness.py art studio guia --play build/juego.png --detail build/cerca.png --mobile build/movil.png`. Admite también la crítica local opcional con --vision. Completa tester, device, checks y passed en la ficha que imprime.
4. `python harness.py art check guia --studio` coteja las vistas, modelo, encargo y compilación actuales. Las notas y capturas son declaraciones humanas. El sistema no puede determinar por sí solo en qué programa se capturó un PNG. Conserva build/art si necesitas mantener el historial local.

## 4.6.0 · Montaje en Studio

Usa [ArtMount](art-mount.md) para alinear y reemplazar la decoración estática de un soporte sin perder colisiones, indicadores, disparadores ni lógica. Los personajes articulados necesitan su propio rig. Verifica que cada accesorio siga su articulación al caminar y al realizar la acción principal.

## 4.7.0 · Escultura y exportación

En el ejemplo de la criatura puedes probar una de las [recetas de escultura](sculpt.md). Personaliza las formas y materiales para que correspondan al encargo. El ejemplo prueba las herramientas y no expresa tu decisión de estilo.

```sh
python harness.py art make guia tools/art/recipes/moss.json --render
```

Sin --render basta Python. Con Blender, --render encadena exportación, vistas, medición y ficha vacía. Añade --vision modelo:etiqueta solo si quieres pedir una crítica local. Se conserva la receta en art/guia/history. Para regenerar desde otra receta usa --replace. El comando se detiene si el GLB se editó fuera del harness. Los GLB que hayas modelado en otra herramienta se revisan directamente con render.

## 4.8.0 · Elegir antes de integrar

`python harness.py art examples` deja una galería local en la ruta board impresa, con archivos GLB descargables. Usa --mesh-only si todavía no tienes Blender. Cada ejecución crea una carpeta nueva. La galería funciona sin servidor ni conexión. Conserva index.html y las carpetas de sus modelos juntas.

Para elegir entre dos, tres o cuatro propuestas ejecuta `python harness.py art compare guia art/a.json art/b.json` con rutas de recetas existentes. Compara el frente, el perfil, la cámara lejana y la perspectiva. Puedes añadir --vision modelo:etiqueta para una crítica por propuesta. Usa art make con la elegida. La galería de `python harness.py art board guia` muestra la revisión actual y la anterior, si existe.

Cuando hay receta, intenta primero reducir los lados de los perfiles sin retirar bandas, piezas o materiales. Una malla externa usa el simplificador de Blender. La relación solicitada es orientativa. Examina las uniones y el color además de la silueta. La versión de fondo sigue siendo candidata hasta que la pruebes.

## 4.9.0 · Equipo artístico

Revisa los dos encargos independientes con `python harness.py art team guia`. El [equipo de Herdr](art-team.md) puede explorar alternativas, renderizarlas, evaluarlas con un visor local y procesar una ronda de correcciones. La ejecución, la crítica y la ronda extra son opciones explícitas. No se instalan las propuestas automáticamente.

## 5.0.0 · Revisión de entrega

`python harness.py art doctor` enumera ejecutables encontrados sin consultar cuentas. El generador necesita solo Python. Blender funciona por línea de comandos, sin un servidor MCP. Si trabajas en Blockbench, MeshLab, Material Maker o glTF Transform trae el resultado en un GLB compatible. El diagnóstico de ejecutables opcionales no equivale a integraciones automáticas.

`python harness.py art status` reúne las decisiones y los bloqueos de todos los encargos encontrados en art/*/brief.json. Con --studio también exige evidencia de la compilación. Si una malla cambia, repite render, review y sheet. Vuelve a probarla en el juego y registra capturas actualizadas. En un repositorio con muchos elementos, registra también las variantes de fondo que realmente distribuyas y declara sus relaciones en el registro de derechos.

La entrega comercial de factory suma los bloqueos de art status --studio al control general de derechos y venta. El prototipo se puede compilar para probarlo mientras el arte está pendiente. Los proyectos anteriores sin fichas no se bloquean por esta migración. **Un registro vacío no demuestra que todo el contenido visual del juego esté revisado.** Registra cada recurso relevante y revisa también el inventario de rights.

### Flujo recomendado por tipo de recurso

| Recurso | Primer ensayo | Fallo que conviene buscar |
|---|---|---|
| Personaje o mascota | Perfil, reposo, carrera y uso de un objeto | Accesorios flotantes, manos desligadas o expresión ilegible |
| Escenario | Una esquina jugable con dos variantes y un avatar | Repetición mecánica, escala sin referencias o rutas obstruidas |
| Vehículo | Silueta en curva desde la cámara de carrera | Confusión entre frente y parte trasera, elementos móviles rígidos |
| Objeto interactivo | Acción desde lejos y con pantalla táctil | Superficie que tapa la interacción o desaparece a distancia |

Los controles geométricos no detectan todas las intersecciones o caras aisladas. Revisa el objeto desde la cámara de la partida con su luz real. El piloto de arte propone modelos estáticos. Un rig, expresiones, animación y físicas de vehículo se diseñan y prueban en el proyecto.

## 5.1.0 · Inspección de origen y destino

Tras art init, usa `python harness.py art blend guia modelos/personaje.blend` con un proyecto **estático y de confianza**. El proceso local desactiva la autoejecución, respeta los modificadores, exporta las mallas visibles a una carpeta nueva y contrasta la geometría reimportada con la evaluada. El original queda intacto. No sustituye una caja de aislamiento. Revisa inspection.json junto a candidate.glb. No compartas informes con nombres internos sin revisarlos.

Con --repair puedes ensayar la eliminación de aristas de ida y vuelta en sólidos cerrados simples sin UV, modificadores ni deformaciones. Solo conserva la operación si las aristas siguen conectadas y el volumen coincide dentro de la tolerancia. Inspecciona el resultado antes de incorporarlo. Los controles de [geometría por pieza](geometry.md) también se ejecutan durante art render.

## 5.2.0 · Ocho vistas, arcilla y una segunda opinión

Desde esta versión render genera cuatro proyecciones ortográficas (frente, dorso, lateral y superior) y cuatro perspectivas (tres cuartos, opuesta, trasera y miniatura). La novena imagen repite tres cuartos en arcilla para separar la forma del acabado. Compara bajo las mismas luces en `art board`. Para comparar siluetas conserva escala, orientación y cámara. Las revisiones anteriores siguen disponibles.

`python harness.py art modeler guia ../blender-modeler` aplica el análisis de islas y contactos de [Blender Modeler](https://github.com/calebrisc/blender-modeler) al GLB. Para usarlo, prepara una copia local en la revisión indicada en [sources.json](../tools/art/sources.json) con `git -C ../blender-modeler checkout --detach c8f245982108e2627972768d4311cbe172b58137`. Usa un clon dedicado. Se verifica LICENSE y el script con SHA-256 (se admite CRLF). Se ejecuta solo el inspector verificado en Blender en un directorio temporal. El informe queda en build/art. Las islas separadas pueden ser intencionales, como una criatura que levita. La decisión artística queda pendiente.

La generación de vistas es propia del harness y funciona sin esta integración. Trabaja con archivos locales de confianza. Desactivar la autoejecución de Blender no lo convierte en un entorno aislado.

## 5.3.0 · Referencia medible, por encargo

Añade una máscara PNG a references y al objeto opcional `"target": {"image":"art/guia/meta.png","view":"front","min_iou":0.8}` de brief.json. Usa una guía propia o autorizada, con fondo transparente y misma resolución, escala y posición que el render ortográfico. Admite front, back, side o top. Para arte conceptual libre utiliza solo references.

Ejecuta `art render` al tamaño de la máscara. `art match guia` produce overlay.png con coincidencias claras, faltantes azules y sobrantes naranjas, además del cambio de ocupación en diez franjas de arriba abajo. El umbral elegido se comprueba en review, compare y gate. La intersección sobre unión (IoU) mide la forma en ese encuadre. No mide el atractivo ni otorga derechos de reproducción.

`art match guia --game-skills ../blender-game-skills` agrega una lámina y el perfil normalizado de [Blender Game Skills](https://github.com/majidmanzarpour/blender-game-skills), revisión f5a1a73aad4a75911185df76dcafd60b1a506c6d. Necesita Pillow instalado en el Python del harness. La normalización usa otra escala y tolerancia, así que se informa aparte. La medición nativa no requiere Pillow.

## 5.4.0 · Guías por oficio

`python harness.py art guides guia --task materials` selecciona tres especialidades según el tipo de activo, el estilo y la etapa. Usa direction, model, materials, motion, review o delivery. Sin configuración incluye el criterio local y los nombres. El contexto de modelado alimenta también `art team`. Nunca se descargan extensiones al ejecutar el harness.

Para añadir fragmentos verificados de [Blender Agent Skills](https://github.com/EL4CTEO/blender-skills), usa un clon local en 04fbfe6f4e93a9c9df623144e4ba64e43645a58b y añade `--agent-skills ../blender-skills`. Con `--specialist clothing` se consulta una guía adicional del catálogo de 28. Usa `--modeler` o `--game-skills` con sus clones para las otras dos guías. Los extractos son texto de consulta limitado y los enlaces y bloques de código se omiten. La documentación externa se orienta a su versión de Blender. No se activan sus scripts, servidores o instaladores.

Para enviar también los fragmentos seleccionados a los paneles de Herdr, define `RBX_BLENDER_GUIDES` como la ruta absoluta del clon verificado. Inspecciona primero `art team guia`. Omite la variable si prefieres el criterio interno. Los datos opcionales afectan el presupuesto de contexto. La licencia de una herramienta no cubre los modelos, texturas o referencias de sus usuarios.

## 5.5.0 a 6.0.0 · Producción integrada

| Versión | Flujo |
| --- | --- |
| 5.5.0 | [Inspección interactiva de Blender y Blender Lab](bridge.md) |
| 5.6.0 | [Materiales, UV, atlas y retopología asistida](surface.md) |
| 5.7.0 | [Esqueletos y poses reimportadas](puppet.md) |
| 5.8.0 | [Crítica independiente y refinamiento con reversión](refine.md) |
| 5.9.0 | [Capturas vinculadas al lugar de prueba](artcapture.md) |
| 6.0.0 | [Taller con recetas, GLB o Herdr](production.md) |
