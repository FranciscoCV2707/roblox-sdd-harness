# Proyectos de audio editables

Todos los adaptadores son opcionales. `audio bridge` crea datos locales sin ejecutar código externo, importar bibliotecas de instrumentos ni conectar servicios. Usa el plan en `build/audio/ID/plan.json`, la ruta relativa `--plan archivo.json` o valores de prueba si aún no hay plan. `--brief` sustituye el texto para Music Skill. El motivo de los dos formatos de partitura se construye a partir de semilla, compases, modo, tonalidad y tempo. Es un boceto alternativo al render del harness.

```powershell
.\Roblox.cmd audio bridge music-skill bosque
.\Roblox.cmd audio bridge audio-as-code bosque
.\Roblox.cmd audio bridge sfx-skill bosque
.\Roblox.cmd audio bridge loopsmith bosque
```

Cada resultado indica el archivo en `build/audio-bridges/ID/PROVEEDOR` y su SHA-256. Elige otro ID si modificaste la copia. Los títulos se acortan a 80 caracteres. Los efectos usan letras minúsculas, números y guion bajo, hasta 32 caracteres. El guion se convierte en guion bajo y se rechazan colisiones.

## Apertura local

Utiliza solo una instalación local que hayas revisado. Las siguientes órdenes son para el directorio del proyecto exportado. Sustituye las rutas a los programas y a la configuración. El harness deja pendientes la validación con el proveedor, la audición y los permisos.

- [Music Skill](https://github.com/owoevan-dev/music-skill) recibe [music-production/v1](https://github.com/owoevan-dev/music-skill/blob/main/skills/music-production/references/schema.md) y un bucle con tres capas. Valida con `python RUTA/studio.py validate song.json` y renderiza con `python RUTA/studio.py render song.json --config RUTA/config.json --output toma1`. Revisa las capas y la unión del bucle.
- [Audio as Code](https://github.com/joaoCarvalho1000/audio-as-code) recibe [Song v1](https://github.com/joaoCarvalho1000/audio-as-code/blob/main/schemas/song-v1.schema.json). Ejecuta `aac validate song.json` y `aac render song.json -o mezcla.wav --stems capas --report informe.json`. Exporta MIDI con `aac midi song.json -o prueba.mid`. Revisa las colas de los instrumentos antes de repetir.
- [SFX Skill](https://github.com/owoevan-dev/sfx-skill) recibe [sound-effects/1](https://github.com/owoevan-dev/sfx-skill/blob/main/skills/sound-effects/references/project-format.md) con recetas de síntesis y dos variantes. Ejecuta `python RUTA/sfx.py validate project.json` y `python RUTA/sfx.py render project.json --output toma1`. Escucha las variantes. Las recetas aproximan materiales y eventos, por ejemplo un golpe de madera para el paso.
- [LoopSmith](https://github.com/bb82dabn/loopsmith) recibe [ComposerSettings](https://github.com/bb82dabn/loopsmith/blob/main/src/music/types.ts) para `generateComposition(settings)` de `@loopsmith/core`, paquete local del proyecto. También puedes pasar los controles a su interfaz. `settings.json` contiene parámetros, no un proyecto con notas. El objetivo se limita a 30–120 segundos, el generador redondea a frases y exige 12 compases como mínimo. Exporta WAV y verifica duraciones antes de combinar capas.

## Derechos y distribución

Se revisaron las condiciones publicadas el 25 de diciembre de 2026. Comprueba otra vez la revisión que utilices. Las cuatro bases de código declaran MIT. Music Skill exceptúa tres anfitriones de complementos bajo GPL-3.0-or-later y conserva [avisos de terceros](https://github.com/owoevan-dev/music-skill/blob/main/THIRD_PARTY_NOTICES.md). Los bancos, grabaciones y complementos añadidos pueden tener restricciones distintas. [SFX Skill](https://github.com/owoevan-dev/sfx-skill/blob/main/THIRD_PARTY_NOTICES.md) también separa sus fuentes. LoopSmith documenta [estadísticas de corpus con atribución CC BY 4.0](https://github.com/bb82dabn/loopsmith/tree/main/corpus) y obligaciones propias del codificador si redistribuyes la aplicación.

Los bocetos de este puente usan síntesis y parámetros, sin incorporar software, muestras ni corpus externos. La licencia del programa por sí sola no acredita los derechos del audio. Guarda autoría, revisión del programa, licencias de cada entrada y permisos para subir, promocionar y monetizar la obra y la grabación en Roblox. La salida permanece pendiente hasta revisar todo ello.

## ACE-Step 1.5 opcional

```powershell
.\Roblox.cmd audio ace bosque --prompt "Bosque en calma, percusión liviana y timbres de madera"
```

Esto genera solo `build/audio-bridges/bosque/ace-step/request.json`. Utiliza tempo, tonalidad y semilla del plan cuando existe, un pedido instrumental y duración entre 10 y 90 segundos. El texto del pedido debe describir música original. No incluye grabaciones de referencia, rutas de entrada, tokens ni letras del usuario.

Con el [servidor local de ACE-Step](https://github.com/ACE-Music/ACE-Step-1.5/blob/main/docs/en/API.md) ya preparado por ti, puedes repetir la orden con `--submit-local` y, opcionalmente, `--port 8001`. El adaptador comprueba `/health` y exige que `/v1/models` declare `acestep-v15-turbo` con `is_loaded: true`. Una API anterior o que requiera clave puede rechazar la operación. Solo admite HTTP a 127.0.0.1, sin proxy ni redirecciones. No arranca el servidor ni instala los pesos. Usa una instancia de confianza configurada para funcionar desconectada. La política de red del proceso externo depende de tu instalación.

La primera orden explícita encola una toma. Repite la misma orden con la misma opción tras unos segundos para consultar. Cada llamada consulta una vez y evita reencolar. Si se perdió la respuesta inicial, revisa la cola local antes de cambiar de ID. En estado `received` quedan `take.wav` y `receipt.json` con la huella y los datos técnicos. Acepta un WAV PCM mono o estéreo menor a 20 MB, entre 8 y 48 kHz. Comprueba duración, sincronía, final y calidad antes de importar. La respuesta es una mezcla y no incluye capas adaptativas.

El [código](https://github.com/ACE-Music/ACE-Step-1.5) y la [ficha del modelo](https://huggingface.co/ACE-Music/Ace-Step1.5) declaran MIT y los autores permiten resultados comerciales. Comprueba el origen y versión de todos los pesos locales, adaptaciones y material de entrada. El servidor puede usar otros recursos y una pista puede resultar similar a una existente. Guarda esas comprobaciones por separado. El recibo no da una aprobación comercial.
