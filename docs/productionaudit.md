# Auditoría de la entrega completa

Usa la ruta relativa del campo `base` que devuelve `production full`. En PowerShell, sustituye la ruta de ejemplo por la de tu ejecución.

```powershell
$Base = "build/production/bruma/main-8c913200c21e"
python harness.py production audit $Base --init
python harness.py production audit $Base --commercial
```

La auditoría normal verifica el diseño, el lugar, el inventario del ZIP, los resultados de reglas y bots, las fases selladas y la toma de audio. En calidad profesional también coteja la comparación de interfaces. `passed` indica que la revisión técnica pasó. Consulta `commercial_blockers` para conocer los pendientes de publicación. Con `--commercial` esos pendientes también impiden que `passed` sea verdadero.

La opción `--init` crea `commercial.json` una sola vez en la carpeta de ejecución. Todos los controles empiezan pendientes. El archivo queda fuera del ZIP. Conserva los identificadores y huellas generados. Registra el revisor, fecha en formato AAAA-MM-DD, evidencia y observaciones. Marca cada comprobación únicamente cuando hayas revisado esa versión del juego. Las huellas permiten detectar cambios locales. Las declaraciones no acreditan por sí mismas la propiedad de un recurso.

- Si la interpretación de una idea dejó instrucciones pendientes, completa una receta explícita y vuelve a compilar.
- Comprueba la copia instrumentada desde `production studio`. La auditoría vuelve a leer su resultado y verifica el vínculo con el lugar actual.
- Una entrega con audio de ensayo puede pasar la revisión técnica. Para comercializarla revisa la toma, los derechos de uso, la experiencia autorizada y los IDs. Genera la versión con `--use-reviewed-audio` y documenta la escucha en Studio de esa exportación en la ficha de audio.
- Si buscas ventas configura los IDs del titular para el universo, productos o pases. Verifica precios regionales, entregas y reconexión. Los IDs de simulación impiden la candidatura comercial aunque el revisor marque todas las casillas.
- Revisa también licencias, atribuciones, controles en dispositivos reales, privacidad y reglas de plataforma. Al cambiar el diseño o permisos usa la carpeta de la nueva entrega.

`commercial_candidate` identifica una entrega con evidencias para la decisión del titular. La auditoría funciona sin conexión, no consulta cuentas, mantiene las ventas apagadas y nunca publica.
