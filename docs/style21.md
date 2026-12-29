# Una dirección artística por juego

Usa un proyecto separado para cada juego. La dirección se guarda en `art-direction.json` en la raíz, fuera de Git y de las nuevas plantillas. Funciona en disco. Ninguna operación crea aprobaciones en el plan ni instala recursos en Studio.

## Empezar con una habitación y su HUD

```sh
python harness.py style init --preset faro
python harness.py scene create Puerto --layout arcade --stations 2 --project-style --out build/puerto
python harness.py ui init puerto --project-style --screens menu hud settings
python harness.py ui build puerto
python harness.py style check --scene build/puerto --ui puerto
python harness.py skills --query "Asignar avisos de sonido espacial" --offline --context
python harness.py polish audit build/puerto --target mobile
```

Abre `build/puerto/preview.svg` y el archivo indicado por `board` en la respuesta de UI. Inspecciona qué sobresale en la escena y qué tapa el HUD. La paleta consta de seis colores y se traduce a ocho funciones en los mapas. Para recolorear una escena existente, ejecuta `scene style build/puerto --project-style --out build/puerto-2`. Comprueba el modelo con `scene audit build/puerto-2 --project-style`.

| Perfil de partida | Rasgos iniciales | Uso posible |
| --- | --- | --- |
| `patrulla` | Lona, cantos cortados, personajes de tres cabezas, percusión seca | Escuadrones tácticos |
| `faro` | Latón, arcos, cartas náuticas, oleaje | Exploración y aprendizaje |
| `terminal` | Módulos metálicos, etiquetas técnicas, relés | Taller tecnológico |
| `barrio` | Barro, asas redondas, vajilla, rebote corto | Restaurante cooperativo |

Son puntos de partida editables. `init` rechaza un archivo existente. Para dar identidad propia al juego, edita los valores de `notes` con rasgos observables de proporción, forma, acabados, edificio, decoración, movimiento, música y sonido. Indica en `avoid` qué evitar y en qué contexto. Cambia los colores de `theme` en formato hexadecimal y revisa los [parámetros de UI](ui-7.md). Ejecuta `style check` tras cada cambio. Las escenas y las interfaces existentes conservan su diseño hasta crear otra versión.

Los encargos de `skills` y `brief` incorporan los rasgos pertinentes cuando hay espacio. La seguridad y las pruebas del plan conservan su prioridad. El JSON marca `project_style` como `deferred` si falta espacio. Se omite el resumen si el proyecto es confidencial o si la política protege el archivo o los términos elegidos. Las imágenes, rutas y respaldos permanecen fuera del resumen y de [los paquetes de Assistant](guides21.md). La selección de MCP devuelve únicamente guías.

## Incorporar referencias

Guarda de tres a cinco imágenes propias o con permiso de uso en `art-references/`. Es opcional. Emplea PNG RGB o RGBA de ocho bits, sin entrelazar, de hasta 12 MB y 8 294 400 píxeles. Para cada una, reemplaza la ruta y el folio por los reales.

```sh
python harness.py style reference art-references/sala.png --rights own --proof boceto-local-01
python harness.py style check
```

Con permiso de un tercero usa `--rights authorized` y un folio que identifique el respaldo privado. No introduzcas datos personales ni claves. El harness guarda la huella y la declaración. Rechaza duplicados y detecta cambios de archivo. Si reemplazas una referencia, retira su entrada de `references` y registra la nueva. Revisa los [derechos comerciales](rights.md) aparte.

Cada referencia se compara con la paleta en hasta 4096 muestras visibles. Un píxel a más de 60 unidades de distancia euclídea RGB se cuenta en `outside`. Sirve para detectar diferencias grandes de color. La iluminación altera las muestras y la revisión de forma, materiales y composición sigue requiriendo criterio artístico. Para siluetas y mallas consulta [model](model21.md).

La comprobación de la escena y de UI es opcional. `scene_checked` y `ui_checked` indican lo que realmente se comparó. Una diferencia de color, fuente o estilo se identifica por campo y devuelve código 1. Los rasgos de movimiento y sonido orientan al agente. Para comprobarlos usa [el análisis de escenas](polish21.md), [la escucha por estados](sound21.md) y pruebas con jugadores.
