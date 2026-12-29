# Audio para cualquier experiencia de Roblox

## Escuchar el primer ejemplo

Necesitas Python 3.10 o superior. El sintetizador y el analizador usan la biblioteca estándar. Funcionan sin una cuenta, muestras externas ni GPU. En Linux y macOS cambia `.\Roblox.cmd` por `python3 harness.py`. Ejecuta las órdenes en la raíz del proyecto.

```powershell
.\Roblox.cmd audio doctor
.\Roblox.cmd audio production mareas --recipe examples/audio/tides.json
```

Abre `build/audio/mareas/takes/main/player.html` en un navegador con Web Audio y pulsa **Escuchar**. Prueba Puerto, Travesía, Tormenta, Diálogo y Silencio. Cada estado cambia las ganancias de las mismas pistas en reproducción. Pulsa los efectos con la música de fondo y compara su claridad. En Ultra Eco, con `--external` o con tomas de más de 24 MiB, el reproductor pide seleccionar los WAV locales y comprueba sus huellas. En los demás casos las pistas van en la página, así que compartir el HTML también distribuye las grabaciones. Consulta [caché de audio y empaquetado](stream15.md).

## Diseñar para tu juego

```powershell
.\Roblox.cmd audio production tema --from-plan
.\Roblox.cmd audio production arena --prompt "Carreras nocturnas en una ciudad elevada" --seed 714 --bars 16
.\Roblox.cmd audio render arena --take alternativa --variation 4
.\Roblox.cmd audio check arena --take alternativa
.\Roblox.cmd audio listen arena --take alternativa
```

- `--from-plan` valida el diseño completo en `game.plan.json`. Combina género, visión, arte y ciclo de juego. Conserva la aprobación como paso independiente. El modo de texto usa palabras clave y una semilla reproducible. Si la interpretación no encaja, fija `--style`, `--mode`, `--key` y `--bpm`.
- Para definir tus propios estados, usa `audio plan arena --prompt "…"` antes del primer render. Edita `build/audio/arena/plan.json` o copia [la receta de ejemplo](../examples/audio/tides.json) a otra ruta del proyecto y usa `--recipe`. Guarda los diseños importantes fuera de `build`.
- Los estilos son `organic`, `ambient`, `retro`, `electronic` y `cinematic`. El compás es 4/4, de 4, 8, 16 o 32 compases a 60–180 BPM. Se admiten 12 tonalidades con sostenidos, modos `major` y `minor` y semillas enteras entre 0 y 4294967295.
- Usa entre 1 y 40 estados. Cada uno mezcla `base` (armonía y bajo), `pulse` (percusión) y `lead` (melodía) de 0 a 1. El primer estado se llama como indique `initial`. Los nombres deben empezar con una letra minúscula, tener hasta 40 caracteres y usar letras ASCII minúsculas, números, guion o guion bajo.
- Define hasta 32 eventos en `effects`. La clave es el evento de tu juego y el valor selecciona `click`, `reward`, `warning`, `step`, `door`, `magic`, `victory`, `wind`, `rain` o `impact`. Dos eventos de la misma familia reciben semillas independientes. Reserva los nombres de las capas y `mix`, `score` y `preview`.

## Variaciones de efectos y pasos

```powershell
.\Roblox.cmd audio production bosque --prompt "Exploración en el bosque" --variants 3 --surface wood --surface grass --studio
.\Roblox.cmd audio import bosque --provider recording --slot step_wood_v1 --wav grabaciones/paso.wav --to pisada
.\Roblox.cmd audio check bosque --take pisada
.\Roblox.cmd audio listen bosque --take pisada
```

`production` y `render` generan cuatro versiones por defecto de cada `step`, `door` e `impact`. Elige entre 1 y 12 con `--variants`. Para los pasos añade solo las superficies que necesites entre `wood`, `metal`, `grass`, `dirt`, `water` y `concrete`. La sala de escucha y el cliente alternan las variantes por evento y superficie. Prueba el selector de pasos en la sección de efectos. El [mezclador](../tools/audio/README.md) admite emisores 3D, habitaciones, transición a pulso y atenuación de música durante diálogos.

Consulta los nombres en `plan.banks` de `manifest.json`. Cada WAV necesita revisión de derechos, cuota e ID propio si lo publicas. Elige `--variants 1` sin superficies para conservar un único archivo por efecto. El límite interno es de 96 efectos incluidas las variantes. El control técnico bloquea copias idénticas dentro de cada banco. Escucha la alternancia en el juego para valorar el resultado. Con [sound bank](sound21.md) puedes reemplazar varias tomas en una operación y controlar ganancia, retardo y afinación de cada grabación.

## Iteración y calidad

En `build/audio/ID/takes/TOMA` encontrarás tres capas, efectos, mezcla de referencia `preview.wav`, partitura `score.json`, MIDI tipo 1, manifiesto con huellas y, tras producción, informes y reproductor. La mezcla de referencia suma las capas sin aplicar un estado. Repetir un render idéntico utiliza la caché y verifica los archivos. Elige otro nombre de toma para una versión diferente. La variación cambia la semilla. Para editar notas copia la partitura fuera de la toma y modifica solo los eventos, expresados en 240 pulsos por negra.

```powershell
.\Roblox.cmd audio render arena --take manual --score arreglos/arena.json
.\Roblox.cmd audio check arena --take manual
.\Roblox.cmd audio repair arena --take manual --to ajustada
```

La revisión mide duración, cabecera, picos y RMS en dBFS, saturación, silencios, desplazamiento de continua, unión del bucle, patrones repetidos y margen de mezcla por estado. Los límites de suma son conservadores. Para comparar LUFS y pico real con FFmpeg local, probar transiciones al pulso y registrar sesiones de escucha, consulta [sound compare y sound listen](sound21.md). Las métricas por sí solas no identifican plagio o fatiga auditiva. Escucha al menos tres vueltas con altavoces pequeños y audífonos. Comprueba efectos simultáneos, voz, diálogos y cambios de menú.

`production` intenta una sola reparación ante un fallo medible. `repair` también permite tratar avisos de nivel. Conserva el original. Si hace falta, compensa la continua, ajusta ganancia y suaviza el borde durante hasta 5 ms. No reconstruye audio saturado o ausente. Si el informe indica `changed: false`, no hay una toma nueva. Los archivos derivados incluyen los WAV activos y la referencia al manifiesto anterior. Conserva las tomas originales para edición y pruebas de procedencia.

## Interpretación, fraseo y comparación

Desde 9.3 el compositor reparte la frase en llamada, respuesta y respiración. El bajo se adelanta o descansa, la armonía invierte sus voces, el timbre cambia con la intensidad y la batería alterna golpes con acentos, notas fantasma y remates. Estos cambios proceden de reglas editables y una semilla. Elige otra toma al actualizar el motor para conservar las composiciones anteriores.

En `qa.json`, `rhythms` muestra por voz los patrones rítmicos distintos y la fracción de compases que usa el patrón más frecuente. Para distinguir una repetición mecánica de pequeñas variaciones de interpretación se redondean los ataques a semicorcheas y se ignoran sus alturas e intensidades. Desde el 75 % se genera un aviso. Es un motivo para escuchar la toma. Un ostinato puede ser intencional. La medición tampoco demuestra calidad artística, autoría o exclusividad.

Para transferir tu forma de marcar el tiempo, graba golpes propios de percusión aislada con metrónomo en audífonos. Recorta 1, 2 o 4 compases a la duración exacta de tu plan y guarda un WAV PCM16 mono de 32 kHz sin claqueta. Por ejemplo, a 120 BPM cada compás dura dos segundos.

```powershell
.\Roblox.cmd audio plan costa --prompt "Navegación por el bosque" --bpm 120 --bars 16
.\Roblox.cmd audio render costa --groove grabaciones/mi-ritmo.wav --take bateria
.\Roblox.cmd audio check costa --take bateria
.\Roblox.cmd audio listen costa --take bateria
```

`--groove` extrae los ataques próximos a la cuadrícula y su fuerza relativa. Ajusta los tiempos y los acentos de la nueva partitura dentro de cada compás, sin transferir las alturas ni incrustar la grabación. No combina `--groove`, `--score` y `--variation`. Mantén la interpretación original a salvo y documenta `performance_proof` junto a su huella en cada grupo pertinente. Para reemplazar directamente la batería completa usa `audio import`.

Para usar instrumentos SFZ con otra interpretación, abre `score.mid` en tu secuenciador local y asigna los instrumentos que tengas derecho a utilizar, por ejemplo mediante [sfizz](https://github.com/sfztools/sfizz). Exporta cada capa al mismo tempo y al número exacto de muestras y utiliza el importador WAV. Los archivos MIDI, bancos y licencias permanecen bajo tu control. El harness no instala ni ejecuta sfizz.

## Grabaciones e integraciones opcionales

Puedes grabar un ritmo propio, generar efectos en una herramienta local o trabajar sobre una partitura. Usa solo material que tengas derecho a procesar y subir. [Puentes y licencias revisadas](audio-external.md).

```powershell
.\Roblox.cmd audio bridge music-skill arena
.\Roblox.cmd audio import arena --wav grabaciones/bateria.wav --provider recording --slot pulse --to bateria --convert
.\Roblox.cmd audio check arena --take bateria
.\Roblox.cmd audio listen arena --take bateria
```

El importador acepta WAV PCM. Para otras frecuencias o estéreo usa FFmpeg ya instalado y `--convert`. El formato interno es PCM16 mono a 32 kHz. Una capa sustituida debe durar exactamente los mismos fotogramas. `--slot mix` reemplaza las tres capas por una mezcla completa de duración independiente. Los estados controlan entonces solo la ganancia de `base`. Especifica `recording`, `licensed`, `ai` o `ace-step` según la procedencia. Para ACE-Step se verifica el recibo de la toma. La licencia de software por sí sola no concede derechos sobre el resultado.

## Revisión con Herdr

`audio team arena` prepara dos encargos con los ocho roles y muestra el presupuesto. Codex revisa dirección, composición, arreglo y diseño sonoro. Claude revisa ingeniería, crítica, derechos y programación de la prueba. Se comparten solo métricas y categorías, sin el audio, textos del proyecto ni pruebas de titularidad. Los comentarios sirven para preparar la escucha y las pruebas.

La opción `--execute` de `audio team arena --execute --session roblox --budget 4000` permite iniciar las dos intervenciones. Exige el proyecto aplicado y aprobado, Herdr y sesiones con [cuota incluida declarada](crew.md). El [modo secuencial](orchestration15.md) de Eco y Ultra Eco requiere una plaza. Los demás perfiles requieren dos. El presupuesto se estima al enviar y se vuelve a comprobar al recibir los resultados. Las sesiones consumen cuota, la generación local funciona sin ellas.

## Antes de ganar Robux

La aprobación de derechos es una declaración humana, con pruebas. Para una toma inicial usa estas órdenes en orden, completando cada revisión por separado.

```powershell
.\Roblox.cmd audio rights arena --init
.\Roblox.cmd audio rights arena --before-upload
.\Roblox.cmd audio rights arena
.\Roblox.cmd audio export arena
.\Roblox.cmd audio rights arena --live
```

1. `--init` crea una ficha vacía en `compliance/audio/arena/main.json`. Para otras tomas añade `--take NOMBRE` en todos los comandos. No guardes documentos confidenciales ni credenciales en Git. Utiliza identificadores de evidencia archivada, no datos personales innecesarios.
2. Identifica experiencia, revisor, fecha ISO y evidencia. Confirma en `checks` los derechos sobre la composición, grabación, intérpretes, explotación comercial, promoción, uso y licencias que exige Roblox. Documenta también la comprobación de terceros, similitud y escucha. Deja sin confirmar lo que no puedas respaldar.
3. Una base de derechos común en `groups.internal` evita repetir declaraciones para síntesis propia. Conserva autores y versiones. Las entradas admiten `own`, `CC0-1.0`, `CC-BY-4.0`, `AI` o `contract`. Para licencias externas se pide origen HTTPS, evidencia y créditos cuando corresponda. Declara en `inputs` cada banco, muestra, obra, interpretación o fuente externa con sus campos de autor, origen, licencia, prueba, modificaciones, crédito y permisos `commercial`, `roblox`, `promotion`, `third_party_checked` y `platform_grant`. Solo si no existen insumos externos marca `no_external_inputs`.
4. Para IA registra modelo, plan, condiciones HTTPS, referencias, versión de pesos, licencia y enlace de evidencia. La política conservadora rechaza licencias no comerciales conocidas y MusicGen en este flujo. Los enlaces se evalúan localmente, sin autenticar documentos. Verifica que el contrato cubra la plataforma, incluidas licencias a terceros. Un resultado válido no garantiza exclusividad.
5. `--before-upload` verifica la parte técnica y documental sin pedir IDs. Revisa el [acuerdo de carga de audio](https://en.help.roblox.com/hc/en-us/articles/23359485439124-Audio-Upload-License-Agreement) y [requisitos y permisos](https://create.roblox.com/docs/audio/assets) vigentes. Si decides subir los WAV de las capas y los efectos, usa tus permisos y tu cuota gratuita. Evita subir la mezcla duplicada. Tras la moderación, registra para cada pista el `asset_id` en formato `rbxassetid://123`, la `revision` y `permission` de esa experiencia. No se compran cupos ni se sube material desde el harness.
6. `audio export` compila el modelo con Rojo si el control anterior pasa con IDs. Para ensayar desde antes, `audio studio arena` produce una carpeta silenciosa sin IDs. Consulta [instalación y eventos](../tools/audio/README.md). Conserva el comentario de control y el código de configuración generado. El modelo se instala de forma local en StarterPlayerScripts, sin tocar el juego publicado.
7. Prueba en Studio los permisos de todas las pistas, la sincronía al repetir, volumen cero, pérdida de una pista, cambios de estado y reaparición. Solo tras verificarlo, registra en `studio` las observaciones, `checked` y la huella `tested_export` de `export_sha256`. Repite con `--live`. Los cambios de toma o de la declaración invalidan la revisión anterior.
8. Conserva los WAV y su manifiesto junto a la revisión en el equipo que verifica la entrega. La validación global de [derechos](rights.md) comprueba además las configuraciones etiquetadas en fuentes, modelos y lugar compilado. Completa también el registro general de activos e IDs. Usa `rights check` y `factory check --commercial`. Si añades audio directamente en Studio, regístralo en el inventario de ejecución. El control local solo ve archivos, IDs y observaciones aportadas.

Las herramientas no publican, fijan precios ni activan compras. Los efectos de recompensa se reproducen cuando el servidor confirma el resultado. Los ingresos dependen de la experiencia, las políticas de Roblox y las decisiones de sus jugadores.
