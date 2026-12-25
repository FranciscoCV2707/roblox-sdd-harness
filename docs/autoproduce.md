# Del diseño a una copia para Studio

En Windows, instala Python 3.10 o posterior y Roblox Studio. Abre PowerShell en la raíz del repositorio.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd design-review --design examples/venues/restaurant.json --commercial
$juego = .\Roblox.cmd autoproduce --design examples/venues/restaurant.json --power auto --quality professional --commercial --auto-repair --private --no-extra-cost | ConvertFrom-Json
if ($juego.report) { Invoke-Item $juego.report }
if ($juego.status -eq 'ready') { Invoke-Item $juego.place }
```

También puedes añadir `--open` a la orden de producción para abrir el lugar en Windows. En Linux o macOS usa `python3 harness.py` en lugar del lanzador. La generación local no requiere una cuenta de IA. La primera preparación descarga las herramientas fijadas.

## Elegir el diseño

- Prueba las [recetas de partida continua](../examples/venues) de restaurante, terror y tycoon o las [campañas](../examples/production) como `examples/production/ruta.md`. Trabaja en una copia del diseño dentro del proyecto.
- Para otros géneros define objetivos, condiciones de victoria, reglas de reinicio y criterios observables. [El análisis](intent15.md) relaciona el pedido con las reglas disponibles. Anota cualquier regla nueva que falte y desarrolla su implementación y pruebas antes de cerrar el juego. El analizador por reglas puede pasar por alto requisitos expresados de otra forma.
- Mientras editas, alterna `quick` y `produce --design RUTA`. Para la entrega, `autoproduce` comprueba el proyecto completo desde cero, recompila el juego en un directorio temporal y compara la huella del lugar. Valida la toma de audio y el lugar incluido en el ZIP. Si cambia el diseño durante la producción, detiene la entrega.

## Leer los resultados

Cada ejecución que llega al empaquetado crea una carpeta nueva en `build/autoproduce/<id>/`. Conserva la carpeta completa. El ZIP contiene el proyecto editable. Los informes de la comprobación final quedan a su lado.

| Archivo | Uso |
| --- | --- |
| `Juego.rbxlx`, `ABRIR-JUEGO.cmd` | Abrir en Studio y pulsar Jugar |
| `Proyecto.zip` | Conservar las fuentes y los archivos del proyecto |
| `Informe.html`, `Calidad.html` | Consultar alcance, cobertura y pruebas sin conexión |
| `Rendimiento.html`, `Monetizacion.html` | Revisar recursos, economía y requisitos comerciales |
| `Licencias.md`, `Pendientes.md` | Revisar permisos, atribuciones y trabajo pendiente |
| `Pruebas.json`, `Archivos.json` | Verificar casos, fases, uso del equipo y huellas de los archivos |

El estado `ready` permite comenzar la prueba en Studio. `review` indica que se registró una prueba en Studio y queda la revisión. `incomplete` indica requisitos o advertencias abiertos. `failed` identifica fallos técnicos. Un resultado local satisfactorio puede tener bloqueos comerciales. La cobertura del diseño expresa correspondencias, no una evaluación artística.

- `--studio-test` exige una sesión de Studio con MCP y evidencia del lugar probado. Añade `--mobile` para incluir el recorrido táctil. Si falta evidencia, devuelve código de error. Consulta [perfiles y multijugador](qa15.md).
- `--auto-repair` habilita correcciones acotadas. Por ejemplo, un problema de estabilidad observado puede motivar una segunda prueba con menos detalle. Se descarta el cambio si incumple los criterios de comparación. Los casos sin corrección automática siguen pendientes.
- `--render` usa Blender para generar vistas de una pieza en las partidas continuas. Las campañas con esta opción conservan las vistas como tarea pendiente.
- `--commercial` evalúa bloqueos. `--require-commercial` exige candidatura para terminar con éxito. Se mantienen desactivados los cobros, las ventas y la publicación. El titular revisa las licencias, los IDs autorizados, los precios y las pruebas de compra. Los sonidos sin IDs revisados se ensayan fuera de Studio.
- `--private` mantiene la producción sin intervenciones de IA externas. Para consultar el reparto usa `agent-plan --team herdr --check-quota`. En la producción, sustituye `--private` por `--team herdr` para una vista previa. El envío requiere además `--execute-team` y cuota incluida. Consulta la [guía del equipo](orchestration15.md).

## Cambios por versión

| Versión | Función |
| --- | --- |
| 13.2.0 | Medición por fase, historial local y prueba de generación en frío y con caché |
| 13.3.0 | [Ultra Eco, selección automática y turno compartido en Windows](perfiles.md) |
| 13.4.0 | Carga selectiva del CLI y módulos de prueba Python agrupados |
| 13.5.0 | [WAV y ZIP por bloques y reutilización de revisiones de audio](stream15.md) |
| 13.6.0 | Recuperación independiente de código, modelos, vistas, compilación y balance en partidas continuas |
| 13.7.0 | [Planificación y recuperación de intervenciones de Herdr](orchestration15.md) |
| 13.8.0 | [Revisión del diseño](intent15.md) y recorridos de campaña en una copia de Studio |
| 13.9.0 | [Ocho perfiles virtuales, estabilidad y reversión de ajustes](qa15.md) |
| 14.0.0 | Verificación final, copia para Studio, proyecto editable e informes locales |
