# Del diseño al ensayo jugable

`production full` genera una copia editable para Roblox Studio. Solo requiere Python 3.10 o posterior y las herramientas verificadas por `setup`. Los modelos externos, Herdr, Docker, GPU y claves de API son opcionales. El proceso no compra, sube ni publica. Los requisitos de cuenta y de publicación de Roblox se comprueban aparte.

## Primera partida en Windows

Desde PowerShell en la raíz del repositorio, usa estos comandos. En Linux o macOS cambia `.\Roblox.cmd` por `python3 harness.py`.

```powershell
.\Roblox.cmd doctor --profile base
.\Roblox.cmd setup
.\Roblox.cmd production plan --design examples/production/ruta.md --commercial
$juego = .\Roblox.cmd production full --design examples/production/ruta.md --autonomous --quality professional --commercial --no-extra-cost --auto-repair --herdr | ConvertFrom-Json
$juego.base
Invoke-Item $juego.place
Invoke-Item $juego.audio.player
.\Roblox.cmd production audit $juego.base
```

Abre el archivo indicado por `place` en Studio y pulsa Jugar. Habla con la vigía, recoge tres bobinas, repara la dinamo, instala la antena, sincroniza la señal en verde y alcanza el refugio. Al ganar hay 275 puntos. Verifica que el reinicio deje la partida lista para otra ronda. Al abrir un proyecto nuevo en Studio, los servicios de producción se mantienen aislados. Para ensayar con dos clientes usa la [copia de pruebas](worldqa.md).

## Diseña tu propio juego

Copia uno de estos ejemplos a una ruta dentro del proyecto y cambia `id`, título, reglas y tema antes de generar. Mantén `id` estable para continuar con el mismo espacio de guardado. Usa identificadores distintos para juegos distintos.

| Diseño | Qué demuestra |
| --- | --- |
| [Estación Bruma](../examples/production/ruta.md) | Rescate cooperativo, materiales, victoria compartida, persistencia y tienda simulada |
| [Órbita de cobre](../examples/production/orbita.json) | Carrera individual con vehículo guiado y sigilo |
| [El último semillero](../examples/production/bosque.json) | Combate, comercio, supervivencia y analítica opcional |

El formato preciso es JSON o un bloque de código marcado `roblox` en Markdown. Con texto libre o un plan SDD el director reconoce verbos y genera un borrador provisional. Revisa `warnings` y convierte las instrucciones pendientes en una receta. La auditoría comercial bloquea borradores. No se evalúa código que venga en el diseño.

El motor usa [12 tipos de objetivos](worldkit.md) ordenados en una ruta. Se puede mezclar cualquier género que encaje con esas reglas. Un mundo abierto, una simulación de vehículos realista, animaciones únicas o diálogos fuera de los árboles configurados requieren trabajo adicional en el código exportado. La escena usa piezas y materiales nativos con iluminación y siluetas por tema. Para un protagonista u objeto distintivo sigue la [revisión de modelado](production.md).

## Qué recibe cada ejecución

| Campo del informe | Uso |
| --- | --- |
| `place` y `archive` | Lugar compilado y ZIP editable con proyecto Rojo, código, diseño y pruebas. Extrae el ZIP en otra carpeta antes de editar. |
| `board` y `art` | Plano de la ruta, paleta, contraste, iluminación y lista de tomas para revisión visual. |
| `ui.archive` | En calidad profesional, tres propuestas con seis tamaños simulados. Extrae el ZIP y abre index.html. Se comparan aparte. La partida usa su HUD funcional con el estilo elegido. |
| `audio.player` y `audio.preview` | Reproductor HTML sin conexión y WAV para escuchar. Junto a ellos quedan capas, efectos, mezcla, MIDI y partitura JSON. |
| `services` | Estado de perfiles y tienda. Si hay ofertas, incluye la simulación de seis perfiles. |
| `qa_dir` | Copia instrumentada de Studio y controlador de prueba. Se excluyen del ZIP. |
| `base` | Carpeta en build/production con diseño normalizado, informe full.json y fases verificables. |

El comando `production build` compila únicamente la partida, sus servicios y las pruebas. El perfil `full --quality standard` incluye ocho compases y omite las alternativas de interfaz. El perfil `professional` comprueba los tipos de Luau con el mapa de Rojo, usa 16 compases y compara interfaces. La etiqueta describe las pruebas efectuadas. El acabado del escenario, la claridad del HUD, la diversión y la naturalidad de la música requieren juicio humano.

Repite el comando para reanudar. Se vuelven a comprobar los archivos, las huellas y los resultados. Si editaste un archivo generado, conserva tu trabajo y usa `--run segunda`. Las reparaciones se limitan al contraste y a una pasada de corrección técnica de audio en otra toma. Un error de lógica, de inventario o una mala prueba de Studio requiere corregir la causa y volver a probar. El comando no altera la economía para hacer pasar una prueba.

`--autonomous` solapa sonido y propuestas de interfaz cuando hay dos plazas locales. `--herdr` prepara dos encargos de revisión de métricas y muestra el presupuesto sin enviar nada. Solo `--herdr --execute-team` solicita el envío mediante las sesiones configuradas de Codex y Claude. Requiere el plan aprobado, los controles del coordinador y cuota disponible. Los paneles no reciben grabaciones. Si falta cuota, omite `--execute-team`. No se recurre a una API de pago. Consulta [la coordinación del proyecto](integraciones.md).

## Música y efectos con identidad

Escucha tres ciclos de exploración y alterna tensión, diálogo y victoria. Compara volumen bajo y audífonos. Si la batería suena mecánica, graba tu propio pulso en WAV mono PCM16 a 32 kHz, con uno, dos o cuatro compases de 4/4. Usa el tempo del estilo. Recorta exactamente al compás y deja la claqueta fuera de la grabación.

| Estilo | BPM |
| --- | ---: |
| organic | 94 |
| ambient | 76 |
| cinematic | 104 |
| retro | 126 |
| electronic | 138 |

```powershell
.\Roblox.cmd production full --design examples/production/ruta.md --groove grabaciones/pulso.wav --run bateria --commercial
```

La percusión aporta acentos y pequeños desplazamientos. La semilla determina el arreglo. El mezclador distingue superficies, evita repeticiones inmediatas de un mismo banco y adapta las capas a la partida. Revisa también si se oyen pasos predeterminados de Roblox junto a los nuevos. Para corregir una frase a mano, conserva una copia de score.json y usa las [herramientas de audio](audio.md).

El lugar se genera sin IDs de sonido de forma predeterminada. En la primera ejecución escucha el reproductor local. Para integrar las pistas, crea la declaración una vez con el ID y la toma de `$juego.audio`.

```powershell
.\Roblox.cmd audio rights $juego.audio.id --take $juego.audio.take --init
.\Roblox.cmd audio rights $juego.audio.id --take $juego.audio.take --before-upload
```

En la ficha, `experience` debe ser exactamente el `id` de la receta. Revisa composición, interpretación, grabación, muestras, atribuciones y derechos de uso en Roblox. Tras autorizar los archivos para esa experiencia, completa los IDs y permisos individuales. Repite la misma orden de producción con los mismos parámetros y añade `--use-reviewed-audio`. Esa entrega tendrá otra carpeta. Conserva su nueva ruta y registra la escucha real en Studio.

## Antes de cobrar

1. Usa [perfiles](commercekit.md) y [productos y pases](commerceoffers.md) de tu propiedad. Ensaya recibos repetidos, reconexión, precios y acceso gratuito a todos los objetivos.
2. Usa [production studio](worldqa.md) para probar una copia y revisa dispositivos reales. El recuento de rondas simuladas no mide FPS ni latencia.
3. Ejecuta `production audit RUTA_BASE --init` y documenta la revisión. Comprueba `production audit RUTA_BASE --commercial`. Devuelve error si faltan evidencias. Consulta [la auditoría comercial](productionaudit.md).
4. Revisa [los requisitos de publicación de Roblox](https://create.roblox.com/docs/production/publishing/publish-experiences-and-places) para tu cuenta y audiencia. La activación de ventas y la publicación quedan en manos del titular. Si cambias fuentes en una copia, la revisión anterior solo acredita la versión previa.
5. Si lo decides, activa `analytics` en la receta. El [análisis de cohortes](worldmetrics.md) calcula retención y conversión con tus agregados. Las simulaciones no pronostican ingresos.
