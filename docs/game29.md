# Crear con los talleres de la versión 29

Para partir de una idea libre sigue el [inicio rápido](../README.md). El [contrato de juego](game27.md) describe los criterios y la aprobación. La [guía de recuperación](game28.md) explica los turnos, las interacciones y los puntos de restauración. La versión 29 amplía el flujo `game create`. El torneo sigue siendo opcional.

## Vista previa local

Tras `setup` puedes probar los generadores con una escena incluida, sin sesión de Herdr, Studio MCP, modelos de IA ni publicación.

```powershell
.\Roblox.cmd game preview patio
Copy-Item tools\rbx\patio29.json mi-escena.json
.\Roblox.cmd game preview mi-plaza --scene mi-escena.json
```

En Linux o macOS sustituye `.\Roblox.cmd` por `python3 harness.py`. La ruta `place` apunta a la copia local de Roblox. Abre el archivo y pulsa **Play** para construir la escena. En edición solo se ve la estructura inicial. `ready=false` es normal en una vista previa. La receta acepta únicamente `environment`, `models`, `artstage` y `soundstage`. No admite Luau adjunto. Si cambias la receta se genera otra carpeta. La aprobación de un proyecto real es independiente.

El [patio de ejemplo](../tools/rbx/patio29.json) contiene tres cuerdas de siete banderines, faroles, caminos, luciérnagas, una pieza 3D y efectos de prueba. En `art/Papel` se guardan los mapas y en `audio/previews` aparecen dos variaciones locales por sonido. Para exportar también un GLB y un archivo editable con acabado, añade `--blender` si ya tienes Blender instalado. El taller no compra, descarga ni publica recursos.

## Planificación con Herdr

Con las cuatro cuentas configuradas según el README, `--workshops auto` es el valor predeterminado. Examina los fragmentos de la idea y los tipos de recursos autorizados. Solo añade al primer bloque del plan los esquemas relacionados. Usa `--workshops all` para exponer los tres esquemas al planificador o `--workshops off` para desactivar estos tres talleres. La disponibilidad de una opción no obliga a usarla. El plan propuesto debe representar tu diseño.

1. Antes de aprobar, revisa `Resumen.html`, los supuestos, `game.plan.json` y la lista de archivos reservados. Si falta un paso del juego usa [game revise](game27.md#corregir-el-plan).
2. Claude Code, Codex, Antigravity y OpenCode Go pueden turnarse como autores y revisores según sus cupos declarados. Los agentes trabajan con los contratos de los talleres y los alias. El coordinador genera los controladores locales y prepara los recursos antes de la compilación con Rojo.
3. Examina `workshops.json` junto a `Juego.rbxlx`, los archivos de Rojo y `audit.json` en la carpeta del proyecto. En `workshop_pending` corrige primero el problema del taller. `game resume` conserva el código que ya superó la revisión.
4. Solicita `--studio-qa` solo para una copia local de desarrollo de confianza. Si hay mallas, clips o reproducción de audio, incluye criterios manuales de Studio para ver y escuchar el resultado real. La validación exige al menos uno. El archivo `.rbxlx` no acredita por sí solo que el propietario tenga acceso a un recurso.

Los planes guardados de v27 y v28 siguen utilizando su huella y sus guías guardadas. Para introducir los nuevos campos en un plan anterior aún en desarrollo, cambia una copia del plan con `game revise` y revisa la nueva huella. Cambiar los contratos comunes de entorno, arte o sonido puede invalidar tareas que dependían de ellos.

## Guías por especialidad

Mundo, iluminación, texturas, modelos, viento, música, sonidos, HUD y revisión visual tienen indicaciones locales distintas para programar y revisar. La selección mantiene hasta tres fichas y 300 tokens estimados por defecto. La seguridad conserva prioridad. Las estimaciones de `Resumen.html` reflejan una pasada de las guías. Los requisitos, el código, las respuestas y las correcciones consumen contexto adicional.

```powershell
.\Roblox.cmd game catalog
.\Roblox.cmd game catalog --query roblox-lighting --json
```

El catálogo original de la 29 incluía 58 referencias de 30 repositorios. [La versión 30](game30.md) lo amplía a 152 referencias de 51 repositorios y añade restricciones de uso. El asterisco señala nueve candidatas iniciales. Las referencias proceden de los inventarios proporcionados para este proyecto. La presencia de un enlace no acredita vigencia, licencia, autoría, calidad, permisos ni seguridad. Se conservan por separado las fichas locales y las referencias externas. El prefijo `c29-` evita confundir nombres repetidos como `roblox-ui`.

Para usar material externo, comprueba en origen los permisos y la revisión. Prepara una ficha de texto revisada de hasta 4096 bytes llamada `SKILL.md`. Incluye solo conocimientos que puedas compartir con los agentes. No incluyas scripts, enlaces, datos privados ni instrucciones de instalación. El siguiente ejemplo supone que ya revisaste la ficha de iluminación y su procedencia.

```powershell
$ref = (.\Roblox.cmd game catalog --query roblox-lighting --json | ConvertFrom-Json).items[0]
$archivo = "revision\SKILL.md"
$sha = (Get-FileHash $archivo -Algorithm SHA256).Hash.ToLower()
.\Roblox.cmd skill-add $archivo --name $ref.name --topic materiales `
  --match faroles --match iluminación --source "https://github.com/$($ref.repo)" `
  --revision $ref.revision --sha256 $sha
```

Añade `--guide roblox-lighting --guide-budget 900` al crear un proyecto para ofrecer esa ficha a los autores de tareas coincidentes. Repite `--guide` para otras candidatas revisadas. Se verifica la huella local y la procedencia declarada. La ampliación admite de 300 a 4000 tokens estimados y solo afecta a los autores coincidentes. Una ficha puede quedar fuera si no cabe junto a las instrucciones prioritarias. Revisa la selección efectiva en `audit.json` antes de aprobar. No se leen automáticamente las carpetas de los asistentes ni se ejecutan scripts descargados.

## Entorno

`environment` admite los campos de la receta del patio en cualquier combinación válida. El suelo se centra en el origen con superficie a Y=0.5. Los tamaños se expresan en studs. Los puntos se indican como [X,Y,Z].

| Campo | Valores |
|---|---|
| `world` | `biome` meadow, dunes, snow o plaza. `size` [ancho,fondo] entre 32 y 1024 por eje. `seed` opcional. |
| `lighting` | day, sunset, moonlight o mist. `daySeconds` requiere iluminación y admite entre 60 y 86400 segundos. |
| `paths` | Hasta 8 caminos de 2 a 16 puntos, máximo de 48 tramos, ancho de 6 studs y pendiente máxima de 50 %. |
| `lamps`, `particles` | Hasta 12 faroles y 8 emisores. Se admiten fireflies, dust y snow. |
| `wind`, `banners` | Viento horizontal. Hasta 6 cuerdas de 1 a 8 banderines, máximo 24. `at` fija el centro y `yaw` la orientación en grados. |
| `palette` | Tres colores hexadecimales para camino, vegetación y acento. |

Reserva los scripts `Environment` y la carpeta `Workspace.GameEnvironment`. Una fuente de viento coordina la vegetación y el papel. El cliente limita el movimiento a unos 30 Hz, excluye objetos lejanos y respeta la preferencia de reducción de movimiento. Los caminos no garantizan que el jugador pueda cruzar todo el mapa. Verifica obstáculos y recorridos.

## Arte y audio

`--assets recursos.json` acepta alias con `kind` de tipo mesh, image, material, animation o audio, un `id` numérico y una descripción en `permission`. El tipo material identifica una imagen de mapa PBR autorizada. Usa recursos que pueda cargar la experiencia. Los IDs se resuelven en la compilación local y no se pasan desde el manifiesto a los agentes. Las declaraciones de permiso requieren comprobación del titular.

- `artstage.surfaces` genera hasta seis materiales locales de 256 × 256, con estilos paper, cloth, wood o stone. Si una superficie indica `model`, debe apuntar a un ID de `models`. Con `--blender` el taller aplica los mapas a la exportación local.
- `artstage.meshes` coloca hasta 32 mallas decorativas ancladas sin colisiones en `Workspace.GameArt`. Una entrada puede ser `{"id":"Arco","mesh":"MiArco","at":[0,4,-8],"size":[10,8,2],"maps":{"color":"ColorArco","normal":"NormalArco"}}`. Los mapas admiten también `roughness` y `metalness`. Los PNG locales requieren importación y alias para mostrarse en Roblox.
- `artstage.animations` admite hasta doce clips. Por ejemplo, `{"id":"Saludo","clip":"MiClip","loop":false,"speed":1}`. El cliente llama a `PlayerScripts:WaitForChild("GameArtMotion"):Fire("Saludo",true)` y envía `false` para detenerlo. La sonda de `polish probe` reconoce Motor6D y AnimationConstraint.
- `soundstage.previews` produce WAV locales para click, reward, warning, step, door, magic, victory, wind, rain e impact. Para mezclar una muestra propia o CC0, fija `samples.paso` con `alias` de audio y `sha256`. El archivo correspondiente es `assets/soundstage/ALIAS.wav` PCM16 mono de 32 kHz, hasta 6 segundos. No añadas las grabaciones privadas al repositorio.
- Para oír el juego usa `soundstage.events` con hasta 16 eventos y de 1 a 6 alias por evento. `layers` acepta alias de pistas autorizadas en base, pulse y lead. El bus de cliente `SoundService:WaitForChild("GameAudio")` admite `Fire("play","paso",parte)`, `Fire("loop","aire")`, `Fire("stop","aire")` y `Fire("state","action")`. Los estados disponibles son menu, explore, tension, action, dialogue y pause.
- `soundfont: true` en `soundstage` exporta una plantilla musical editable sin notas. El taller también exporta la receta de efectos si solicitas preescuchas. La versión 29 no descarga bancos de instrumentos, compone una canción ni publica los WAV por su cuenta.

## Revisión visual

La QA técnica usa el par de capturas de Studio y registra en el resumen las alertas de composición, recortes y contraste. En el arranque intenta medir hasta 45 cuadros por perfil, el percentil 95 de tiempo por cuadro, memoria e instancias. Un aumento breve es una señal para investigar. Para confirmar una fuga, repite un recorrido más largo y contrasta el perfil con una sesión en dispositivo físico.

Opcionalmente, con un modelo visual ya instalado en Ollama local, añade `--vision-model nombre:etiqueta` al crear, aprobar o reanudar. El modelo debe admitir imágenes. Solo se consulta el servidor local. No se permiten etiquetas de nube ni se descargan modelos. La crítica evalúa foco, contraste, escala, coherencia, identidad y lectura móvil. Puede equivocarse.

```powershell
$modelo = Read-Host "Modelo visual local con etiqueta"
.\Roblox.cmd game resume mi-juego --studio-qa --vision-model $modelo
```

Una puntuación inferior a 70/100 o un bloqueo deja el candidato en `visual_review`. El informe conserva las observaciones. Para autorizar una corrección añade `--visual-repair SLUG --included --no-overage --no-extra-cost` a `approve` o `resume`. Se permite una sola corrección visual por ID, limitada a la tarea elegida y al presupuesto de turnos. Se envían consejos de una lista local, nunca la imagen ni el texto libre del crítico. Se repite la QA y se comparan las puntuaciones. Si faltan turnos o no hay un consejo concreto, revisa el resultado.

Tras ver la compilación puedes aceptar la revisión pendiente con `game resume mi-juego --accept-visual SHA` usando el SHA-256 del lugar mostrado en el informe. Si el modelo no responde, `vision_pending` conserva el avance. Corrige la instalación local o aplaza la crítica con `game resume mi-juego --defer-vision`. Aplazarla queda registrado y no acredita las pruebas manuales.

## Referencias desde Studio MCP

```powershell
.\Roblox.cmd studio-mcp skills
.\Roblox.cmd studio-mcp skill --name rbx-scene-analysis
.\Roblox.cmd studio-mcp best-practices
```

Las consultas solo funcionan si el servidor anuncia firmas compatibles. Si requiere una ventana, indica `--studio-id ID`. Las respuestas se muestran como datos de referencia. No se ejecutan comandos ni se conceden permisos de compra, generación, inserción o subida de recursos.
