# Sonido, música, iconos y tipografías

Busca fichas de autores y paquetes desde una terminal en la raíz del proyecto. El índice es local. Se puede consultar sin cuentas, suscripciones ni acceso a internet. El comando no descarga archivos, no instala fuentes y no publica nada en Roblox.

```sh
python harness.py media search "teclado caja registradora" --kind sound
python harness.py media search "música tranquila para el ciber" --kind music
python harness.py media search "iconos redondos" --kind icon
python harness.py media search "terminal español" --kind font
python harness.py media search --limit 50
```

Cada coincidencia incluye un identificador, autor, tipo, página de procedencia, evidencia de licencia y fecha de revisión. El buscador prioriza las coincidencias en el título y el identificador y reconoce etiquetas en español e inglés. Ignora acentos y mayúsculas. Usa `--kind` para excluir otras categorías y `--limit` de 1 a 50 para limitar la salida. El valor inicial es 8. En un encargo de IA, bastan una o dos opciones.

## Selección inicial CC0

| Uso posible | Fuentes |
| --- | --- |
| Cobro de un pedido, teclado, notificaciones | [Free Sound Effects Pack](https://blackribbonstudios.itch.io/free-sound-effects) |
| Puertas, pasos, máquinas | [800 Free Game Sound Effects](https://untamedpixels.itch.io/gamesoundeffects), con autores originales en `LICENSES.txt` |
| Ambiente del ciber y la tienda | [Saucer Lane](https://sheetwise.itch.io/saucer-lane-cafe-bgm-loops) y [Soft Rooms](https://sheetwise.itch.io/soft-rooms-bgm-loops) |
| Minijuego retro o cambio de nivel | [Byte Lanterns](https://sheetwise.itch.io/byte-lanterns-chiptune-loops) y [High Quality 16-bit RPG Music](https://hydrogene.itch.io/high-quality-16-bit-music) |
| Iconos de la interfaz | [Pixel UI Icons](https://verzatiledev.itch.io/pixel-ui-icons) y [Game Icon Pack](https://nieobie.itch.io/free-icons) |
| Rótulos, diseños de pantalla y gráficos de la terminal | [Public Pixel](https://ggbot.itch.io/public-pixel-font) y [Hearthmark 5x7](https://colefoster.itch.io/hearthmark-5x7-font) |

Antes de usar un archivo abre su ficha y comprueba la licencia incluida en la descarga y los derechos de sus componentes. En recopilaciones, confirma el autor y la licencia de la pista o icono concreto. Si hay contradicciones, deja el recurso fuera. Guarda el origen, la fecha, el nombre de archivo y la evidencia de los derechos aplicables. [CC0](https://creativecommons.org/publicdomain/zero/1.0/deed.es) cubre el uso comercial y la adaptación en la medida indicada por sus términos. Revisa por separado marcas, imágenes de terceros y condiciones de publicación en Roblox. El índice no verifica la compatibilidad con Studio ni concede permiso de publicación.

## Fuentes con licencia OFL

```sh
python harness.py media search "JetBrains" --kind font --allow-ofl
```

La opción se aplica a esta búsqueda y únicamente amplía las candidatas tipográficas. [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono/blob/master/OFL.txt) e [Inter](https://github.com/rsms/inter/blob/master/LICENSE.txt) figuran por separado bajo la SIL Open Font License 1.1. Consulta el texto completo de la versión que descargues. Al redistribuir la fuente conserva sus avisos de copyright y la licencia. Antes de modificarla revisa los nombres reservados y las condiciones de distribución. Estas fuentes quedan fuera del catálogo CC0 de `assets search`.
