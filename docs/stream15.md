# Derivados de audio y empaquetado por bloques

Desde 13.5.0, una segunda producción puede reutilizar por separado el informe técnico, el reproductor y el mezclador de ensayo silencioso de una toma. En PowerShell prueba dos veces la misma orden.

```powershell
.\Roblox.cmd --power ultraeco audio production mareas --recipe examples/audio/tides.json --studio
```

Los indicadores `qa_cached`, `player_cached` y `rehearsal.cached` describen esas tres etapas. `render.cached` corresponde a las grabaciones. Las huellas dependen de los archivos de entrada, la versión, los módulos de cada etapa y el contenido de los derivados. El mezclador también comprueba Rojo y sus plantillas. Una toma alterada detiene la ejecución. Si cambia el HTML o la revisión técnica, se reconstruye el derivado afectado. Los cambios manuales del mezclador se conservan y se informa del conflicto.

Con Ultra Eco, con `--external` o si las pistas superan 24 MiB, abre `player.html` y selecciona los WAV de la toma. Se verifican antes de reproducirlos. Las capas se decodifican en serie para reducir el pico de memoria y empiezan al mismo tiempo. Los efectos se cargan cuando se solicitan. El asistente de escucha sigue sin requerir red. En los demás perfiles una toma pequeña se incrusta por bloques en el HTML. Compartir esa página distribuye también los WAV.

```powershell
.\Roblox.cmd audio listen mareas --external
.\Roblox.cmd audio production mareas --recipe examples/audio/tides.json --studio --fresh
.\Roblox.cmd audio check mareas
```

`--fresh` y `RBX_FRESH_MEDIA=1` obligan a recalcular los derivados. `audio check`, las auditorías de derechos y las revisiones comerciales siempre vuelven a comprobar las grabaciones y sus evidencias. La caché es local y solo sirve para iterar. No constituye una aprobación de la escucha, la propiedad ni la publicación.

Las copias de audio y la construcción y comprobación de ZIP transfieren los datos en bloques de 192 KiB. El inventario sigue comprobando SHA-256 y el lector ZIP valida los CRC al agotar cada entrada. Las huellas de caché y las fichas privadas permanecen fuera de la entrega.
