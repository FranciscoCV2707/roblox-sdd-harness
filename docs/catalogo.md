# Buscar antes de modelar

El catálogo integrado contiene enlaces a fichas CC0 revisadas individualmente. Los recursos se guardan fuera de Git. Para una tarea de arte empieza con una búsqueda local y muestra como máximo tres opciones.

```sh
python harness.py assets search "server rack" --cc0 --limit 3
python harness.py assets search "gaming computer" --low-poly
python harness.py assets search "laptop" --online
python harness.py assets fetch ph-classic_laptop
python harness.py assets licenses --audit
```

La consulta local usa el índice incluido y las últimas respuestas de los proveedores. Con `--online` descarga los índices públicos de modelos de [Poly Haven](https://polyhaven.com/our-api) y [ambientCG](https://docs.ambientcg.com/api/v3/) a lo sumo una vez al día por copia. Se piden los modelos públicos de Poly Haven y los primeros 100 de ambientCG. La búsqueda por palabras ocurre en tu máquina. Puedes usar inglés para los catálogos externos. No se envía la descripción de tu trabajo. `RBX_ASSETS_OFFLINE=1` o `RBX_SKILLS_OFFLINE=1` desactivan las peticiones. Un error del proveedor se muestra en warnings. El indicador low poly depende de la etiqueta del sitio o de un recuento declarado de hasta 3,000 polígonos. Confirma los triángulos del archivo antes de usarlo.

## Importación

- Para Poly Haven el identificador empieza por `ph-`. La descarga individual usa la API oficial sin cuenta, verifica cada archivo contra sus metadatos y empaqueta glTF 1K, su buffer y sus texturas como GLB. Solo se admite el conjunto descrito y hasta 48 MiB. Abre la ficha si no existe esa variante.
- Las demás fuentes tienen descarga manual. No se automatizan sitios con restricciones ni se extraen ZIP de terceros. Comprueba la ficha, el autor, la licencia de todas las partes y las texturas. Si procede exporta **un modelo** como GLB con recursos internos desde Blender. Nunca actives scripts de un archivo ajeno. Usa por ejemplo `python harness.py assets fetch server-rack-42u --file "mi rack.glb" --confirm-source`. Esa confirmación es una declaración de quien aportó el archivo.
- Revisa `build/imports/ID/model.glb` y `license.json`. La ficha enlaza al autor y la evidencia, incluye fecha, archivos de origen, transformación y SHA-256. El estado inicial siempre requiere revisión. La auditoría local compara procedencia y bytes con el registro. No autentica titulares ni autoriza a publicar. Un catálogo eliminado o incompleto puede requerir renovar el índice.

## Política

Solo se admiten candidatos [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.es). Otros avisos de dominio público, CC BY y CC BY-SA requieren revisión por separado. Se bloquean licencias desconocidas, NC y ND. Revisa derechos de terceros, logos y marcas visibles incluso con CC0. La etiqueta “gratis” no acredita la licencia. Si no hay una opción documentada, usa los [generadores propios](assets.md).
