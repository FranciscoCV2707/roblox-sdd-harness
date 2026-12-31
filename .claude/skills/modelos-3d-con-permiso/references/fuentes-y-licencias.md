# Procedencia y permisos del modelo

Registra el archivo concreto, su autor y su origen. Una etiqueta de catálogo es un indicio. Comprueba que quien ofrece la descarga tenga derechos sobre la malla, cada textura y los diseños representados. Verifica también el permiso para modificar el recurso, usarlo en el juego y distribuirlo mediante Roblox. Si tienes dudas, conserva el objeto como pendiente.

## Fuentes

- El [índice de Mint](https://github.com/mintdotgg/mint-threejs-skills/tree/8154839b302eb3cc1ede5417785c5761d847e2df) está fijado por revisión y SHA-256. El aviso MIT de `tools/rbx/LICENSE-mint32.txt` corresponde al índice. La descarga automática exige que los metadatos del modelo individual coincidan con su identificador y declaren CC0. El programa contrasta medidas y triángulos, además de bytes y SHA-256 si el proveedor los informa. Guarda una copia local de la evidencia para reutilizar la descarga.
- Para [Sketchfab](https://sketchfab.com) la búsqueda es opcional. Descarga manualmente el GLB desde una cuenta autorizada. Con una URL de modelo reconocida, `registrar` consulta su ficha pública y contrasta los datos de licencia. La persona responsable comprueba que el archivo corresponde a esa ficha.
- Para un archivo de un artista, un paquete descargado o una obra propia usa `registrar`. Revisa por separado cualquier restricción de sus texturas. El programa no interpreta el contenido de contratos o recibos.

## Evidencia admitida por el harness

Indica `--autor` y un alias único con `--como`. Para los recursos de terceros, añade la página HTTPS pública mediante `--fuente` y la confirmación real de la persona que revisó el archivo mediante `--confirmado-por`. Evita URLs privadas o con parámetros. Registra cualquier modificación con `--cambios`, incluidos los cambios de materiales y geometría.

| Valor de `--licencia` | Prueba en `--prueba` |
|---|---|
| `own` | Archivo de trabajo del autor, por ejemplo un proyecto de Blender. Se registra su SHA-256. Conserva el original. |
| `CC0` | `https://creativecommons.org/publicdomain/zero/1.0/` para el modelo comprobado |
| `CC-BY-3.0` | `https://creativecommons.org/licenses/by/3.0/` |
| `CC-BY-4.0` | `https://creativecommons.org/licenses/by/4.0/` |
| `MIT` | Archivo UTF-8 con el aviso íntegro, incluida la línea de copyright del titular, aplicable a ese recurso |
| `contract` | Documento local con la autorización revisada para este modelo y destino |
| `AI` | Documento local con la procedencia y las condiciones aplicables al resultado concreto |

El proceso automático de Mint guarda los metadatos del proveedor. Las altas manuales de CC0 también requieren confirmación humana. El harness deja fuera licencias desconocidas, contradictorias o no admitidas como NC, ND, SA y uso editorial. Una descarga gratuita, una atribución o una silueta modificada por sí solas no acreditan permiso.

Mantén los comprobantes privados en la biblioteca local. `CREDITOS.md` reúne autoría, fuente y licencia, además de las modificaciones declaradas en CC BY y el aviso MIT cuando corresponda. Revisa que los créditos lleguen a los jugadores antes de publicar y conserva el texto del aviso con el recurso. Vuelve a revisar las pruebas si sustituyes el archivo o cambia cualquier ID de Roblox.
