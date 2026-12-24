# Auditoría de derechos de una compilación

Ejecuta estos comandos desde el juego generado. En Windows sustituye `python3 harness.py` por `.\Roblox.cmd`.

```bash
python3 harness.py verify
python3 harness.py rights inventory
python3 harness.py rights init
python3 harness.py rights check --json
```

`inventory` solo lee. `init` crea una vez `compliance/asset-registry.json` con las huellas detectadas y deja los permisos pendientes. `check` termina con código 1 si hay incidencias. En `build/compliance/` escribe `commercial-audit.json`, `pending-review.md`, `CREDITS.md` y `THIRD_PARTY_NOTICES.md`. Los informes se vuelven a generar y son privados. Antes de distribuirlos incluye los textos completos exigidos y elimina las referencias privadas.

## Qué se inspecciona

El escáner recorre los archivos de `src/` y `assets/` salvo el manifiesto de la tubería de arte, las importaciones con `usage.json`, el XML de `build/game.rbxlx` y los IDs visibles en código o propiedades. Para una prueba de Studio puedes registrar los identificadores que viste en `build/observed-assets.json`.

```json
{"build_sha256": "HUELLA_DE_LA_COMPILACION", "ids": ["rbxassetid://12345"]}
```

Declara en `declared_ids` los identificadores dinámicos o externos adicionales. Consulta de nuevo `rights inventory` y añade las fichas de los nuevos IDs con su huella. Una referencia remota se identifica por la huella de su URI, que no prueba el contenido servido. Documenta su versión en `revision` y vuelve a comprobar en Roblox los permisos y el contenido actual antes de publicar. Para detectar dependencias internas de binarios, cargas dinámicas, fuentes, sonidos, marcas y recursos de terceros hace falta revisar también el material original y el juego en ejecución.

## Completar el registro

- Para cada recurso documenta `author`, `source`, `proof`, `modifications`, `license`, `credit` y `dependencies`. Las dependencias son claves del inventario, por ejemplo la textura de un modelo. Divide los materiales con distinta licencia en fichas separadas. Los comprobantes sensibles permanecen fuera del repositorio. Registra referencias internas en lugar de datos de pago.
- Se aceptan las categorías `own`, `CC0-1.0`, `CC-BY-4.0`, `MIT`, `OFL-1.1`, `CreatorStore`, `AI` y `contract`. Para obras ajenas aporta origen HTTPS y, en licencias públicas, también el enlace HTTPS a la licencia en `proof`. Registra avisos obligatorios en `credit`. Para IA añade `model`, `plan`, `terms` y `references`. Para Creator Store documenta la experiencia y su titular en `experience`.
- Solo tras revisar el alcance del uso marca `commercial`, `roblox` y `third_party_checked` por ficha. Revisa aparte el derecho a redistribuir los archivos fuente. Si falta algún permiso, sustituye el material por uno propio documentado y recompila.
- El responsable completa `reviewed_by`, `reviewed_on` en formato AAAA-MM-DD, `dynamic_notes` para las referencias dinámicas y `runtime_reviewed` tras la prueba en Studio. Comprueba de nuevo los cambios antes de actualizar `build_sha256` y las huellas desactualizadas.

El resultado valida la coherencia de declaraciones locales. La identidad del revisor y la validez jurídica de los permisos requieren verificación independiente. Los controles de `delivery check` se mantienen y pueden ser más restrictivos para modelos de terceros. Consulta las [condiciones de Roblox](https://en.help.roblox.com/hc/en-us/articles/115004647846-Roblox-Terms-of-Use), las [condiciones de Creator Store](https://en.help.roblox.com/hc/en-us/articles/21308223046932-Creator-Store-Terms), el [resumen de CC0](https://creativecommons.org/publicdomain/zero/1.0/deed.es) y el [origen de la plantilla](origen.md).

El campo `alternatives` propone hasta tres modelos del catálogo local por nombre para mallas cuestionadas. Ninguna sugerencia se importa ni se da por aprobada. Los glTF con archivos externos requieren declarar en la ficha las dependencias de imágenes y búferes locales. Las rutas externas y los IDs calculados se remiten a revisión. Los contenedores binarios y el código arbitrario no se pueden resolver de forma exhaustiva mediante este análisis.
