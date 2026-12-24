# Iconos y atlas para Roblox

El cliente generado puede dibujar los símbolos de sus controles en una retícula de 16 × 16 con rectángulos de color. Este modo funciona sin IDs de Roblox, sin subir imágenes y sin instalar software adicional. Para una pantalla con muchos iconos puedes utilizar un atlas, una imagen que reúne varios recortes.

## Exportar el kit

```powershell
python harness.py ui icons --list
python harness.py ui icons play bag gear --theme laguna --states --size 64
python harness.py ui icons heart coin bolt --pixel --size 48 --color "#FFCC44"
```

Sin nombres ni archivos de entrada se exportan los 28 iconos originales. El modo normal genera líneas suavizadas. Con `--pixel` se amplía la retícula del cliente sin interpolar. Elige entre 16 y 512 px por celda, en múltiplos de 16 en modo pixel. Si el atlas supera 2048 px por lado o 128 recortes, divide el lote.

`--theme` toma los colores del tema de interfaz. Puedes reemplazarlos con `--color`, `--hover`, `--pressed` y `--disabled`, usando comillas alrededor de los códigos hexadecimales. Activa `--states` para generar los cuatro estados de cada icono. Estos son recursos visuales. Usa también texto, movimiento o contornos para comunicar foco, pulsación y disponibilidad.

Cada ejecución crea una carpeta independiente en `build/ui/icons/`. El informe indica la ruta en `output`. Contiene un PNG individual por recorte, la imagen combinada `atlas.png`, los tamaños y huellas en `atlas.json` y una tabla de coordenadas en `atlas.luau`. Conserva los archivos elegidos fuera de build antes de limpiarlo.

Para comprobar el resultado sustituye el nombre de ejemplo por la carpeta obtenida. La orden reconstruye los archivos con las mismas entradas, compara los bytes y avisa si cambió una fuente o un recorte.

```powershell
python harness.py ui atlas-check build/ui/icons/kit-xxxxxxxx
```

## Incorporar sprites propios

```powershell
python harness.py ui icons play --sprite gema=assets/gema.png --size 128
python harness.py ui inspect-pixel arte/paquete/manifest.json
python harness.py ui icons --pixel-studio arte/paquete/manifest.json --size 128
```

Usa `--sprite` por cada entrada manual. El identificador debe ser único, empezar con una letra y tener hasta 40 caracteres en minúsculas, números y guiones. Para Pixel Studio, extrae el paquete portable-v1 en una carpeta del proyecto. La herramienta coteja los PNG con el manifiesto, los enumera como `sprite-001`, `sprite-002` y así sucesivamente, y conserva el origen y SHA-256. Los nombres numerados dependen del orden del manifiesto.

Los PNG externos conservan sus colores y tamaño de recorte. El modo pixel y los estados solo modifican los iconos del kit. Usa RGB o RGBA de 8 bits sin entrelazado y hasta 4 MiB por archivo. Ajusta la celda al lado más largo. Los recortes dejan al menos dos píxeles de margen transparente. La herramienta procesa los PNG localmente. No abre Pixel Studio ni consulta a su proveedor.

## Usar el atlas en Studio

Si eliges esta opción, revisa primero [autoría y permisos](rights.md), conserva las atribuciones y coloca la copia elegida del atlas en `assets/` para registrarla. Las fuentes y la salida permanecen pendientes de aprobación comercial. Verificar un archivo solo confirma su integridad.

Tras autorizar el uso y asignar la imagen a la propiedad Image en Studio, copia el contenido de `atlas.luau` a un ModuleScript llamado IconAtlas en ReplicatedStorage. El siguiente ejemplo supone un LocalScript dentro de un ImageLabel o ImageButton y el kit de cuatro estados.

```luau
local atlas = require(game:GetService("ReplicatedStorage"):WaitForChild("IconAtlas"))
local icon = script.Parent
local entry = atlas["play.normal"]
icon.ImageRectOffset = entry.offset
icon.ImageRectSize = entry.size
```

Las coordenadas de [ImageLabel](https://create.roblox.com/docs/reference/engine/classes/ImageLabel) se expresan en píxeles. Comprueba que la imagen de Studio conserva las dimensiones del atlas y que el control respeta la proporción del recorte. Para pixel art usa `Enum.ResamplerMode.Pixelated` en ResampleMode. Prueba los estados con mando y pantalla táctil además del ratón.
