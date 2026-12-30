# Roblox SDD Harness 26.0.0

**Parte de una idea, genera entre tres y seis proyectos de Roblox y abre una versión final con las mejores piezas compatibles.** El modo autónomo funciona en local sin cuenta adicional. El modo de diversidad permite incorporar propuestas de tus otras herramientas sin mover los archivos a mano.

También puedes desarrollar tu juego por etapas con Luau y Rojo. SDD significa *Spec-Driven Development*. Cada tarea describe el comportamiento esperado, los archivos afectados y las pruebas que demuestran el resultado.

[Interfaz móvil](docs/ui26.md) · [Herdr y cuatro IA](docs/herdr25.md) · [Versión 24](#novedades-de-la-versión-24) · [Instalación](#inicio-rápido) · [Torneos](docs/tournament24.md) · [MCP por autor](docs/connect24.md) · [Studio](docs/studio24.md) · [Privacidad](docs/privacidad19.md) · [Presupuesto](docs/presupuesto19.md) · [Versión 23](#novedades-de-la-versión-23) · [Tu propio juego](#tu-propio-juego) · [Agentes](#agentes-y-tokens) · [Pruebas](#pruebas-y-entrega)

## Versión 26 · Más espacio para jugar en celular

El HUD deja libres el centro y las esquinas inferiores para ver la partida, moverse y saltar. El menú abre los detalles cuando los necesitas. El generador adapta la posición, los indicadores y el estilo al juego y al espacio útil del teléfono.

| Comanda de restaurante | Barra de tycoon |
| --- | --- |
| ![HUD de restaurante en el editor](docs/ui26-kitchen.png) | ![HUD de tycoon en el editor](docs/ui26-tycoon.png) |

Estas capturas del editor HTML muestran la misma pantalla de 568 × 320. Para comparar tres diseños locales de tu juego sin consumir cuota de IA, ejecuta en PowerShell lo siguiente.

```powershell
$ui = .\Roblox.cmd ui production negocio --title "SUDO Tycoon" --family tycoon --screens menu hud inventory shop settings --autonomous --no-extra-cost | ConvertFrom-Json
Start-Process $ui.board
```

- **Para cambiar de estilo**, usa una de las nueve familias o proporciona un PNG propio con `--reference assets/referencia.png`. Si ya tienes el género y la visión en tu plan, usa `ui production negocio --from-plan --autonomous --no-extra-cost`.
- **Para detectar pantallas amontonadas**, el taller compara doce perfiles con texto normal y alargado. Revisa etiquetas genéricas, acciones repetidas, contraste y espacio de juego. Intenta hasta dos ajustes sin cambiar los eventos ni la navegación. El formato 2 limita el HUD de partida al 20 % del área útil.
- **Para generar el juego**, los torneos prueban el HUD de cada variante en quince áreas útiles. Abre `result.summary` para ver el esquema de la final en vertical y horizontal. La comprobación real en Studio se solicita por separado.
- **Para trabajar con tus IA**, el selector incorpora diez guías locales de interfaz. Prueba `skills --query "HUD para celular con botones amontonados" --offline --context`. Los torneos con Herdr incluyen criterios de diseño y permiten revisión cruzada con tus cuatro clientes bajo las autorizaciones de cuota existentes.

[Guía de UI móvil, referencias y pruebas](docs/ui26.md) · [Cómo generar un juego completo en local](#modo-autónomo) · [Configurar los cuatro clientes](docs/herdr25.md)

## Versión 25 · Torneos con Herdr

Puedes coordinar **Claude Code, Antigravity CLI, Codex y OpenCode Go** desde una sesión de Herdr. Cada autor recibe su propia carpeta, el mismo objetivo público y un enfoque diferente. La recogida, la comparación y la fusión de piezas locales compatibles son automáticas. El generador local sigue disponible sin iniciar sesión.

### 1. Comprueba el equipo y las cuentas

Desde PowerShell ejecuta `.\Roblox.cmd setup` una vez. Instala Herdr y tus clientes nativos fuera del repositorio. Abre una terminal con `herdr --session roblox` y mantenla abierta. En otra, desde la carpeta del juego, ejecuta lo siguiente.

```powershell
.\Roblox.cmd tournament doctor --session roblox
.\Roblox.cmd plan check
.\Roblox.cmd team quota --json
```

En proyectos con planificación obligatoria, el [plan](docs/gameplan.md) debe estar aplicado y aprobado por su responsable. Comprueba las suscripciones, desactiva recargas y excedentes, y desactiva **Use balance** en OpenCode Go. El diagnóstico no consulta las facturas. Si no puedes verificar la cobertura, usa el [modo local](#modo-autónomo).

### 2. Inicia tu torneo

Declara solo los cupos que acabas de comprobar. Este ejemplo de cuatro plazas usa los cuatro clientes una vez cada uno para crear y pide una segunda ronda de revisiones. Cambia el diseño y el objetivo por los de tu juego.

```powershell
foreach ($agente in 'claude','antigravity','codex','opencode') {
    .\Roblox.cmd team quota --agent $agente --state included --minutes 60
}
$modeloGo = Read-Host "Modelo incluido de Go con el prefijo opencode-go/"
.\Roblox.cmd --power auto tournament run mi-juego `
  --orchestrator herdr --session roblox `
  --agents claude,antigravity,codex,opencode --opencode-model $modeloGo `
  --design examples/venues/restaurant.json --count 4 --autonomous `
  --brief "Atiende mesas en equipo y recupera la ronda después de un error" `
  --auto-rotate --cross-review --auto-collect --auto-merge --auto-fix `
  --included --no-overage --no-extra-cost --wait 86400 --fallback
```

| Para cambiar el flujo | Opción |
| --- | --- |
| Seis propuestas con tus cuatro CLI | `--autonomous --count 6` repite los dos primeros agentes en espacios nuevos. |
| Añadir PromptBlox y RoPilot | `--diversity --count 6` reserva E y F. Prepara los MCP y sus cupos según la [guía de diversidad](docs/herdr25.md#máxima-diversidad). Para Rebirth usa `--author f=rebirth` e inicia tú el encargo. |
| Reducir consumo | `--workers 1` limita las sesiones activas. Quita `--cross-review` para ahorrar revisiones. El límite efectivo depende de CPU, RAM, disco y perfil. |
| Compartir tu documento maestro | Usa `--design PROMPT-MAESTRO.md`. Solo se envía el resumen público. Añade `--share-design` si revisaste y autorizas compartir el documento de hasta 256 KiB. |
| Capturar las vistas al terminar | `--studio-qa` autoriza abrir y probar las copias locales en Studio con escritorio y teléfono simulado. Requiere [Studio configurado](docs/visual24.md). |

### 3. Comprueba qué entregó cada agente

```powershell
$r = .\Roblox.cmd tournament status mi-juego | ConvertFrom-Json
$r | Select-Object phase, waiting, donor_count, local_count, review_count
$r.jobs
if ($r.phase -eq 'done') {
    .\Roblox.cmd tournament audit mi-juego
    Invoke-Item $r.result.summary
}
```

Tras una interrupción, `.\Roblox.cmd tournament resume mi-juego --collect` recoge lo disponible. Si aún hay turnos sin lanzar y confirmaste las cuotas, agrega `--included --no-overage --wait 86400 --fallback`. El coordinador evita repetir solicitudes inciertas. Solo releva cuando los controles previos lo permiten o el agente declara que no inició el trabajo por falta de cuota.

El presupuesto adicional autorizado es **cero**. Las cuotas locales caducan y los proveedores controlan su facturación. Una plaza puede completarse en local si falta cobertura. `donor_count` indica cuántos aportes externos válidos recibió el torneo. El código externo permanece en cuarentena. La revisión propone cambios sobre métricas y el integrador busca equivalentes en nueve componentes compatibles. Implementar una mecánica inédita puede requerir programación adicional.

[Guía de Herdr, límites y diagnóstico](docs/herdr25.md) · [Modo privado](docs/privacidad19.md) · [Comparación visual](docs/visual24.md)

## Novedades de la versión 24

### Modo autónomo

Si quieres dejarlo trabajando y probar el resultado más tarde, ejecuta esto en PowerShell. Usa `setup` una vez si aún no tienes las herramientas. En Linux o WSL sustituye `.\Roblox.cmd` por `python3 harness.py`.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd tournament run cocina --design examples/venues/restaurant.json --count 6 --autonomous --auto-collect --auto-merge --auto-fix --no-extra-cost
.\Roblox.cmd tournament audit cocina
$r = .\Roblox.cmd tournament status cocina | ConvertFrom-Json
Invoke-Item $r.result.summary
```

Para tu propio juego usa un ID nuevo y cambia el diseño por `--design PROMPT-MAESTRO.md`. Consulta el [formato del documento maestro](docs/tournament24.md#dejarlo-trabajando-en-local), especialmente si supera 256 KiB. Para un primer boceto también puedes usar `--query "Restaurante cooperativo para cuatro"`. `--count auto` adapta la cantidad a tu equipo.

**Abre `Resumen.html`** para ver qué proyectos aportaron cada pieza, qué encargos llegaron y qué alternativas se usaron. `result.export` apunta al `Juego.rbxlx` final y `result.bundle` a `Versiones.zip` con los proyectos de Rojo y la mezcla. Los proyectos locales tienen mapas, reglas e interfaces diferentes sobre un núcleo común. Se compilan en serie. Puedes incorporar [turnos opcionales de Codex y Claude Code](docs/tournament24.md#turnos-nativos-opcionales) cuando tengas cuota incluida y cargos adicionales desactivados.

### Modo de máxima diversidad

```powershell
.\Roblox.cmd tournament run feria --design examples/venues/restaurant.json --count 6 --diversity --brief "Atiende un restaurante en equipo" --accept "Una mesa solo se cobra una vez" --wait 3600 --fallback --no-extra-cost
```

El coordinador espera hasta una hora. En otra terminal usa `.\Roblox.cmd tournament status feria` para consultar las plazas. Conecta solo las sesiones que quieras usar. Al vencer el plazo se completan en local las plazas pendientes. Si se interrumpe la sesión, ejecuta `.\Roblox.cmd tournament resume feria --fallback` para terminar con las propuestas ya recibidas.

| En un torneo de seis | Cómo entra cada propuesta |
| --- | --- |
| A y B · Codex y Claude Code | Por defecto se generan en local. Para pedir un XML por cliente se requieren `--native --included --no-overage`, cuota declarada y los controles de planificación. |
| C, D y E · OpenCode Go, PromptBlox y RoPilot | El [puente MCP por plaza](docs/connect24.md) entrega el resumen público al cliente que configures y recibe su archivo o sus scripts. El cliente debe estar conectado al proveedor correspondiente. |
| F · Rebirth | Tú inicias el encargo en su plugin y confirmas el final. El [puente de Studio](docs/studio24.md) puede guardar y recoger la copia vinculada. |

**El gasto adicional autorizado es cero.** El harness no compra créditos ni publica el juego. Un cliente conectado puede consumir la cuota de su cuenta. Si no puedes comprobar el saldo o desactivar cargos, usa `--autonomous --private` para bloquear los encargos externos.

El harness mantiene los XML externos en cuarentena. La [segunda ronda de selección](docs/synthesis24.md) busca equivalentes locales de las decisiones de diseño, prueba los cambios por separado y descarta los incompatibles. Una mecánica nueva sin equivalente requiere desarrollo. Los derechos, la experiencia de los jugadores y las [pruebas en escritorio y móvil](docs/visual24.md) quedan pendientes hasta obtener evidencia.

[Guía del torneo y recuperación](docs/tournament24.md) · [Conectar por MCP](docs/mcp.md) · [Pruebas y licencias](docs/variantes19.md) · [Multijugador](#perfiles-interfaz-y-multijugador) · [Proveedores opcionales](#proveedores-opcionales) · [Inventario](docs/integraciones-roblox.md) · [Audio](#música-y-efectos) · [Interfaces](#interfaces) · [Modelos 3D](#modelos-3d)

## Novedades de la versión 23

**Para probar la misma idea seis veces sin gastar créditos**, usa un diseño local. Este ejemplo de PowerShell crea seis proyectos independientes de Rojo y un séptimo con la combinación seleccionada. Ejecuta `setup` una vez si aún no tienes las herramientas.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd variants auto cocina --design examples/venues/restaurant.json --count 6 --clients 4 --private --no-extra-cost --git
```

En Linux o WSL sustituye `.\Roblox.cmd` por `python3 harness.py`. Usa `--count 3`, `4`, `5`, `6` o `auto` para ajustar el número a tu equipo. Las versiones locales comparten el núcleo y las reglas de seguridad. Se generan una por una. Las alternativas E y F añaden las mecánicas Compás y Reserva con mapas e interfaces propios. Para creaciones desde cero por autores distintos sigue [la ruta de encargos aislados](docs/authors23.md).

1. Abre `board` para ver la comparación en HTML. Con seis propuestas hay 15 pares que revisar. El informe señala piezas idénticas y similitudes de código. Las notas de jugadores se mantienen pendientes hasta registrarlas.
2. Extrae `bundle`, abre una copia de `Final/game.rbxlx` en Studio y pulsa **Jugar**. Prueba también las alternativas y registra [partidas, capturas y rendimiento](docs/variantes19.md). La [rúbrica de diez criterios](docs/variantes23.md) da mayor peso a diversión y mecánicas.
3. Prueba una sola diferencia con `.\Roblox.cmd variants refine cocina --as cocina-rutas --component mapa`. La nueva ronda mantiene las otras ocho piezas constantes. Para combinar manualmente usa, por ejemplo, `.\Roblox.cmd variants merge cocina --pick mapa=b --pick mecanicas=e --pick interfaz=f --auto-fix`.
4. Revisa la combinación con `.\Roblox.cmd variants audit cocina --strict`. La auditoría estricta exige completar la evidencia pendiente. Revisa los derechos antes de monetizar y conserva la base para revertir cambios.

| Necesidad | Herramienta |
| --- | --- |
| [Combinar nueve componentes](docs/layers23.md) | Mapa, mecánicas, interfaz, iluminación, cámara, interacción, botones, señalización y mezcla de efectos propios etiquetados. |
| [Comparar de tres a seis autores](docs/authors23.md) | `authors plan` prepara encargos sin enviarlos. Codex y Claude Code admiten turnos nativos opcionales. OpenCode Go, PromptBlox, RoPilot y Rebirth tienen intercambio manual. Cada servicio puede tener cuotas y condiciones propias. |
| [Incorporar otros XML](docs/adapter23.md) | `authors collect --base` permite elegir la base revisada. `variants adapt` prueba un cambio de rutas, verifica clases y referencias y conserva el original. El código importado requiere revisión. |
| [Consultar el resultado desde Claude o Codex](docs/mcp.md) | `mcp config --client codex --variant-tools` o `--client claude` habilita `harness_variants` de solo lectura para experimentos no privados. El ejemplo privado de arriba usa la terminal. |
| [Probar copias en Studio](docs/studio23.md) | `studio-batch` comprueba la ventana y la copia antes de cada prueba por MCP oficial. Admite capturas de escritorio y teléfono simulado. WEPPY es opcional y solo se usa para diagnóstico. |

[Guía completa de la versión 23](docs/variantes23.md) · [Flujo compatible de cuatro variantes](#cuatro-variantes-en-local) · [Preparar una segunda entrega de un autor](docs/authors23.md)

## Novedades de la versión 22

**Edita una copia de tu menú de [GuiForge](https://rbx-guiforge.netlify.app/) desde Claude Code o Codex.** El nuevo [puente MCP local](docs/guiforge22.md) permite buscar campos, reutilizar textos y colores del harness y previsualizar cambios antes de guardar. Cada variante se identifica por su huella SHA-256. El proyecto original permanece intacto.

Guarda un proyecto JSON desde el editor en Descargas. En PowerShell, desde la raíz del proyecto, usa Python 3.10+ y Node.js 18+ en PATH. No hace falta instalar paquetes npm, registrar una clave ni comprar créditos.

```powershell
.\Roblox.cmd guiforge import menu --file "$HOME\Downloads\menu.json"
.\Roblox.cmd guiforge inspect menu
.\Roblox.cmd guiforge config menu --client claude --write
.\Roblox.cmd guiforge config menu --client codex --write
```

Combina la salida de `config` con la configuración MCP del cliente que uses. En Linux, macOS o WSL sustituye `.\Roblox.cmd` por `python3 harness.py`. Para consultar sin guardar, omite `--write`. Añade `--ui viaje` si ya tienes un diseño `ui init viaje`. Puedes pedirle al agente que busque el texto *Play*, previsualice *Jugar* y guarde una copia en `build/guiforge/menu/`.

El flujo por archivos funciona sin navegador automatizado. Para comprobar una copia ábrela en GuiForge, vuelve a guardarla y usa `guiforge verify`. La [guía de configuración y pruebas](docs/guiforge22.md) incluye captura y exportación experimental de Luau con Playwright bajo autorización explícita. El código exportado queda como texto para revisión. [ForgeGUI](docs/forgegui.md) es otro proveedor y mantiene sus permisos y presupuestos separados.

## Novedades de la versión 21

**Elige una dirección artística, úsala en el mapa y en la interfaz, y mide qué cambia al pulir una copia.** El selector dispone de **89 guías locales**. Esta versión funciona sin suscripciones adicionales, claves de IA, ElevenLabs ni servidores externos. Blender y FFmpeg son opcionales para las operaciones indicadas. Las herramientas de Studio y las cuentas de los proveedores se mantienen bajo tu control.

### Probar en cinco minutos

Desde la raíz del repositorio en PowerShell, con Python 3.10 o posterior, crea un proyecto de prueba en una carpeta nueva. En Linux, macOS o WSL usa `python3 harness.py` en lugar de `.\Roblox.cmd`. Los comandos de este ejemplo no requieren descargas, Blender ni Roblox Studio.

```powershell
.\Roblox.cmd --version
.\Roblox.cmd skills --query "Huecos en paredes y sombras en móvil" --offline --context
.\Roblox.cmd new ../Puerto21 --name "Puerto de prueba"
cd ../Puerto21
.\Roblox.cmd style init --preset faro
.\Roblox.cmd scene create Sala --layout arcade --stations 2 --project-style --out build/sala
.\Roblox.cmd ui init puerto --project-style --screens menu hud settings
.\Roblox.cmd ui build puerto
.\Roblox.cmd style check --scene build/sala --ui puerto
.\Roblox.cmd polish refine build/sala --target mobile --out build/pulido
.\Roblox.cmd polish audit build/pulido/candidate.rbxmx --target mobile
```

Abre **`build/sala/preview.svg`** y el HTML que indica `board` al construir el HUD. En **`build/pulido/report.json`**, compara `before` y `after`. En esta sala de 34 piezas, la revisión móvil reduce de 34 a 18 las piezas candidatas a proyectar sombra. Señala dos pasos estrechos para que compruebes si debe pasar el avatar. La estimación no mide FPS. El modelo de entrada se conserva. Para repetir el ensayo elige otro directorio de salida.

| Objetivo | Qué hacer |
| --- | --- |
| [Elegir guías y revisar licencias](docs/guides21.md) | Se incorporan 23 fichas de Roblox Brain, 17 de Roblox Suite, tres de Blender y una de audio, adaptadas al harness en español. `skills --audit` revisa las huellas. `skill-find "audio" --offline` agrupa referencias repetidas y señala licencias contradictorias. |
| [Preparar una skill de Assistant](docs/guides21.md#usar-assistant-en-studio) | `skill-pack brain-building suite-vfx --project puerto` crea Markdown desactivado en `build/assistant/sdd-puerto/`. Revísalo antes de incorporarlo a tu cuenta en Studio. |
| [Dar identidad a cada proyecto](docs/style21.md) | Edita `art-direction.json` a partir de `patrulla`, `faro`, `terminal` o `barrio`. Elige seis colores, formas, proporciones, acabados, tipografía, movimiento y sonido. Puedes comparar hasta cinco referencias PNG autorizadas. Los encargos incorporan solo los rasgos pertinentes si caben en el presupuesto. |
| [Acabar modelos en Blender](docs/model21.md) | `model ID` comprueba densidad de textura, siluetas y materiales. Permite reducir triángulos, unir caras y hornear albedo, normales y oclusión ambiental en una copia. Reimporta un clip para localizar deformaciones entre poses. |
| [Escuchar y comparar estados](docs/sound21.md) | `sound compare ID` mide LUFS y pico real con FFmpeg local. `sound bank` integra grabaciones con licencia en otra toma. `sound listen` detecta repeticiones y recoge observaciones de fatiga tras escuchar. |
| [Pulir una escena](docs/polish21.md) | `polish audit` identifica superficies que parpadean, juntas, colisiones, iluminación, carga de partículas y problemas en secuencias. `polish refine` conserva solo ajustes que mejoran el informe. `polish probe` prepara una sonda para medir controles, animación y tiempos de cuadro en una copia de Studio. |

**Si vienes de 20.0.0**, las guías nuevas se seleccionan automáticamente al actualizar el harness. Los proyectos creados con `new` son copias independientes. Conserva tus diseños, fuentes y pruebas del juego al actualizar una copia anterior. La dirección artística se crea una vez por proyecto y se aplica explícitamente con `--project-style`. El archivo y las imágenes de `art-references/` se excluyen de Git y de las plantillas. Guarda una copia privada si cambias de equipo.

Para validar el selector, ejecuta `skills --benchmark` y `skills --audit --json`. Para verificar el código y la distribución, consulta [pruebas y entrega](#pruebas-y-entrega). El control de calidad mantiene pendientes las pruebas en dispositivos, el criterio artístico y los permisos comerciales.

## Novedades de la versión 20

Prueba el cambio desde la raíz del repositorio, en PowerShell. Para Linux, macOS o WSL sustituye `.\Roblox.cmd` por `python3 harness.py`. Las primeras tres órdenes requieren Python 3.10 o posterior. La compilación y la economía usan las herramientas de `setup`.

```powershell
.\Roblox.cmd skills --query "IA de NPC y cámara táctica con disparos" --offline --context
.\Roblox.cmd gamekit compare --seed 42 --units 4
.\Roblox.cmd opengame prototype --window-ms 900 --rounds 8
.\Roblox.cmd setup
.\Roblox.cmd --power eco gamekit build ensayo --four --seed 42 --units 4
.\Roblox.cmd economy --pacing --compare
```

**Abre `build/gamekit/ensayo/comparison.html`** para comparar las cuatro arenas. En `report.json`, el campo `place` apunta al archivo `.rbxlx` recomendado. Abre una copia en Roblox Studio y pulsa Jugar. Con el teclado usa C para cambiar de cámara, Q para elegir unidad, R para reducir efectos y M para silenciar. Para repetir la generación conserva el ID anterior y elige otro para el nuevo ensayo.

| Función | Qué puedes hacer |
| --- | --- |
| [Primeras 35 guías](docs/guides20.md) | Las 14 guías generales y 21 fichas de esta versión siguen disponibles en el catálogo ampliado. Escoge hasta tres por encargo, con 800 tokens estimados por defecto. `skills --audit` revisa las huellas y `skills --benchmark` comprueba el enrutamiento. |
| [Combate y cámaras](docs/gamekit20.md) | Controla la mira de una unidad, alterna entre vista táctica, hombro y primera persona. El servidor controla movimiento, visibilidad, cobertura, impactos y fin de ronda. Admite de una a diez unidades por lado. |
| [Mapas y comparación](docs/arena20.md) | Genera rutas reproducibles, selecciona paleta de bosque, desierto o hielo y compara diez combates de bots por mapa. Para generar fuentes sin compiladores usa `--source-only`. |
| [Ritmo de progreso](docs/economy.md) | Mide en Lune esperas, precios por nivel, reinicios y topes de ingreso sin conexión. `--compare` ensaya tres niveles de precio sin modificar perfiles ni activar compras. |
| [OpenGame opcional](docs/opengame20.md) | Ensaya un HUD en el navegador sin instalar OpenGame. Si ya tienes una copia de confianza, puedes consultar por MCP su catálogo y guardar referencias verificadas. El prototipo web se prueba por separado de Roblox. |
| [MCP para agentes](docs/mcp.md#diseño-y-comparación-en-local) | `mcp config --client codex --design-tools` agrega las consultas locales `harness_guides` y `gamekit_compare`. También acepta `claude` y `antigravity`. |

Estos comandos funcionan sin IA de pago ni claves. Los proyectos nuevos heredan las guías y herramientas. El taller de arenas compara mapas con las mismas reglas. Para combinar distintas mecánicas, interfaces y mapas usa [las variantes de producción](docs/variantes23.md). Una partida automática deja pendientes el control táctil, los FPS y el multijugador en Studio.

## Conectar Codex, Claude Code o Antigravity

El [servidor MCP del harness](docs/mcp.md) permite consultar cuotas locales y elegir una ruta para pruebas en Studio, recursos de ForgeGUI o propuestas de RoPilot. Estos comandos de PowerShell son locales y no reservan créditos.

```powershell
.\Roblox.cmd mcp status
.\Roblox.cmd mcp route playtest
.\Roblox.cmd mcp config --client codex
```

Usa `--client claude` o `--client antigravity` para obtener la configuración de esos clientes. Incorpora la entrada en el cliente correspondiente y solicita `harness_status`. En Herdr usa la misma copia principal y un único controlador de Studio. Una ventana autorizada permite verificar el estado y guardar capturas. La generación de ForgeGUI requiere una autorización por encargo. Codex y Antigravity pueden recibir una vez la instrucción revisada para el MCP de RoPilot. Para usar Claude con RoPilot, inicia sesión dentro de su aplicación.

## Cuatro variantes en local

Este ejemplo para PowerShell crea **Nodo Cero**, un tycoon cooperativo. Desde la raíz del repositorio, con Python 3.10 o posterior y Git, ejecuta `setup` una sola vez para preparar las herramientas.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd variants auto local19 --design examples/venues/nodo-cero.json --four --clients 4 --private --no-extra-cost --git
.\Roblox.cmd variants privacy local19
.\Roblox.cmd variants audit local19
.\Roblox.cmd budget status
```

En Linux o macOS sustituye `.\Roblox.cmd` por `python3 harness.py`. Extrae el ZIP indicado en `bundle`, abre `Comparacion.html` y prueba una copia de `Final/game.rbxlx` en Studio. Encontrarás cinco proyectos editables de Rojo en `build/variants/local19/<huella>/Versiones.zip`. Usa otro ID para repetir el ensayo. Con `--git` las ramas viven en el historial privado del experimento, sin tocar las ramas de GitHub.

| Variante | Propuesta inicial | Aporte opcional |
| --- | --- | --- |
| A | Referencia local e inmutable | Conserva el núcleo común del juego. |
| B | Segundo mapa, regla e interfaz | [Rebirth](docs/rebirth.md) puede rediseñar una pieza en una plantilla aislada. |
| C | Tercera propuesta jugable | [ForgeGUI](docs/forgegui.md) puede aportar un icono verificado para el HUD. |
| D | Cuarta propuesta, con la regla Pulso | [RoPilot](docs/ropilot.md) puede sustituir una o varias piezas editables. |
| Final | Fusión seleccionada por componente | Se reconstruye y se verifica antes de entregar. |

**Las cuatro empiezan en local.** El informe atribuye un aporte al proveedor tras importarlo. El experimento anterior queda cerrado a encargos externos. Si quieres probar integraciones, crea otro ID y sigue [el recorrido de generación, revisión y fusión](docs/variantes19.md#propuestas-de-terceros).

### Controles de la versión 19

- **Privacidad.** `variants privacy ID` clasifica las mecánicas, rutas de servidor y datos sensibles. Los encargos para Studio usan plantillas de intercambio sin las fuentes originales. Para bloquear también los comandos directos de proveedores y los agentes externos del harness, activa `RBX_CONFIDENTIAL=1` o configura [la política del proyecto](docs/privacidad19.md). Revisa siempre el intercambio antes de compartirlo. El detector puede omitir secretos.
- **Comparación.** `variants playtest ID a` crea una plantilla para registrar diversión, intención de volver, finalización y estabilidad. Repite el ensayo en B, C, D y Final. Añade las mediciones de rendimiento y capturas de Studio antes de [comparar las partidas](docs/variantes19.md#medir-diversión-y-estabilidad).
- **Fusión.** `variants merge ID --auto-fix` busca alternativas compatibles cuando falla una combinación. Respeta las dependencias, las elecciones fijadas y las revisiones de código. El informe distingue pruebas técnicas y experiencias de personas.
- **Derechos.** `variants licenses ID final --init` prepara el registro por huella. Tras revisar y registrar los permisos, usa `variants merge ID --auto-fix --require-licenses` y `variants audit ID --strict`. El [registro de procedencia](docs/variantes19.md#permisos-y-procedencia) mantiene la evidencia privada fuera del ZIP.
- **Gastos.** `budget status` reúne suscripciones, extras y reservas. Puedes fijar [un tope global mensual](docs/presupuesto19.md) en centavos de USD y límites por proveedor. Rige para esta copia del proyecto. Registra los pagos reales y concilia las reservas antes de repetir una operación.

**Si vienes de la versión 18**, el flujo de tres candidatas se conserva al omitir las opciones de cantidad. Respalda `.agent-team` antes de migrar el presupuesto. Los experimentos anteriores conservan su historial. Usa un ID nuevo con `--four` para añadir D.

## Perfiles, interfaz y multijugador

Puedes añadir un panel de equipo, perfiles de estadísticas por jugador y pruebas automáticas de dos a ocho clientes. Puedes [generar el juego base](#tres-versiones-y-una-fusión-automática) sin paquetes adicionales. Las opciones siguientes se aplican a todos los proyectos locales completos, tanto en partidas continuas como en campañas.

| Función | Activación | Resultado |
| --- | --- | --- |
| [ProfileStore 1.0.3](docs/profilestore18.md) | `--profiles mock` | Victorias y mejor puntuación por jugador en memoria, con control de sesión y reconexión. |
| [Fusion 0.3.0](docs/dashboard18.md) | `--ui fusion` | Panel reactivo con integrantes, aporte individual y estado del perfil. |
| [OnyxUI 1.0.4](docs/dashboard18.md) | `--ui onyx` | Panel con texto y barra de progreso de OnyxUI. Incluye Fusion y ColorUtils. |
| [Clientes simulados en Lune](docs/paquetes18.md) | Automático en diseños multijugador o `--clients 4` | Prueba contención, reenvíos, entradas tardías y reincorporación en partidas compartidas. |
| [Clientes de Roblox Studio](docs/multistudio18.md) | `multistudio --execute --local-copy` con el puente de Chrrxs | Comprueba identidades, replicación, aislamiento y cierre de la sesión. `--expect-team` exige además el panel y los perfiles de prueba. |

### Probar los paquetes con Nodo Cero

Necesitas Python 3.10 o posterior, Git y una primera conexión para preparar las dependencias. En PowerShell, desde la raíz del repositorio, ejecuta lo siguiente.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd packages install --profiles --ui onyx --download
.\Roblox.cmd packages status
.\Roblox.cmd variants auto equipo --design examples/venues/nodo-cero.json --profiles mock --ui onyx --clients 4 --no-extra-cost
.\Roblox.cmd variants audit equipo --integrations
```

En Linux o macOS sustituye `.\Roblox.cmd` por `python3 harness.py`. Para preparar los paquetes sin red usa [una copia de las revisiones fijadas](docs/paquetes18.md). La instalación es explícita y solo descarga los módulos elegidos y sus dependencias. El generador verifica los archivos antes de usarlos.

**Abre el lugar de `integrations.place`** o extrae `integrations.bundle` y abre una copia de `Final/game.rbxlx` en Studio. Pulsa **Jugar** y despliega **Equipo**. El ZIP incluye las cuatro copias, código editable de Rojo, informes, licencias y las versiones de cada módulo. `bundle` sigue apuntando al paquete base.

Para comparar otro panel sobre la misma selección o repetir las pruebas con ocho clientes simulados, usa el experimento anterior.

```powershell
.\Roblox.cmd variants equip equipo --profiles mock --ui fusion
.\Roblox.cmd variants multiplayer equipo --clients 8
.\Roblox.cmd variants audit equipo --integrations
.\Roblox.cmd multistudio --clients 2
```

La última orden solo muestra un plan. Para ejecutar clientes reales sigue la [guía de Studio](docs/multistudio18.md). El informe local identifica qué pruebas fueron simuladas y qué sigue pendiente.

**Guardado.** ProfileStore empieza desactivado. Con `mock` los récords se pierden al cerrar el servidor. Para preparar guardado persistente se requieren `--profiles live --allow-live`. Solo afecta al proyecto Final en un servidor publicado. Studio y las variantes de partida mantienen datos temporales. Las monedas, compras y partidas guardadas existentes conservan sus propios almacenes. El harness no publica ni migra datos.

**Actualización desde 17.0.0.** Los comandos anteriores siguen disponibles. Puedes ejecutar `variants equip` en un conjunto de variantes locales completas con su fusión verificada. Para generar el nuevo informe de clientes en experimentos que carecen del escenario de pruebas, repite `variants auto` con otro ID. [Consulta el flujo completo y sus límites](docs/paquetes18.md).

## Tres versiones y una fusión automática

Usa **Python 3.10 o posterior** desde la raíz del repositorio. Ejecuta `setup` una vez para instalar las herramientas. Para jugar el resultado necesitas Roblox Studio. El ejemplo de PowerShell genera tres restaurantes desde el mismo diseño.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd variants auto fonda --design examples/venues/restaurant.json --no-extra-cost
```

En Linux o macOS el comando equivalente es `python3 harness.py variants auto fonda --design examples/venues/restaurant.json --no-extra-cost`. Usa un identificador nuevo por ensayo para conservar el historial. Añade `--git` si quieres ramas locales aisladas para cada versión.

### Qué cambia en cada juego

| Versión | Mapa del restaurante | Mecánica adicional | Interfaz |
| --- | --- | --- | --- |
| A | Comedor central | Racha al encadenar acciones | Bitácora lateral |
| B | Cocinas laterales | Rescate después de una demora | Marcador central |
| C | Terraza escalonada | Relevos al cambiar de estación | Radar vertical |
| D con `--four` | Isla de servicio | Pulso añade 5 s cada tres acciones válidas, hasta 15 s | Titular de misión |
| Final | Mapa mejor puntuado | Regla mejor puntuada | Interfaz mejor puntuada |

Todas conservan el objetivo, la semilla, los controles y el resto del código del diseño común. En una prueba del restaurante con tres candidatas se eligió **mapa B, mecánicas C e interfaz A**. La combinación depende de las mediciones. Una misma versión puede aportar varias piezas.

### Dónde abrir el resultado

Busca `build/variants/fonda/<huella>/Versiones.zip`. También puedes copiar las rutas que aparecen en el JSON de la terminal. Extrae el ZIP completo y abre **`Final/game.rbxlx`** en Studio. Pulsa **Jugar** para que el servidor construya el escenario. Compara los originales en A, B y C, y en D si usaste `--four`.

| Campo de salida | Qué contiene |
| --- | --- |
| `bundle` | `Versiones.zip` con los lugares, proyectos editables de Rojo e informes |
| `multiplayer` | Ensayo local, también en `Multijugador.json` cuando se simuló una partida multijugador |
| `integrations.bundle` e `integrations.place` | Paquete con módulos y lugar Final cuando elegiste perfiles o panel |
| `export` | `Juego.rbxlx` con la combinación elegida, listo para probar |
| `archive` | `Juego.zip` con el lugar final y el registro de la mezcla |
| `board` y `report` | Comparación HTML sin conexión y datos JSON por componente |
| `selection` y `audit` | Origen de cada pieza, reproducibilidad y pruebas pendientes |

Trabaja sobre una copia extraída del paquete. Los originales se conservan bajo `.agent-team/variants/` y el harness comprueba que las entregas sigan intactas.

### Cómo decide y qué queda pendiente

- **Mapa.** Comprueba rutas, espacio para circular, distancias y acceso a los objetivos.
- **Mecánicas.** Simula acciones válidas, errores, victorias, reinicios y balance de las ayudas en Lune.
- **Interfaz.** Estima legibilidad, contraste y superficie ocupada en quince áreas útiles de pantalla.
- **Fusión.** Selecciona por componente, conserva A en caso de empate y recompila el resultado desde las fuentes. Comprueba que el proyecto reconstruido coincide con el árbol XML.

Son criterios técnicos. Para valorar la diversión, la física, los controles, el juego en equipo y el rendimiento real necesitas pruebas en Studio. El informe separa los datos simulados de las capturas, valoraciones y mediciones aportadas. Las tareas de diseño sin implementación se indican en `Requisitos.json`. Las ventas y la publicación permanecen desactivadas.

### Otros juegos y controles avanzados

```powershell
.\Roblox.cmd variants auto centro --design examples/venues/tycoon.json --git
.\Roblox.cmd variants auto refugio --design examples/venues/horror.json
.\Roblox.cmd variants auto expedicion --design examples/production/islas.json
.\Roblox.cmd variants auto idea --query "Restaurante cooperativo para cuatro jugadores"
```

Puedes partir de un diseño JSON, Markdown o una idea provisional. El generador tiene recetas de restaurante, tycoon, terror y campañas con actividades combinables. Las mecánicas nuevas fuera de esas recetas requieren implementación adicional. Para un juego existente de otro género puedes importar tres o cuatro lugares XML y definir qué componentes se pueden intercambiar.

Para revisar A, B y C antes de elegir, usa `generate` en lugar de `auto`. Este ejemplo conserva las tres propuestas, permite añadir evidencia y repite la selección con una mejora mínima de tres puntos respecto de A.

```powershell
.\Roblox.cmd variants generate ensayo --design examples/venues/restaurant.json --mode hybrid
.\Roblox.cmd variants checkout ensayo
.\Roblox.cmd variants compare ensayo --threshold 3
.\Roblox.cmd variants merge ensayo --threshold 3 --auto-fix
.\Roblox.cmd variants audit ensayo
```

Usa `variants rollback ensayo` para recuperar A sin borrar los resultados anteriores. Con `--classic` se conservan las variaciones de iluminación y bienvenida de la versión 16. Al partir del proyecto Rojo actual o de un XML sin diseño, se mantiene el flujo clásico. La [guía de variantes](docs/variantes.md) detalla la evaluación, los presupuestos, la revisión de scripts y las importaciones.

## Proveedores opcionales

Los tres empiezan apagados. Hay límites individuales y un [tope conjunto opcional](docs/presupuesto19.md). Antes de usar un plugin revisa las condiciones de tu cuenta. Comparte únicamente los archivos de `intercambio/` después de inspeccionarlos. Conserva los originales, los ZIP y las copias de `checkout` en privado.

| Opción | Qué aporta | Cómo se usa |
| --- | --- | --- |
| [RoPilot](docs/ropilot.md) | Otra versión del juego o una pieza concreta | Tú ejecutas el encargo en Studio. Con `--four` importas la propuesta en D del mismo experimento. |
| [Rebirth](docs/rebirth.md) | Cambios sobre la variante B | Plantilla aislada y envío manual desde el plugin. |
| [ForgeGUI](docs/forgegui.md) | Imágenes e iconos para la interfaz | Generación por MCP con presupuesto e importación verificada. |

### Probar RoPilot sin enviar datos

Genera **Nodo Cero**, un tycoon cooperativo de reparación de redes. Estos comandos generan los proyectos, muestran el presupuesto y previsualizan el encargo. No reservan saldo ni se conectan a RoPilot.

```powershell
.\Roblox.cmd variants auto nodo --design examples/venues/nodo-cero.json --four --mode custom --provider ropilot
.\Roblox.cmd ropilot status
.\Roblox.cmd variants request nodo ropilot turno-01 --whole-game --rp-credits 2 --prompt "Mejora la ruta, la cooperación y la guía móvil de las misiones"
```

La [guía de RoPilot](docs/ropilot.md) explica cómo autorizar una reserva local, recuperar el resultado y fusionar mejoras. Al importar en D se conservan A, B y C. Vuelve a fusionar después de la revisión. Para planes con Actions sustituye `--rp-credits 2` por tu reserva con `--actions N`. El presupuesto local separa Actions, Credits y centavos de USD. Solo la cuenta externa refleja el consumo real.

**Rojo** ya compila y sincroniza el lugar. El [MCP oficial de Roblox](docs/studio-mcp.md) sigue disponible para Studio. Si utilizas [Chrrxs/robloxstudio-mcp](docs/integraciones-roblox.md), importa el resultado PNG de una captura con `variants evidence nodo b interfaz --mcp-result captura.json`. Consulta el [inventario de herramientas, bibliotecas y formatos](docs/integraciones-roblox.md) antes de instalar otras dependencias.

### Rebirth en Studio

Para probar Rebirth sin cuenta en PowerShell, usa una compilación local. Las siguientes órdenes no reservan créditos ni envían mensajes.

```powershell
.\Roblox.cmd rebirth status
.\Roblox.cmd build
.\Roblox.cmd rebirth prepare taller --prompt "Añade una luz al entrar en el taller"
```

Con autorización, el harness conserva el original y crea una plantilla aislada con el encargo para el [panel de Rebirth](https://userebirth.com/dashboard). El usuario envía el texto. Al guardar el resultado como XML, `rebirth review` compara los cambios, revisa capturas PNG y prepara los cambios de Luau que se puedan asociar al proyecto. Consulta la [guía para Studio y Rojo](docs/rebirth.md).

### ForgeGUI por MCP

El proyecto trabaja en local de forma predeterminada. No necesitas cuenta, clave ni suscripción. Si ya tienes un PNG, GLB o ZIP de recursos, puedes probar la evaluación local antes de usar créditos.

```powershell
.\Roblox.cmd forgegui status
.\Roblox.cmd forgegui evaluate assets/pc-beige/preview.png
.\Roblox.cmd forgegui generate muestra --type gui_icon --prompt "Moneda de cobre con una estrella" --credits 100
```

Estos tres comandos no envían nada. El último ensaya una reserva de ejemplo, sin cotizar el trabajo. Para generar, configura un presupuesto y autoriza esa solicitud. Una desconexión conserva la reserva. Para aprovechar un PNG ya vinculado en el taller, usa `ui production tienda --prompt "Menú y tienda" --forgegui-icon coin=Moneda`.

[Guía de ForgeGUI, límites y revisión](docs/forgegui.md) · [Interfaz local](docs/ui-7.md) · [Derechos de los recursos](docs/rights.md)

## Generar y comprobar una entrega individual

Desde PowerShell en Windows, con Python 3.10 o posterior y Studio instalado, ejecuta estas órdenes desde la raíz. La primera prepara las herramientas locales. La segunda genera el proyecto, verifica el resultado y abre el lugar para que puedas jugarlo.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd autoproduce --design examples/venues/restaurant.json --power auto --commercial --auto-repair --no-extra-cost --open
```

Para probar una campaña usa `examples/production/ruta.md`. Para limitar la actividad mientras trabajas elige `--power ultraeco`. Durante la edición usa `quick` y `produce`. Reserva `autoproduce` para la entrega porque vuelve a ejecutar las pruebas completas y recompila en una carpeta limpia.

Abre `Informe.html` en la carpeta `build/autoproduce/<juego>/v-…`. **`ready` significa listo para probar en Studio.** El informe separa los requisitos pendientes, las simulaciones, las pruebas reales y los bloqueos comerciales. Las ventas y la publicación quedan desactivadas. La ruta local funciona sin enviar datos a agentes.

[Guía de la versión 14](docs/autoproduce.md) · [Perfiles y mediciones](docs/perfiles.md) · [QA en Studio](docs/qa15.md) · [Herdr opcional](docs/orchestration15.md)

## Probar una partida continua

Genera un restaurante con vista cenital y servicio en primera o tercera persona, un centro de datos con producción y calor, o una estación de terror con un perseguidor. En Windows, desde la raíz y con Python y Roblox Studio instalados, usa PowerShell.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd produce --design examples/venues/restaurant.json --professional --commercial --auto-fix --no-extra-cost --open
```

Sustituye `restaurant.json` por `tycoon.json` u `horror.json`. Pulsa **Jugar** en Studio para crear la escena. El ZIP incluye el lugar, fuentes, launcher de Windows, mezcla local y cuatro informes. Con `--render` también genera vistas de una pieza en Blender. Con `--studio-test` intenta una partida mediante Studio MCP y exige evidencia. Los modos individuales y cooperativos comparten las reglas del servidor. Las ventas quedan apagadas. La entrega de prueba y la candidatura comercial tienen controles separados.

[Guía de producción](docs/produce.md) · [Pruebas en Studio](docs/pilot13.md) · [Autoría con Herdr](docs/authors13.md) · [Recetas](examples/venues)

## Reducir el uso de CPU durante el desarrollo

Desde la versión 13.1, Windows usa **Eco** de forma predeterminada. En Linux el perfil inicial es **Balanceado**. Para comparar los perfiles en tu PC y medir una iteración de desarrollo puedes usar PowerShell.

```powershell
.\Roblox.cmd perf bench
.\Roblox.cmd --measure quick
.\Roblox.cmd perf report
.\Roblox.cmd verify
```

`quick` reutiliza resultados válidos por dependencia y por plantilla. `verify` ejecuta las pruebas completas con 100 rondas nuevas por plantilla en cualquier perfil. Luau CLI es opcional para lógica pura. Lune sigue disponible para operaciones de Roblox. Consulta [los perfiles, la caché y los límites de Windows y Linux](docs/perfiles.md).

## Crear campañas

En PowerShell desde la raíz, usa Python 3.10 o posterior. En Linux o macOS sustituye el lanzador por `python3 harness.py`.

```powershell
.\Roblox.cmd setup
$juego = .\Roblox.cmd create --design examples/production/litoral.json --autonomous --professional --commercial --no-extra-cost | ConvertFrom-Json
$juego.package
$juego.audit.commercial_blockers
Invoke-Item $juego.place
```

[Los guardianes del litoral](examples/production/litoral.json) enlaza el taller, seis desafíos y el combate con el jefe. También puedes crear una [campaña industrial](examples/production/fabrica.json), una [operación de rescate](examples/production/radio.json) o una [carrera de tres vueltas](examples/production/circuito.json). Para una primera idea usa `python harness.py create --query "Tower defense cooperativo con cinco oleadas"`.

Extrae el ZIP indicado por `package` y abre INICIO.html. Encontrarás el juego editable, el contrato de prueba y la mezcla de audio. En modo profesional el HUD incorpora el estilo de una de las tres propuestas. La copia de ensayo permanece en silencio hasta que instales audio autorizado. La auditoría señala qué falta para vender. Las llamadas a agentes, compras y publicación se mantienen desactivadas por defecto.

El generador admite 12 tipos de objetivos, ocho módulos de juego y once circuitos de reglas. La interpretación usa reglas locales. Los juegos con requisitos inéditos necesitan programación adicional. Para buscar herramientas abiertas prueba `python harness.py oss --query "inventario con fabricación" --brief`.

[Guía completa](docs/create.md) · [Mecánicas](docs/gameplay.md) · [Pruebas con controles](docs/playtest.md) · [Recuperación](docs/repair.md) · [Panel de métricas](docs/liveops.md)

## Qué aporta

| Cuando necesitas… | El harness te ayuda a… |
| --- | --- |
| Pasar de una idea a un plan | Detectar decisiones pendientes, dependencias circulares y requisitos sin una prueba definida. |
| Cambiar una mecánica | Identificar tareas y módulos afectados antes de reabrir trabajo ya revisado. |
| Cambiar de agente | Preparar un encargo con el objetivo, los archivos, las pruebas y las guías relevantes para esa tarea. |
| Componer música y efectos | Generar MIDI, WAV, mezclas adaptativas y una sala de escucha local para tu juego. |
| Crear un mapa | Definir zonas, buscar modelos con licencia documentada y revisar geometría y rendimiento. |
| Saber si puedes entregar | Vincular cada requisito con pruebas de Luau o con observaciones reales de Roblox Studio. |
| Empezar otro juego | Crear una carpeta limpia sin copiar el tablero, las sesiones, los archivos `.env` ni las compilaciones del proyecto anterior. |

Puedes usarlo para cualquier género. **El plan, el tablero, los encargos locales y las pruebas funcionan sin una suscripción de IA.** Tú decides si compartes el encargo con un proveedor.

## Probar tres juegos sin conectar una IA

Desde la raíz del repositorio con Python 3.10 o posterior, ejecuta en Windows los siguientes comandos. En Linux y macOS sustituye `.\Roblox.cmd` por `python3 harness.py`.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd factory examples
```

Se generan tres lugares en `build/examples/` y un informe de verificación. Abre `obby.rbxlx` para recorrer cinco islas, `creativo.rbxlx` para construir un jardín o `cooperativo.rbxlx` para resolver Faro con dos clientes. [Cómo iniciar cada partida](docs/factory.md). Las escenas se crean al pulsar Jugar. El proceso usa proyectos temporales, sin activar ventas ni publicar.

## Planificación, agentes y entrega

| Si quieres… | Empieza con… |
| --- | --- |
| Crear un juego propio con varias IA | Revisa los [contratos por archivo](docs/blueprint.md), el [equipo Herdr](docs/crew.md) y los [ciclos de corrección](docs/cycle.md). |
| Aprovechar equipos y suscripciones actuales | `crew doctor` y `cycle` permiten comprobar recursos y ver el reparto sin enviar el encargo. |
| Comparar rutas sin facturación por API | [Kilo y OmniRoute](docs/routes.md) proponen casos de prueba con un modelo Ollama local en un entorno aislado. Son opcionales. |
| Validar una partida | Usa [simulaciones locales](docs/stress.md) y [pruebas en Studio](docs/rehearsal.md). |
| Preparar la tienda | Consulta [recibos y pases](docs/shop.md) y revisa la [procedencia de los recursos](docs/rights.md). La tienda viene desactivada. |
| Entregar una versión | `factory build` verifica el juego y escribe [el informe de entrega](docs/factory.md). `factory check --commercial` señala qué impide el lanzamiento. |

## Inicio rápido

Explora el plan de [Faro sumergido](examples/plans/cooperativo.json), un rompecabezas cooperativo para dos personas. Necesitas **Python 3.10 o posterior** y Git para clonar el repositorio. Si ya lo tienes, empieza en su carpeta y omite las dos primeras órdenes. El destino `Faro` debe ser una carpeta nueva.

### Windows x64

Abre PowerShell o CMD. El lanzador nativo funciona sin WSL.

```powershell
git clone https://github.com/FranciscoCV2707/roblox-sdd-harness.git
cd roblox-sdd-harness
.\Roblox.cmd new ..\Faro --plan examples\plans\cooperativo.json
cd ..\Faro
.\Roblox.cmd plan check
.\Roblox.cmd status
.\Roblox.cmd panel --html
```

Para compilar, ejecuta este comando **dentro de Faro**. La primera instalación necesita internet.

```powershell
.\Roblox.cmd install
```

El instalador descarga y comprueba Rojo, Lune, StyLua, Selene, Luau LSP y los tipos de Roblox. Después diagnostica el entorno, ejecuta las pruebas y compila el lugar. Cada juego conserva su propia instalación. Repite este paso en cada proyecto que quieras compilar.

<details>
<summary><strong>Linux y macOS · comandos equivalentes</strong></summary>

```sh
git clone https://github.com/FranciscoCV2707/roblox-sdd-harness.git
cd roblox-sdd-harness
python3 harness.py new ../Faro --plan examples/plans/cooperativo.json
cd ../Faro
python3 harness.py plan check
python3 harness.py status
python3 harness.py panel --html
```

Para compilar en x64 ejecuta `python3 harness.py setup` y después `python3 harness.py verify`. En otras arquitecturas instala las versiones nativas indicadas en [el manifiesto](tools/rbx/tools.lock.json) en tu PATH y usa `python3 harness.py setup --types-only`. En los siguientes ejemplos sustituye `.\Roblox.cmd` por `python3 harness.py` y usa `/` en las rutas.

</details>

### Qué deberías ver

Abre [el panel local](docs/panel-visual.md) en `build/panel.html`. Vuelve a ejecutar `panel --html` para actualizarlo. El plan de Faro aparece al **100 % de cobertura**, con **tres tareas pendientes** y sin aprobación. Ese porcentaje indica que el plan pasó las comprobaciones de estructura. El juego aún está por construir.

| Tarea | Trabajo previsto | Cómo comprobarlo |
| --- | --- | --- |
| `RBX-001` | Asignar una cabina a cada jugador | Desconecta a uno y comprueba en Studio que su reemplazo empieza en la etapa 1. |
| `RBX-002` | Intercambiar pistas | Comprueba que solo el compañero recibe un símbolo válido. |
| `RBX-003` | Sincronizar los diales | Simula intervalos de 5 y 5,01 segundos. Solo el primero debe sumar un acierto. |

Tras la instalación inicial encontrarás una escena base. Para materializar el ejemplo de Faro revisa `playable --json` y el diseño antes de aceptar su huella. En una copia nueva sin cambios, sustituye `HUELLA` por la cadena completa que devuelve el comando.

```powershell
.\Roblox.cmd playable --json
.\Roblox.cmd plan approve --digest HUELLA
.\Roblox.cmd factory build --install HUELLA
```

Abre `build/game.rbxlx` con dos clientes en Studio. Vuelve a compilar con `factory build` sin reinstalar. También puedes usar las [otras plantillas](docs/playable.md) y la [demo opcional de SUDO! Tycoon](examples/sudo-tycoon/README.md).

### Diagnóstico del equipo

Con doble clic en `Roblox.cmd` obtienes el diagnóstico básico. Desde la terminal puedes elegir el perfil según el trabajo que vayas a realizar.

| Comando | Qué comprueba |
| --- | --- |
| `.\Roblox.cmd doctor --profile base` | Python, herramientas de compilación y tipos de Roblox. |
| `.\Roblox.cmd doctor --profile studio` | La base y la presencia de Roblox Studio y su puente local MCP. |
| `.\Roblox.cmd doctor --profile team` | La base, Git con historial, clientes nativos de Codex y Claude, memoria y disco. |
| `.\Roblox.cmd doctor --profile all --json` | Todos los perfiles y acciones sugeridas en un informe JSON. |

Puedes usar el perfil básico aunque falten Studio o los clientes de IA. El diagnóstico detecta programas instalados. Las sesiones y las cuotas se revisan por separado.

## Tu propio juego

Desde la carpeta **roblox-sdd-harness**, elige un destino nuevo. Si estás en `Faro`, vuelve con `cd ..\roblox-sdd-harness`.

```powershell
.\Roblox.cmd new ..\MiJuego --name "Mi juego"
cd ..\MiJuego
.\Roblox.cmd plan check
```

El borrador empieza en **0 %**. Es normal que el primer control termine con código 1 y una lista de decisiones pendientes. Si ya tienes un documento de diseño, la [guía del plan](docs/gameplan.md) explica cómo convertirlo a JSON sin inventar requisitos. También puedes adaptar los planes de [plataformas](examples/plans/obby.json) o [construcción libre](examples/plans/creativo.json).

Si ya usas un agente, puedes darle esta instrucción en la carpeta del juego.

> Lee mi diseño y el formato de `docs/gameplan.md`. Pasa solo las decisiones confirmadas a `game.plan.json`. Divide las mecánicas en tareas con dependencias y una prueba por criterio. Ejecuta el control del plan y agrupa las preguntas pendientes. Espera mi revisión antes de aplicar el plan o escribir código.

En los comandos abreviados de esta guía, antepón `.\Roblox.cmd` en Windows o `python3 harness.py` en Linux y macOS. Por ejemplo, `plan apply` se ejecuta como `.\Roblox.cmd plan apply` en Windows.

1. **Define la experiencia.** Completa `game.plan.json` con las reglas, los controles, los dispositivos, el estilo, los límites de rendimiento y las pruebas de cada mecánica.
2. **Genera el tablero.** Repite `plan check` y, cuando esté completo, ejecuta `plan apply`. Revisa `feature_list.json` y los documentos de cada tarea en `specs/`. Si usaste `new --plan`, el tablero ya está generado.
3. **Revisa el diseño.** Ejecuta de nuevo `plan check`. Si aceptas esa versión, sustituye `HUELLA` en `plan approve --digest HUELLA` por el valor completo que muestra el comando.
4. **Autoriza una tarea.** Tras revisar sus requisitos, diseño y pruebas, registra `status: approved` y marca la casilla humana con la fecha real en `specs/<tarea>/requirements.md`. Cambia esa tarea a `spec_ready` en el tablero. Cada [especificación](docs/specs.md) se aprueba por separado.

Si cambias las reglas más adelante, guarda la propuesta en otro archivo y ejecuta `plan diff propuesta.json`. Verás qué tareas se conservan, cuáles requieren revisión y qué documentos se respaldarán antes de aplicar el cambio.

### Dónde se trabaja

| Carpeta | Contenido |
| --- | --- |
| `specs/<tarea>/` | Requisitos, diseño, pasos de prueba y relación entre criterios y commits. |
| `src/server/` | Reglas que valida el servidor y estado de la partida. |
| `src/client/` | Interfaz, cámara y controles de cada jugador. |
| `src/shared/` | Módulos y datos que pueden conocer tanto el cliente como el servidor. |
| `tests/luau/` | Pruebas locales con Lune o Luau CLI compatible. |
| `build/` | Lugar compilado, panel e informes locales. |

## Agentes y tokens

El comando `brief` prepara texto sin iniciar una sesión de IA. Pruébalo en **Faro** con `--offline` para evitar también las búsquedas externas.

```powershell
.\Roblox.cmd brief RBX-001 --agent codex --role spec --offline
```

Copia la salida en tu sesión de IA, abierta en la carpeta del juego. El encargo incluye la regla de reconexión, las rutas de los dos scripts de servidor y el caso de prueba `RBX-001-R1`. Para cambiar de cliente, sustituye `codex` por `claude` (Claude Code), `opencode` (OpenCode) o `antigravity` (Antigravity).

Cuando el plan y la tarea estén aprobados y sus dependencias resueltas, cambia `--role spec` por `--role implement`. Entrega ese nuevo texto al agente que programará la mecánica. Para revisar el resultado con otro agente, usa `--role review`.

### Cómo se reduce el contexto

- El selector elige hasta tres [guías de trabajo](docs/skills.md) según la tarea. Para la primera tarea de Faro selecciona red y Luau. Puedes inspeccionarlo con `skills RBX-001 --role spec --agent codex --offline --json`.
- El encargo reserva espacio para requisitos y pruebas antes de añadir material opcional. El límite inicial de `brief` es de 800 tokens estimados. Si falta espacio para lo obligatorio, divide la tarea o ajusta `--budget`.
- El [índice del código](docs/contexto.md) identifica módulos relacionados. Los [resúmenes guardados](docs/reuse.md) se reutilizan mientras sus entradas sigan vigentes.
- `metrics benchmark` compara la preparación local de nueve encargos. Para saber cuánto gastaron los agentes, incluidos los reintentos y la revisión, usa los [recibos de consumo](docs/metrics.md). El límite del encargo solo cubre el texto preparado.

Sin `--offline`, el selector también puede buscar guías externas por categoría. Las presenta como candidatas para revisión. Incorporar instrucciones externas requiere una acción explícita.

### Qué se puede automatizar

| Modo | Qué ocurre |
| --- | --- |
| `autopilot` | Muestra la próxima tarea compatible y explica los bloqueos. No envía datos. |
| `autopilot --prepare opencode --limit 3` | Prepara hasta tres encargos autorizados sin archivos en común. Puedes elegir cualquiera de los cuatro clientes. |
| `autopilot --execute --limit 1` | Envía una tarea compatible a Codex y Claude Code, separa autor y revisor, prueba el cambio en una copia aislada de Git e integra los commits locales si pasa los controles. |

**Antes de usar `--execute`**, revisa la [configuración del piloto](docs/autopilot.md). Requiere una rama limpia con historial, dos sesiones de suscripción y una declaración vigente de cuota incluida. El envío comparte contexto con los proveedores y puede consumir cuota. La facturación depende de tus cuentas.

El piloto numérico de la versión 3 se conserva para cálculos de `src/shared`. Para cambios de cliente, servidor y módulos compartidos usa `blueprint` y `crew`. En el flujo de contratos `crew`, Herdr distribuye el trabajo entre Codex y Claude Code. Los agentes reciben contratos acotados. El integrador aplica los cambios en copias Git, verifica y avanza la rama local de uno en uno. Para coordinar también OpenCode y Antigravity de forma automática, usa [torneos con Herdr](docs/herdr25.md). Las decisiones de diseño, las aprobaciones, las compras y la publicación siguen bajo control del titular.

## Historial de producción

- **13.0.0** Tres modos continuos, pruebas en Studio, catálogo de ensayo y entrega con informes.
- **12.0.0** Producción integrada, pruebas por perfil, cooperativo y proyecto portable para revisar en Studio.
- **11.9.0** Panel comparativo de cohortes, ingresos y rendimiento por dispositivo con requisitos de alcance.
- **11.8.0** Crear y probar candidatos de reparación en copias aisladas con arbitraje opcional de Herdr.
- **11.7.0** Ocho perfiles de prueba por controles, evidencias de servidor y modo sin ventana opcional.
- **11.6.0** Perfil migrable con parcelas y decisiones, títulos equipables, reingreso y simulación de economía.
- **11.5.0** Percepción y memoria de patrulla, relevos, rastreo coordinado y rescate de radio.
- **11.4.0** HUD instalado desde la propuesta elegida, mezcla por actividad y montaje de modelos con atribución.
- **11.3.0** Planos transitables por semilla, distritos, senderos, circuitos, ciudadela, clima y luz.
- **11.2.0** Accesos entre módulos, defensa por oleadas, vueltas de pilotaje y circuitos con plazos.
- **11.1.0** Contratos de aceptación, preferencias en español y tareas de diseño pendientes.
- **11.0.0** Un diseño o una idea breve se convierte en misiones encadenadas y salas seleccionadas. Añadimos tres campañas editables y su verificación en un juego nuevo.
- **10.9.0** Cada compilación ejecuta las reglas seleccionadas. La copia de Studio mide las salas y declara los hitos simulados para la auditoría.
- **10.8.0** El circuito de conducción libre y las mazmorras con llave usan reglas verificables del servidor.
- **10.7.0** Las decisiones conducen a misiones y finales propios con validación de rutas.
- **10.6.0** El Centinela incorpora dos fases, avisos, habilidades con enfriamiento y crédito de equipo.
- **10.5.0** Los drones patrullan, investigan señales y acompañan al jugador. Un técnico atiende reparaciones.
- **10.4.0** El taller añade una bolsa, recolección, fabricación, equipamiento, trueque y venta por sesión.
- **10.3.0** Las parcelas permiten construir, girar y vender. Las misiones pueden exigir un hito concedido en el servidor.
- **10.2.0** El plan identifica las mecánicas y limita el contexto de guías y sugerencias por diseño.
- **10.1.0** Catálogo de veinte fuentes con avisos verificados, selector y propuestas de paquetes Wally.
- **10.0.0** El comando production full reúne un proyecto editable, música original, alternativas de interfaz, pruebas, ZIP y una auditoría comercial que separa lo comprobado de lo pendiente.
- **9.9.0** Analítica voluntaria de progreso y materiales en el servidor. El informe local calcula conversión, retención D1 y D7 y propone una prueba para el paso con más abandonos.
- **9.8.0** El juego pasa 16 rondas de reglas con entradas desordenadas y duplicadas. Se prepara otra copia para probar en Studio con uno o dos clientes. La reparación de contraste conserva el original.
- **9.7.0** Una tienda de prueba admite productos y pases. Seis perfiles comparan el avance gratuito y de pago. Las ventas empiezan desactivadas.
- **9.6.0** Los perfiles opcionales guardan avance en el servidor, distinguen sesiones y aíslan las pruebas de los datos reales.
- **9.5.0** Cada proyecto comparte una paleta, iluminación y escenografía temática con un plano HTML y mediciones de contraste.
- **9.4.0** Los efectos eligen variantes sin repetición inmediata, distinguen superficies y dejan espacio en la mezcla para avisos.
- **9.3.0** Fraseo, secciones, variación rítmica y dinámica, interpretación de golpes propios y evaluación por voz.
- **9.2.0** Recorridos propios de 1 a 128 objetivos y doce mecánicas con HUD y validación de servidor.
- **9.1.0** Director para planes SDD, Markdown y JSON, recursos y recuperación por etapa.

## Música y efectos

Prueba un paisaje sonoro de navegación con un bucle de 36,6 segundos. Python genera el material en tu equipo, sin modelos descargados, suscripción, GPU ni conexión a Roblox.

```powershell
.\Roblox.cmd audio doctor
.\Roblox.cmd audio production mareas --recipe examples/audio/tides.json
```

Abre `build/audio/mareas/takes/main/player.html`, pulsa **Escuchar** y cambia de Puerto a Travesía o Tormenta. Prueba los diez efectos. La carpeta contiene la partitura editable, el MIDI, las capas WAV y el análisis técnico. Con FFmpeg local puedes medir la transición con `sound compare mareas --from-state travesia --to-state tormenta --sync bar`. Revisa [la escucha por estados](docs/sound21.md). Para un proyecto con diseño completo usa `audio production tema --from-plan` o empieza con `audio production pista --prompt "Carreras nocturnas"`.

[Guía de audio y licencias](docs/audio.md) · [Herramientas opcionales](docs/audio-external.md) · [Mezclador de Roblox](tools/audio/README.md)

El estado comercial se mantiene pendiente hasta revisar los derechos y comprobar los IDs y permisos en la experiencia. Ni el generador ni la sala de escucha suben archivos a Roblox.

## Evolución del audio

- **9.0.0** Producción local de principio a fin, sala de escucha, enrutamiento para audio y revisión opcional en Herdr.
- **8.9.0** Derechos por grabación y composición, evidencia de insumos, créditos, control de IDs y prueba de Studio para la entrega comercial.
- **8.8.0** Análisis PCM, picos por estado, silencios, repetición y corrección de uniones en otra toma.
- **8.7.0** Mezclador Luau, estados dinámicos, ambientes, sincronización y modelo Rojo de ensayo sin IDs.
- **8.6.0** ACE-Step opcional por bucle local e incorporación de WAV externos en una copia con trazabilidad.
- **8.5.0** Efectos originales de interfaz, avisos, recompensas, pasos, impactos y ambientes de lluvia y viento.
- **8.4.0** Composición, tres capas sincronizadas, mezcla WAV, MIDI, partitura editable y caché por toma.
- **8.3.0** Dirección musical a partir del plan SDD, texto o receta, con estados editables para cada juego.
- **8.2.0** Proyectos editables para Music Skill, Audio as Code, SFX Skill y ajustes de LoopSmith con `audio bridge`.
- **8.1.0** Diagnóstico de audio, espacio, procesadores y herramientas opcionales con `audio doctor`.

## Laboratorio de prototipos

Abre `.\Roblox.cmd lab desktop` para crear una ronda y editar su escenario. Para probar el flujo completo sin una cuenta de IA, ejecuta este ejemplo con Rojo y Lune instalados.

```powershell
.\Roblox.cmd lab deliver puerto --title "La señal del puerto" --mechanics examples/mechanics/relay.json --scene examples/lab/harbor.json
```

El juego propone reparar un faro y transmitir una señal. Puedes conseguir recursos en distinto orden, pero el equipo tendrá que reunir tres antes de pagar la reparación. El harness comprueba cada orden de gasto posible, ensaya la misión, compila el lugar y verifica que se puede reconstruir. El campo `archive` indica dónde quedó `delivery.zip`.

| En el ZIP | Para qué sirve |
| --- | --- |
| `juego/game.rbxlx` | Abrir la ronda en Studio y jugar con el HUD y las reglas del servidor |
| `juego/index.html` | Ensayar las decisiones en 2D sin instalar Studio |
| `editor/index.html` | Mover objetivos y piezas, revisar zonas bloqueadas y exportar otro mapa |
| `modulos/Objectives.rbxmx` | Conectar los objetivos a eventos que ya valida tu servidor |
| `modulos/Scene.rbxmx` | Importar solo el escenario en una copia del juego |

También puedes crear recorridos, recolecciones y retos cooperativos, escribir objetivos propios o pedirlos a un agente opcional. Las plantillas representan acciones con placas. El código específico de combate, conducción o inventario se integra en tu juego. El editor es cenital y trabaja con piezas nativas.

**Corrección en Studio.** En una copia local generada, `lab repair` puede restaurar la salida y las placas, ejecutar la ronda y verificar el resultado. Para otro proyecto, `lab guard` compila un plugin opcional que registra y restablece propiedades de una selección. Ninguna de estas herramientas publica el juego. La validación local deja pendiente la prueba real en Studio.

[Guía 8.0](docs/lab.md) · [Editor](docs/lab-editor.md) · [Mecánicas](docs/lab-mechanics.md) · [Reparación](docs/lab-repair.md) · [Plugin Guard](docs/lab-guard.md)

## Evolución del laboratorio

- **8.0.0** [Entrega verificada](docs/lab.md) en un ZIP y [Guard](docs/lab-guard.md) para copias locales existentes.
- **7.9.0** [Módulos reutilizables](docs/lab-kit.md) para juegos existentes y editor desde el escritorio.
- **7.8.0** [Corrección en Studio](docs/lab-repair.md) con diagnóstico, prueba de la ronda y reversión controlada.
- **7.7.0** [Recorridos en Studio](docs/lab-studio.md) que contrastan servidor, cliente, saldo y puntos.
- **7.6.0** [Diseño de objetivos](docs/lab-mechanics.md) por texto o agente y eventos validados desde el servidor.
- **7.5.0** [Editor visual](docs/lab-editor.md) con arrastre, cuadrícula, historial y exportación local.
- **7.4.0** [Planos editables](docs/lab-scene.md) con objetos nativos y detección de rutas bloqueadas.
- **7.3.0** [Partidas personalizadas](docs/lab-custom-runtime.md) con HUD, puntuación y recursos en el servidor.
- **7.2.0** Objetivos con dependencias y [análisis de bloqueos](docs/lab-mechanics.md).

## Interfaces

Para equipar las variantes completas con el panel de equipo, consulta [Fusion y OnyxUI](docs/dashboard18.md). Las herramientas siguientes también sirven para diseñar componentes y pantallas independientes.

[Producción de interfaces 7.0](docs/ui-7.md) genera tres composiciones, revisa los doce tamaños, intenta corregir defectos y empaqueta editores, scripts e informes. Para probarlo en Windows con Rojo ya instalado ejecuta lo siguiente.

```powershell
.\Roblox.cmd ui production viaje --prompt "Menú, HUD, inventario y mapa de exploración" --autonomous --studio
```

Abre `board` para comparar y `archive` para compartir una copia de prueba. Sin Rojo omite `--studio`. Las propuestas locales no necesitan cuenta. Los [recorridos en Studio](docs/ui-tour.md) y la [crítica visual independiente](docs/ui-blind.md) son verificaciones separadas. La operación no instala scripts en tu juego ni publica recursos.

### Diseño básico compatible con 6.1

El [taller de interfaces](docs/ui.md) genera menús, HUD, tienda, inventario y otras pantallas para cualquier experiencia. Prueba el HTML interactivo en doce tamaños y exporta Luau. Funciona sin suscripción ni API. La opción `--studio` requiere Rojo y añade un lugar aislado y un modelo importable.

```powershell
.\Roblox.cmd ui demo --all --studio
.\Roblox.cmd ui init viaje --title "Islas del Alba" --prompt "Menú, HUD, tienda, inventario y ajustes de estilo retro"
.\Roblox.cmd ui build viaje --studio
```

Abre la ruta de `board` en un navegador o la de `place` en Studio. Edita `ui/viaje/ui.json` y repite el último comando. La tienda y los premios muestran datos de ejemplo. Conecta sus eventos al servidor del juego antes de utilizarlos.

- [28 iconos propios, cuatro estados y atlas PNG](docs/ui-icons.md).
- [Intercambio local con BloxUI, BloxMaps, Figma, Pixel Studio y Effigy](docs/ui-import.md).
- [Prueba de controles, capturas y medidas en Studio](docs/ui-studio.md).

## Modelos 3D

El [taller de arte](docs/art.md) parte de la función del objeto, la cámara y el estilo de cada juego. Sirve para esculpir una malla con una receta o revisar un GLB existente. Estos son renders reales de Blender de cuatro modelos estáticos originales. Se generan bajo demanda y quedan fuera de la partida hasta que decidas integrarlos.

| Entorno | Criatura | Vehículo | Objeto |
| --- | --- | --- | --- |
| ![Portal de piedra con arco y medallón](docs/gallery/arch.png) | ![Criatura con cola curva y broche verde](docs/gallery/moss.png) | ![Nave con dos turbinas](docs/gallery/kestrel.png) | ![Farol de latón y esmalte](docs/gallery/beacon.png) |
| [Umbral del Alba](tools/art/recipes/arch.json) | [Bellotita](tools/art/recipes/moss.json) | [Aguijón](tools/art/recipes/kestrel.json) | [Luciérnaga](tools/art/recipes/beacon.json) |

### Taller integrado de la versión 6.0

[Prueba el taller completo](docs/production.md) con una receta propia, un GLB o dos propuestas de Herdr. La ruta local usa Blender y Python. Incluye ocho vistas, una toma en arcilla, materiales, rig opcional y una galería con las variantes y sus observaciones. Este ejemplo crea un borrador sin enviar datos a un proveedor.

```powershell
.\Roblox.cmd art init farol --purpose "Señalar rutas seguras" --style "Latón y esmalte" --signature "Globo cálido colgante" --width 3 --budget 3300
.\Roblox.cmd art production farol tools/art/recipes/beacon.json --size 128 --execute
```

Abre el index.html de `board`. Para ver los dos encargos de IA sin enviarlos, usa `art production farol --herdr`. La ejecución de Herdr es opcional y consume cuota de las sesiones existentes. La [crítica visual local](docs/refine.md) y las [capturas en Studio](docs/artcapture.md) se habilitan aparte.

### Probar la galería

```powershell
.\Roblox.cmd art doctor
.\Roblox.cmd art examples
```

Abre el index.html indicado en board. Cambia de vista, compara el detalle con la versión de fondo y prueba el GLB en Studio. Si no tienes Blender usa `art examples --mesh-only` para crear las mallas con Python. El modo normal funciona sin cuentas de IA.

| Objetivo | Herramienta |
| --- | --- |
| Definir estilo, escala y referencias | [art init y art brief](docs/art.md) |
| Diseñar modelos propios y materiales | [Recetas, perfiles, curvas y simetría](docs/sculpt.md) |
| Obtener dos alternativas con tus suscripciones | [art team con Herdr](docs/art-team.md). Previsualiza los encargos por defecto. |
| Comparar y corregir | [art compare, art review y art board](docs/art.md). La [crítica de visión local](docs/eyes.md) es opcional. |
| Probar una malla en el juego | [ArtMount](docs/art-mount.md), art studio y art check --studio |
| Preparar la entrega | art status --studio y [factory check --commercial](docs/factory.md) |

La rúbrica humana requiere 85 de 100, revisión de los puntos específicos del objeto y ningún bloqueo. La evaluación automática detecta problemas y propone ajustes. No acredita una prueba de juego ni una licencia comercial.

### Reutilizar recursos

Busca primero en el catálogo local. Esta consulta devuelve hasta tres candidatos marcados como CC0 y permite revisar su origen antes de descargar nada.

```powershell
.\Roblox.cmd assets search "server rack" --cc0 --limit 3
```

Con `--online` puedes ampliar la búsqueda a Poly Haven y ambientCG. Revisa la ficha, la autoría, las texturas y las marcas visibles. El [registro de licencias](docs/catalogo.md) conserva la procedencia y permite auditar los archivos. La etiqueta CC0 por sí sola no resuelve los derechos de terceros.

También puedes crear modelos propios, optimizar sus [mallas y texturas](docs/optimize.md) y organizar el [mapa por zonas](docs/scene.md). Estos dos ejemplos son opcionales.

| [PC beige · Python y Blender](docs/arte.md) | [Switch modular · Bob](docs/integraciones.md#modelos-3d) |
| --- | --- |
| ![PC con monitor de fósforo verde](assets/pc-beige/preview.png) | ![Switch de seis puertos](tools/integrations/switch.png) |
| 1,456 triángulos · OBJ, MTL y GLB | 808 triángulos · archivo procedural y GLB |

## Pruebas y entrega

Ejecuta estos controles desde la carpeta del juego con las herramientas instaladas.

| Comando | Cuándo usarlo |
| --- | --- |
| `preflight --json` | Antes de pedir ayuda a un agente. Distingue problemas de código, configuración y herramientas. |
| `verify` | Después de cambiar código. Ejecuta pruebas, revisa formato y tipos, analiza el código y compila con Rojo. |
| `delivery matrix` | Para ver qué criterio depende de una prueba Luau y cuál requiere una observación en Studio. |
| `delivery sheet` | Con el plan aprobado y el juego verificado, para preparar la ficha de pruebas manuales de esa revisión. |
| `delivery check` | Antes de entregar. Informa de pruebas ausentes, tareas pendientes o evidencia que quedó desactualizada. |
| `packages status` | Verificar versiones, licencias y archivos instalados en el proyecto. |
| `variants privacy ID` | Clasificar las piezas y revisar los bloqueos de salida. |
| `variants playtest ID d --file PartidasD.json` | Registrar las observaciones de jugadores para D. |
| `variants licenses ID final --strict` | Comprobar el registro de derechos de la mezcla vigente. |
| `budget status` | Consultar gastos y reservas de la copia local. |
| `variants audit ID --integrations` | Cotejar el último ZIP equipado y los archivos de sus proyectos. |
| `multistudio --clients 2` | Consultar el plan de comprobaciones en Studio antes de iniciar una sesión local. |
| `release-check` | Al cambiar la plantilla, para comprobar que también genera proyectos independientes y limpios. |

**Una compilación correcta no demuestra que el juego sea jugable.** Prueba en Studio la interacción, la red y los dispositivos previstos. Los [bots](docs/bots.md) de la plantilla comprueban la geometría del punto de aparición. Adapta sus reglas a las mecánicas de tu juego. El [control de entrega](docs/delivery.md) no publica la experiencia en Roblox.

<details>
<summary><strong>Comprobaciones del repositorio y límites de las pruebas</strong></summary>

Desde una copia con Git, Bash y Python en Linux o WSL, ejecuta la revisión completa con las herramientas instaladas.

```bash
bash scripts/harness status
bash scripts/harness check --fresh --brief
```

El perfil completo exige pruebas, compilación, análisis estático, tipos, formato y auditoría local. El [flujo de GitHub Actions](.github/workflows/harness.yml) se inicia manualmente y puede consumir minutos de tu cuenta.

Las verificaciones locales de esta versión se ejecutaron en Linux. La integración de los agentes se probó con respuestas simuladas. La validación en Windows nativo, las sesiones reales y las partidas con dos clientes en Studio quedan pendientes.

</details>

## Más documentación

[Arquitectura](docs/architecture.md) · [Revisión](CHECKPOINTS.md) · [Verificación](docs/verification.md) · [Seguridad](docs/security.md) · [Pruebas de Studio](docs/studio-test.md) · [Rendimiento](docs/performance.md) · [Biblioteca de recursos](docs/library.md) · [Distribución](docs/distribucion.md)

<details>
<summary><strong>Versiones del harness · 0.3.0 a 13.0.0</strong></summary>

- [8.0.0 · Laboratorio, módulos y restauración local](docs/lab.md)
- [12.1.0 a 13.0.0 · Partidas continuas, misiones en Luau, pruebas y entrega](docs/produce.md)
- [12.0.0 · Crear, probar y revisar una experiencia](docs/create.md)
- [11.0.0 · Biblioteca de mecánicas y campañas](docs/gameplay.md)
- [10.0.0 · Producción desde un diseño propio](docs/game-production.md)
- [9.0.0 · Música y efectos adaptativos](docs/audio.md)
- [7.1.0 · Laboratorio de prototipos jugables](docs/lab.md)
- [7.0.0 · Producción autónoma de interfaces](docs/ui-7.md)
- [6.9.0 · Corrección acotada, preferencias locales y evaluación visual ciega](docs/ui-7.md)
- [6.8.0 · Recorridos por entradas con capturas y comparación en Studio](docs/ui-7.md)
- [6.7.0 · Variantes por composición y paneles opcionales de Herdr](docs/ui-7.md)
- [6.6.0 · Estados de la interfaz y confirmación de solicitudes en Lune](docs/ui-7.md)
- [6.5.0 · Dispositivos, accesibilidad y vistas 3D](docs/ui-7.md)
- [6.4.0 · Editor y estilos propios](docs/ui-7.md)
- [6.3.0 · Composición y migración](docs/ui-7.md)
- [6.2.0 · Dirección artística por juego](docs/ui-7.md)
- [6.1.0 · Interfaz, iconos, importación y revisión de pantallas](docs/ui.md)
- [5.1.0 a 6.0.0 · Taller integrado](docs/production.md), [geometría](docs/geometry.md), [Blender MCP](docs/bridge.md), [acabados](docs/surface.md), [animación](docs/puppet.md) y [pruebas de Studio](docs/artcapture.md)
- [4.1.0 a 5.0.0 · Arte, generación de mallas, equipo y validación visual](docs/art.md)
- [4.0.0 · Entrega por juego, comentarios y simulación](docs/factory.md)
- [3.9.0 · Kilo y OmniRoute local](docs/routes.md)
- [3.8.0 · Corrección acotada](docs/cycle.md)
- [3.7.0 · Tienda opcional](docs/shop.md)
- [3.6.0 · Auditoría comercial](docs/rights.md)
- [3.5.0 · Ensayos en Studio](docs/rehearsal.md)
- [3.4.0 · Escenas e interfaz](docs/playable.md)
- [3.3.0 · Reglas y pruebas de Luau](docs/playable.md)
- [3.2.0 · Equipo Herdr nativo](docs/crew.md)
- [3.1.0 · Tareas por contrato](docs/blueprint.md)
- [3.0.0 · Piloto supervisado con revisión independiente e integración local](docs/roadmap-3.md)
- [2.9.0 · Medición por tarea aceptada y pruebas de regresión](docs/roadmap-3.md)
- [2.8.0 · Entrega respaldada por evidencias de cada criterio](docs/roadmap-3.md)
- [2.7.0 · Cola recuperable y clientes de suscripción nativos](docs/roadmap-3.md)
- [2.6.0 · Diagnóstico previo y pruebas por alcance](docs/roadmap-3.md)
- [2.5.0 · Análisis de contradicciones y cambios del plan](docs/roadmap-3.md)
- [2.4.0 · Mapa Luau y reutilización por dependencias](docs/roadmap-3.md)
- [2.3.0 · Encargos compactos con criterios y pruebas protegidas](docs/roadmap-3.md)
- [2.2.0 · Diagnóstico por perfil y Windows x64](docs/roadmap-3.md)
- [2.1.0 · Plan de juego, proyectos por género y pruebas adaptables](docs/gameplan.md)
- [2.0.0 · Panel visual, selección de recursos y validación integral](docs/panel-visual.md)
- [1.9.0 · Reutilización de resultados por tarea y presupuesto de contexto](docs/reuse.md)
- [1.8.0 · Presupuestos por dispositivo y contraste con mediciones de Studio](docs/performance.md)
- [1.7.0 · Simulación reproducible de jugadores y pruebas de aislamiento](docs/bots.md)
- [1.6.0 · Paletas y comprobación de coherencia visual de escenas](docs/scene-style.md)
- [1.5.0 · Búsqueda de música, sonidos, iconos y fuentes por licencia](docs/media.md)
- [1.4.0 · Escenarios de ciber, sala de servidores y arcade para Roblox](docs/scene.md)
- [1.3.0 · Biblioteca local compartida, procedencia y detección de duplicados](docs/library.md)
- [1.2.0 · Optimización de mallas, texturas, colisiones y niveles de detalle](docs/optimize.md)
- [1.1.0 · Buscador de modelos CC0, importación y trazabilidad](docs/catalogo.md)
- [1.0.0 · Distribución, referencia automática y validación de la plantilla](docs/distribucion.md)
- [0.9.0 · Panel local de consumo, recursos y equipos en Rust](docs/panel.md)
- [0.8.0 · Simulación de economía, precios y rebirths](docs/economy.md)
- [0.7.0 · Pruebas multijugador y medición de la partida](docs/studio-test.md)
- [0.6.0 · Modelos por lotes, huellas de exportación y comparación visual](docs/assets.md)
- [0.5.0 · Conexión local con Roblox Studio mediante MCP](docs/studio-mcp.md)
- [0.4.0 · Cuotas, selección de cliente y recuperación de sesiones](docs/team-recovery.md)
- [0.3.0 · Intenciones, índice Luau y memoria de decisiones](docs/contexto.md)

</details>

Este proyecto adapta el trabajo de [AlexisSM377](docs/origen.md). El [aviso de licencia original](LICENSE.upstream) describe las condiciones del código de origen.
