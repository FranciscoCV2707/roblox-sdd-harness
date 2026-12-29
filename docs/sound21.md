# Escuchar el juego por estados

Trabaja con una toma existente de [audio](audio.md), por ejemplo `arena`. Los tres comandos verifican las huellas de la toma y funcionan sin cuenta ni conexión. Los resultados se quedan en `build/audio/arena/takes/main/` o en la carpeta que elijas con `--take`. Conserva las pruebas de licencia y las evaluaciones importantes fuera de `build`, en un archivo privado.

## Comparar niveles y transiciones

```powershell
python harness.py sound compare arena --from-state menu --to-state action
python harness.py sound compare arena --from-state explore --to-state action --at 2.2 --sync bar --fade-beats 2
```

Elige estados presentes en `manifest.json`. En la receta de mareas puedes comparar `travesia` y `tormenta`. El comando aplica las ganancias del plan sobre las capas de música alineadas, en mono y con volumen maestro unitario. Omite efectos, voz, atenuación de diálogo, espacialización y transcodificación de Studio. Un reemplazo completo con `audio import --slot mix` solo dispone de la capa `base`.

- Requiere FFmpeg instalado con [loudnorm](https://ffmpeg.org/ffmpeg-filters.html#loudnorm). El proceso recibe PCM por una tubería y devuelve medidas de entrada. Si falta, sigue disponible `audio check` para los picos digitales y RMS.
- `loudness.json` contiene sonoridad integrada en LUFS, rango en LU y pico real en dBTP de cada estado y del fundido. El informe se actualiza en cada comparación. Un `delta_lu` positivo indica que el destino suena más fuerte. Los valores no medibles aparecen como `null`. Comprueba si un silencio fue intencional. Para una pieza muy corta, el rango aporta poca información.
- El aviso `--max-gap 4` orienta la escucha. Superar `--max-peak -1` devuelve código 1 y propone una reducción. Son umbrales locales ajustables. Corrige los niveles en otra toma y mide de nuevo.
- `--at` indica el segundo de la petición en una vuelta. `--sync beat` espera al pulso y `--sync bar` al compás de 4/4. El fundido dura entre 0.25 y 4 pulsos. El WAV indicado en `preview` contiene cuatro pulsos previos, la transición y cuatro pulsos posteriores, con continuidad al cruzar el final del bucle. Si hace falta, `preview_gain` atenúa solo esa copia. Conserva el WAV como material privado de prueba.
- El [mezclador de Roblox](../tools/audio/README.md) admite cambios al pulso con `BeatSync`. El fundido por compás es un ensayo local. Comprueba el comportamiento del cliente en Studio.

## Combinar grabaciones y efectos sintetizados

Usa un banco de `step`, `impact` o `door` ya presente en el plan de la toma. Para los pasos sobre madera el render debe incluir `--surface wood`. Prepara una ficha local por lote con los datos reales de tus archivos. Este ejemplo muestra los campos para una grabación propia.

```json
{
  "schema": 1,
  "files": [
    {
      "wav": "grabaciones/paso-uno.wav",
      "author": "<autor>",
      "license": "own",
      "source": "<origen>",
      "proof": "<referencia privada de la sesión>",
      "modifications": "Recorte, ajuste de ganancia y retardo",
      "gain_db": -1.5,
      "delay_ms": 4,
      "cents": 0
    }
  ]
}
```

```powershell
python harness.py sound bank arena --event step --surface wood --recordings grabaciones/banco.json --to pasos
python harness.py audio check arena --take pasos
python harness.py audio listen arena --take pasos
```

- Se reemplazan las primeras posiciones del banco en orden. Las demás conservan sus sonidos. Sin `--surface` se emplea el banco principal. El límite es el número de posiciones de ese banco. El proceso rechaza duplicados exactos, audio saturado y efectos de más de cinco segundos.
- Usa WAV PCM16 mono a 32 kHz de hasta 2 MB o añade `--convert` para la conversión con FFmpeg local del importador de audio. Puedes fijar `sha256` del original. Los cambios opcionales son `gain_db` entre −6 y +3, `delay_ms` entre 0 y 15 y `cents` entre −25 y +25. La afinación usa interpolación lineal y también cambia la duración. Conserva un ataque puntual para controles que exigen respuesta inmediata.
- Cada ficha requiere autor, licencia, origen, evidencia y modificaciones. Para `CC0-1.0`, `CC-BY-4.0` o `contract` usa una fuente HTTPS. Para Creative Commons añade evidencia HTTPS y en CC BY incluye `credit`. Los enlaces se evalúan localmente. La toma conserva las huellas del WAV y de la declaración. Guarda aparte la ficha y sus respaldos para completar `audio rights arena --take pasos --init` y la [revisión de permisos](audio.md). La importación deja esa revisión pendiente.

## Distinguir repetición de fatiga

```powershell
python harness.py sound listen arena --take pasos --init
python harness.py sound listen arena --take pasos
```

Con `--init` se crea una sola vez `listening.json` vinculada al manifiesto. Antes de completarla, escucha el juego con los dispositivos anotados. Conserva solo las sesiones realizadas. En cada una registra `device`, al menos tres vueltas en `loops`, `fatigue` de 0 a 4 (0 equivale a ninguna y 4 a mucha), `masked` si se oculta algún aviso o diálogo, `repetitive` si la repetición molesta y observaciones en `notes`. Los dos indicadores admiten `true` o `false`. Vuelve a ejecutar sin `--init`. Una fatiga de 3 o 4 o un indicador afirmativo da recomendaciones y código 1.

El diagnóstico automático también funciona sin ficha. Cuenta archivos PCM distintos y compara el patrón de signos de los primeros 80 ms desde el ataque. Una misma grabación con retardo o volumen diferente puede seguir sonando repetitiva. Dos ataques parecidos son una pista para escuchar, nunca una prueba de identidad. Con `score.json` presente, revisa patrones rítmicos e informa por voz del desplazamiento medio y la desviación respecto a la semicorchea más cercana, además del recorrido de intensidades. El swing o un ostinato pueden ser decisiones deliberadas. Para probar otro fraseo usa la [interpretación propia con --groove](audio.md).

La ficha refleja lo declarado por quienes escucharon. Ningún resultado sustituye la prueba en Studio, la aprobación de derechos o la decisión de publicar.
