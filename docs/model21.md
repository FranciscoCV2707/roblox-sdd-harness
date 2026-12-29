# Acabado de mallas y revisión de movimiento

Utiliza `model` después de [generar una pieza](production.md) o con un GLB propio registrado mediante `art init`. El proceso toma el ancho en studs y el presupuesto de triángulos del encargo. Los resultados se guardan en una carpeta nueva bajo `build/art/ID/model-*/preview/`. Conserva las fuentes que elijas antes de limpiar `build`.

## Primera prueba

Desde la raíz del proyecto, con Blender 4.3 o posterior, glTF y Cycles disponibles, ejecuta lo siguiente una sola vez para crear el encargo y la criatura de ejemplo.

```sh
python harness.py art init viajera --kind creature --purpose "Guiar al jugador en un cruce" --style "Pelaje cobre y bufanda verde" --signature "Cola curva y pata en alto" --width 3
python harness.py art make viajera tools/art/recipes/moss.json
python harness.py model viajera --quads --atlas 256
python harness.py model viajera --ratio 0.8
```

Cada ejecución parte del original. Para ensayar la siguiente operación sobre una propuesta, añade `--source` con la ruta relativa al proyecto de su `candidate.glb`. Así también puedes revisar la salida de `art production` o `art puppet`. Usa barras `/` incluso en Windows. Solo se admiten GLB autocontenidos, sin enlaces a otros archivos, de hasta 64 MiB y 300 000 triángulos por modelo.

## Qué mirar en los resultados

- **Densidad de textura.** Con `model viajera --resolution 512 --density 32` se estima cuántos píxeles del mapa corresponderían a un stud. Sustituye 512 por el lado de tu textura cuadrada y 32 por tu objetivo. Se calcula la raíz de la relación entre área UV en píxeles y área transformada en studs cuadrados. Los percentiles 10, 50 y 90 se ponderan por superficie. Con objetivo explícito, al menos el 80 % de la superficie debe quedar dentro de ±25 % de lo solicitado. Las UV puntuales de una paleta, como la del ejemplo, dan área cero. En ese caso mide el atlas nuevo. El cálculo ignora solapamientos y anisotropía, así que conviene revisar también el patrón de cuadros.
- **Acabados.** `--atlas 256` acepta lados de 128, 256, 512 o 1024. Genera albedo, normales tangentes y oclusión ambiental en `albedo.png`, `normal.png` y `ao.png`. Las tres imágenes corresponden a la capa UV `HarnessAtlas` de `atlas.blend`. El albedo está conectado y los otros dos mapas quedan empaquetados para revisión. El horneado usa la superficie de la propia malla. Para transferir detalle de otra escultura prepara una proyección en Blender. El archivo `candidate.glb` conserva los materiales previos al atlas. Verifica la asignación de canales, costuras y luz rasante en el editor antes de exportar. El informe guarda la densidad de la malla preparada en `original_texels` y la del atlas en `texels`.
- **Retopología asistida.** `--quads` une pares compatibles respetando discontinuidades de UV y material en `candidate.blend`. `--ratio 0.8` intenta conservar el 80 % de los triángulos y luego une pares. Admite valores entre 0.25 y 0.95. Puede relajar la reducción para conservar materiales. Revisa el recuento real de `after.triangles`. Se reimporta la exportación triangulada y se revisan presupuesto, mallas, UV, materiales, texturas y geometría. Una deriva de centro o tamaño superior al 5 % de la dimensión mayor, una reducción sin ahorro o una coincidencia de contorno inferior al 95 % en alguna vista generan incidencias. Comprueba el flujo de aristas antes de montar el esqueleto.
- **Familia visual.** Para contrastar dos encargos existentes usa `model viajera --family companera`. Ambas piezas se encuadran de frente y de perfil, con fondo transparente y 128 px por lado. `family_views` mide la intersección sobre unión de las siluetas y el solapamiento de los histogramas de color visible. El umbral orientativo es 0.60 para forma y 0.45 para color. Se comparan además metal, rugosidad y presencia de mapas normales. Una diferencia genera un aviso para revisar si el contraste ayuda a distinguir funciones o rompe la identidad. El color renderizado depende de la luz. Evalúa los acabados reales, especialmente si los parámetros vienen de mapas.

## Revisar los fotogramas intermedios

```sh
python harness.py art puppet viajera tools/art/rigs/moss.json --size 128
```

Toma la carpeta `output` de la respuesta y sustituye `CARPETA` por ella en el siguiente comando.

```sh
python harness.py model viajera --source CARPETA/puppet.glb --fps 24 --loop
```

Se admite un clip con un esqueleto y todas las mallas vinculadas. La comprobación se realiza sobre el GLB reimportado. Elige de 1 a 60 muestras por segundo, hasta 240 intervalos y 8 millones de vértices evaluados. Se incluyen ambos extremos y las muestras entre poses. `motion.samples` informa tiempo, desplazamiento y razón de longitud de las aristas frente a la geometría sin deformar. Si alguna se acorta por debajo de 0.55 o se estira por encima de 1.5, consulta la muestra y los huesos implicados en `motion.bad_frames`. Corrige pesos y añade aristas alrededor de la articulación antes de repetir. Con `--loop`, el salto máximo del último al primer fotograma debe quedar dentro del 0.1 % del ancho del encargo. Comprueba también apoyo, aceleración y cruces de superficies. Los cambios de topología y el atlas requieren una malla estática antes de animar.

## Entorno y lectura del informe

El comando utiliza el Blender de `art doctor` o la ruta absoluta de un ejecutable de confianza seleccionada en `RBX_MODEL_BLENDER`. Permite probar otra instalación sin modificar la principal. Por ejemplo, en una sesión de PowerShell puedes definir `$env:RBX_MODEL_BLENDER = 'C:\Program Files\Blender Foundation\Blender 4.3\blender.exe'` si esa es tu ruta. Usa una copia local, sin rutas de red UNC. El proceso solo recibe las variables de sistema y de límites de CPU seleccionadas. Su perfil y carpetas temporales se eliminan al salir. Se ha probado con Blender 4.3.2. Cada proceso arranca con perfil temporal, preferencias de fábrica, ejecución automática de scripts desactivada y modo sin conexión de Blender. Hereda el límite de hilos de [los perfiles](perfiles.md) y dispone de cinco minutos. No descarga complementos ni ejecuta los scripts de las guías externas. Para consultar las fichas opcionales usa `art guides viajera --task materials` o `--task motion` según [la guía del taller](art.md).

Inspecciona `report.json`, las diferencias de contorno y las huellas de `receipt.json`. Si hay incidencias, `passed` es falso y el comando devuelve 1. Un error de importación o pérdida de materiales descarta la propuesta. Los controles técnicos dejan pendientes la aprobación artística, [los derechos](rights.md) y [la prueba en Studio](artcapture.md). Ninguna operación instala el resultado ni modifica el modelo registrado.
