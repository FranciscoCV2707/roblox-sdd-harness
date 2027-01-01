# Roblox SDD Harness 33.0.0

**Para crear un juego a partir de tu idea, empieza con `game create`.** Dale un documento de diseño o una frase. Herdr coordina Claude Code, Codex, Antigravity y OpenCode Go para convertirlo en un plan, programar en Luau, revisar los cambios y construir un proyecto de Roblox con Rojo.

El género es libre. Las mecánicas nuevas requieren código, presupuesto de cuota y pruebas. Una idea grande puede necesitar varias iteraciones. El harness conserva el documento original, presenta las dudas y espera **una aprobación del plan completo**. Si falta una prueba, la entrega queda pendiente.

[Modelos con permiso](docs/game32.md) · [Contrato del kit](docs/kit32.md) · [152 guías automáticas](docs/game31.md) · [864 requisitos y guías por tarea](docs/game30.md) · [Talleres de la versión 29](docs/game29.md) · [Recuperación](docs/game28.md) · [Guía del flujo](docs/game27.md) · [Interfaz móvil](docs/ui26.md) · [Privacidad](docs/privacidad19.md) · [Torneos opcionales](docs/tournament24.md) · [Manual de las versiones anteriores](MANUAL.md)

## Inicio rápido

Necesitas Python 3.10 o posterior y Git. Desde la raíz del repositorio en PowerShell, prepara las herramientas y guarda tu documento UTF-8 como `idea.md`. En Linux y macOS sustituye `.\Roblox.cmd` por `python3 harness.py`.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd game create borrador --design idea.md --auto-coverage --auto-skills --auto-repair --no-extra-cost
Start-Process .agent-team\games\borrador\Resumen.html
```

Este primer ejemplo guarda el diseño y selecciona requisitos localmente, sin enviar encargos. El estado `quota_required` es normal. Para empezar con una frase puedes sustituir `--design idea.md` por `--query "Incuba huevos, equipa mascotas de distinta rareza y conserva el equipo al renacer"`.

## Menos esperas en la versión 33

**Con un kit existente**, analiza primero su plan. Estos comandos leen datos locales, consumen cero turnos y dejan el original intacto. Sustituye la ruta por tu ZIP, carpeta o archivo de plan.

```powershell
$kit = ".\MiJuego.zip"
.\Roblox.cmd kit analyze $kit
.\Roblox.cmd kit optimize $kit --workers 4 --export
.\Roblox.cmd kit brief $kit --task RBX-001 --role author
```

Revisa dependencias, rutas y contratos antes de adoptar el borrador. En una copia de juego que ya tenga el plan aplicado, `kit work` muestra las tareas disponibles. Con autorización puede repartirlas y guardar candidatos revisados, sin modificar el tablero ni ejecutar el código recibido. [Preparar y comprobar un kit](docs/kit33.md).

**Con una idea nueva**, sigue [el flujo con las cuatro IA](#usar-las-cuatro-ia). Cada respuesta lista avanza sin esperar a la más lenta. El máximo de cuatro se ajusta al equipo, a la cuota y a las dependencias. Para seguir una ejecución desde otra terminal usa `game monitor mi-juego`. [Sesiones, pausas y reanudación](docs/game33.md) · [Caché de recursos](docs/cache33.md).

**Durante la programación de un proyecto Luau**, ejecuta `quick --level edit` al editar, `quick --level module` al probar reglas, `quick --level integration` al unir cambios y `quick --level stage` al cerrar una etapa. Para un kit con etapas numeradas usa `kit check --stage N`. Reserva `verify` y las pruebas de Studio para la validación completa. [Qué comprueba cada nivel](docs/tests33.md).

## Modelos 3D con permiso

Prueba primero la búsqueda local. El índice contiene **1,994 referencias**. Buscar, comparar candidatos y preparar el inventario consume cero turnos de Herdr. Cada archivo requiere comprobar su procedencia y permiso.

```powershell
.\Roblox.cmd game models --query "mesa"
```

Al crear un juego, el planificador puede pedir mallas en `models_wanted`. Revisa la lista, el coste geométrico y las piezas provisionales en `Resumen.html` o con `game models mi-juego`. **Conviene completar el kit antes de aprobar** para ahorrar revisiones. La incorporación a tu cuenta queda en tus manos.

Puedes usar modelos originales con piezas, cuñas y materiales de Roblox. `--model-profile auto` adapta los límites al diseño y al perfil de recursos. Para una escena grande, `--model-profile full` admite 40 modelos, 64 piezas por modelo y 1,200 en total. [Cómo elegir, preparar y comprobar un lote](docs/game32.md).

## Guías automáticas para las cuatro IA

`game create` selecciona entre **152 fichas propias** según la tarea, los puntos del diseño y el rol de autor o revisor. Las cuatro IA reciben las guías en sus encargos de Herdr. El registro y la selección son locales y consumen **cero turnos de IA**. No necesitas instalar una copia por cliente.

`setup` intenta verificar documentación de 137 referencias públicas con revisión fija. Otras 13 requieren selección explícita y dos están bloqueadas. Si una fuente falla, las fichas propias siguen disponibles. Para instalar las herramientas sin consultar esas fuentes usa `setup --offline-skills`. [Revisión, caché y aprendizaje local](docs/game31.md).

```powershell
.\Roblox.cmd game knowledge
.\Roblox.cmd game knowledge --query "HUD móvil de restaurante con comandas y paciencia de los clientes"
```

## Elegir requisitos sin gastar cuota

El catálogo de requisitos incluye 864 puntos en 36 áreas. Usa `--auto-coverage` para detectar requisitos en la idea, `--auto-skills` para asignar guías por tarea (activo por defecto) y `--auto-repair` para concentrar las correcciones en bloques incompletos. Puedes probar la selección sin crear un proyecto.

```powershell
.\Roblox.cmd game points --suggest "Simulador de restaurante en celular con comandas y paciencia de los clientes"
.\Roblox.cmd game points --points 33.01-33.08,19.20 --detail
```

Si la selección automática queda vacía, el harness se detiene antes de pedir el plan. Usa `game points --groups` para explorar 108 grupos, elige los IDs pertinentes o retira `--auto-coverage` y escribe **Mecánica central** en tu diseño. El control del plan busca una acción y un resultado vinculados a tu idea. Revisa el aviso si solo se detecta la plataforma o el HUD.

Para elegir el alcance exacto añade `--points 33.01-33.08,19.20` o `--points-file puntos.json` al crear el juego. Los IDs explícitos tienen prioridad. El resumen distingue referencias, criterios y pruebas verificadas. Permite exportar una selección para el siguiente proyecto. [Cómo interpretar el informe y reutilizar código verificado](docs/game30.md).

## Probar los talleres sin gastar cuota

Después de `setup` puedes recorrer una plaza con 21 banderines al viento, iluminación de atardecer, caminos y vegetación. No necesitas Herdr ni cuentas de IA para compilarla.

```powershell
.\Roblox.cmd game preview patio
.\Roblox.cmd game catalog --query luz
```

Abre en Studio el `Juego.rbxlx` de la ruta `place` y pulsa **Play**. En la misma carpeta encontrarás las texturas y los WAV para evaluar en tu equipo. Para una versión editable del farol, instala Blender localmente y añade `--blender`. [Cómo personalizar la escena](docs/game29.md#vista-previa-local).

## Usar las cuatro IA

1. Instala Herdr y los ejecutables `claude`, `codex`, `agy` y `opencode` fuera del proyecto. Inicia sesión con tus suscripciones. Abre `herdr --session roblox` en una terminal y déjala abierta.
2. Comprueba que los cuatro clientes tienen cuota incluida. Desactiva pagos por consumo, recargas, excedentes y **Use balance** en OpenCode Go. El harness admite **$0 de gasto adicional autorizado**. Depende de tus declaraciones y la configuración de tus cuentas. No puede comprobar todas las facturas.
3. En otra terminal ejecuta el diagnóstico compartido y declara únicamente los cupos comprobados. El ejemplo supone que acabas de verificar los cuatro. La vigencia está expresada en minutos.

```powershell
.\Roblox.cmd game doctor --session roblox
foreach ($agente in 'claude','codex','antigravity','opencode') {
    .\Roblox.cmd team quota --agent $agente --state included --minutes 60
}
.\Roblox.cmd team quota --json
$modeloGo = Read-Host "Identificador incluido que empieza por opencode-go/"
```

### 1. Generar y revisar el plan

Este ejemplo inicia un proyecto llamado `mi-juego`. Al habilitar los turnos compartes el diseño con los clientes seleccionados. Usa un documento que puedas compartir. Los identificadores son únicos y el modelo de Go queda fijado al crear el proyecto.

```powershell
.\Roblox.cmd --power auto game create mi-juego --design idea.md `
  --orchestrator herdr --session roblox --agents claude,codex,antigravity,opencode `
  --auto-coverage --auto-skills --auto-repair --model-profile auto `
  --opencode-model $modeloGo --workers 4 --autonomous --rounds 2 --max-turns 48 --workshops auto `
  --included --no-overage --no-extra-cost
Start-Process .agent-team\games\mi-juego\Resumen.html
```

El planificador recibe los esquemas pertinentes. El autor y el revisor reciben hasta tres bloques de guía y 300 tokens estimados por encargo de forma predeterminada. Para dar más instrucciones a los autores puedes elegir `--guide-budget 1200` al crear el proyecto. La revisión conserva el tope de 300. El resto del encargo y la respuesta también consumen cuota. En `Resumen.html` puedes revisar los nombres de las guías y la estimación por tarea.

El reparto combina cuota declarada y especialidad. Si conoces el porcentaje restante puedes declararlo con `--left` en `team quota`. Limita un cliente al crear el juego con `--agent-turns claude=10`. Es repetible y admite cero para excluirlo.

El límite predeterminado es de **48 turnos acumulados por juego**. Para un plan corto con 20 tareas hacen falta al menos 41. Los relevos y reintentos cuentan. Un turno mide un encargo, no los tokens ni la cuota real de tu suscripción. El filtro local comprueba el original completo antes de enviarlo. Elimina enlaces, correos y secretos del documento que vayas a compartir.

Compara cada requisito con tu diseño, revisa los supuestos y abre las pantallas propuestas. Si hay preguntas, [corrige el plan](docs/game27.md#corregir-el-plan). Cuando veas `approval_required` copia la huella de 64 caracteres del resumen.

### 2. Aprobar una vez y construir

```powershell
$huella = Read-Host "Huella del plan que revisaste"
.\Roblox.cmd --power auto game approve mi-juego --digest $huella --minutes 50 --included --no-overage --no-extra-cost
.\Roblox.cmd game status mi-juego
```

El ejemplo permite iniciar trabajo durante 50 minutos. Para seguir en otra sesión usa el mismo ID con `game resume mi-juego --minutes 50 --included --no-overage --no-extra-cost`, tras comprobar que la cuota sigue vigente. Cada autor entrega archivos Luau y otro cliente revisa los criterios contra el texto original. El coordinador ejecuta las pruebas de lógica, analiza los tipos y construye el candidato en `build/games/mi-juego/<huella>/Juego.rbxlx`. El campo `build` indica la ruta exacta.

### 3. Probar en Roblox Studio

Con Studio MCP configurado y una copia de desarrollo de confianza puedes añadir `--studio-qa` al comando de aprobación para probar y corregir en la misma ejecución. También puedes revisar primero el código y continuar después.

```powershell
.\Roblox.cmd --power auto game resume mi-juego --studio-qa --included --no-overage --no-extra-cost
.\Roblox.cmd game audit mi-juego
```

`game resume` reutiliza el trabajo guardado. Si se agota una cuota, comprueba la cuenta antes de renovar su declaración. Sin Studio, el proyecto y sus fuentes quedan disponibles con `studio_pending`. Las pruebas de juego que requieran observación humana siguen abiertas. La publicación, las licencias y la decisión de si el juego es divertido quedan en tus manos.

La QA registra capturas, indicadores de rendimiento y alertas técnicas. Puedes activar la [crítica visual con un modelo local](docs/game29.md#revisión-visual) y autorizar una sola corrección dirigida. Las mallas, animaciones y pistas que se reproducen en Roblox requieren alias de recursos autorizados. Generar un archivo local no lo publica.

## Recuperar un juego sin empezar de cero

Consulta `Resumen.html` para ver los turnos disponibles y las tareas pendientes. Si falla un script o una prueba identificable, solo se corrige la tarea responsable. En `diagnosis_required` se conserva la compilación y se espera un diagnóstico. En `stalled` se ha detectado una propuesta repetida.

```powershell
.\Roblox.cmd game checkpoints mi-juego
.\Roblox.cmd game repair mi-juego --task incubadora --note "Espera a que aparezca la incubadora antes de conectar el evento" --rounds 3
.\Roblox.cmd --power auto game resume mi-juego --studio-qa --included --no-overage --no-extra-cost
```

Sustituye `incubadora` por el identificador del plan. `game repair` solo prepara la corrección. [Cómo restaurar una versión, ampliar límites o cambiar el plan](docs/game28.md).

## Qué comando usar

| Objetivo | Entrada |
| --- | --- |
| Programar un juego de cualquier género desde tu documento | [`game create`](docs/game27.md) |
| Comparar entre tres y seis prototipos compatibles | [`tournament run`](docs/tournament24.md) |
| Trabajar en el árbol actual con un plan manual | [`plan`](docs/gameplan.md) |
| Diseñar HUD y menús para teléfono | [`ui production`](docs/ui26.md) |
| Producir modelos, revisar recursos y preparar audio | [Taller 3D](docs/production.md) y [audio](MANUAL.md#música-y-efectos) |
| Ejecutar pruebas y compilar la base del harness | `.\Roblox.cmd verify` |

El torneo queda como herramienta opcional. `comparison_done` indica que terminó la comparación. `readiness` y `Resumen.html` detallan los requisitos pendientes. Si pides mascotas, una misión de drones no cuenta como prueba de que funcionen las mascotas.

## Interfaz móvil

| Comanda de restaurante | Barra de tycoon |
| --- | --- |
| ![HUD de restaurante en el editor](docs/ui26-kitchen.png) | ![HUD de tycoon en el editor](docs/ui26-tycoon.png) |

El plan puede definir sus propias pantallas, acciones y navegación. El taller compara tres composiciones en doce perfiles e incorpora el LocalScript elegido al juego. Las imágenes de arriba son ejemplos del editor. La prueba de Studio evalúa la pantalla real del candidato en escritorio y en el emulador móvil.

El taller usa la dirección artística de `art` en la paleta, la tipografía y las formas. La prueba del HUD comprueba el 20 % de ocupación, los controles de 44 px, el área segura y las superposiciones. Los criterios de Studio pueden incluir clics, teclas y cambios de estado observables. El plan también admite modelos 3D estáticos y exportación con Blender local. [Ejemplos y límites](docs/game28.md).
