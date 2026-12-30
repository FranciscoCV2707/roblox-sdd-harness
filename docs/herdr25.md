# Cuatro clientes de programación en un torneo con Herdr

El torneo tiene de tres a seis plazas. Cada autor empieza en una carpeta vacía fuera del repositorio, con un objetivo común y un enfoque distinto. El coordinador guarda sus entregas por separado. Compila los scripts en cuarentena y compara sus decisiones con nueve componentes de las variantes locales. Solo las piezas compatibles y verificadas del proyecto local pasan a la final.

## Antes de dejar el equipo solo

1. En Windows, usa PowerShell en la raíz del juego y ejecuta `.\Roblox.cmd setup`. En Linux cambia `.\Roblox.cmd` por `python3 harness.py`. El adaptador de Herdr llama a los ejecutables sin Bash ni WSL. En Windows se necesitan ejecutables nativos `.exe` en PATH, fuera del proyecto. Un lanzador `.cmd` de un gestor de paquetes no cumple esa comprobación.
2. Instala [Herdr](https://herdr.dev/tui/docs/agent-automation/) y los clientes que quieras usar. El contrato de la CLI se contrastó con Herdr 0.9.5. Abre cada cliente antes del primer torneo para iniciar sesión y resolver sus diálogos. Usa perfiles sin claves por consumo, compras automáticas, recargas ni excedentes. No introduzcas claves en el comando del torneo.
3. Revisa `.\Roblox.cmd plan check`. En un juego con planificación obligatoria, aplica el [plan del juego](gameplan.md) y obtén la aprobación del responsable. La plantilla vacía no constituye un plan aprobado.
4. Abre en una terminal de confianza `herdr --session roblox`. Déjala abierta. Desde otra terminal, en la raíz de tu juego, ejecuta el diagnóstico.

```powershell
.\Roblox.cmd tournament doctor --session roblox
.\Roblox.cmd team quota --json
```

El diagnóstico enumera programas, cupos declarados, privacidad, plan y capacidad del equipo. Con `--session` consulta el inventario de Herdr. El diagnóstico no inicia turnos. Tampoco consulta facturas ni autentica a los cuatro clientes. Comprueba en tu cuenta que tienes margen para cada creación y revisión que autorices.

| Agente | Ejecutable | Cómo se valida el turno |
| --- | --- | --- |
| `claude` | `claude` | Sesión de Claude Code de primera parte, sin claves externas y con cuota declarada. |
| `codex` | `codex` | Sesión de ChatGPT comprobada por la CLI y cuota declarada. |
| `antigravity` | `agy` | Ejecutable y declaración local. Comprueba la cuenta y los límites antes de la sesión. |
| `opencode` | `opencode` | Versión de CLI reconocida, modelo explícito de Go y declaración local. Verifica en la cuenta que el modelo está incluido. |

En [OpenCode Go](https://opencode.ai/docs/console/go/) desactiva **Use balance** y elige un identificador que empiece por `opencode-go/`. El adaptador usa `--model` en la versión 1 y `mini --standalone --model` en la 2. Un modelo omitido impide asignar turnos a OpenCode. Un modelo de otro proveedor invalida la orden.

## Autorizar únicamente lo incluido

Tras comprobar los cuatro cupos, puedes declararlos juntos. Quita de la lista cualquier cliente que no hayas comprobado. Ajusta los minutos al tiempo durante el que sigue siendo válida tu comprobación.

```powershell
foreach ($agente in 'claude','antigravity','codex','opencode') {
    .\Roblox.cmd team quota --agent $agente --state included --minutes 60
}
```

La declaración es local y caduca tras un máximo de 1,440 minutos. No se renueva sola. Para retirar el permiso usa, por ejemplo, `.\Roblox.cmd team quota --agent claude --state unknown`. Si el cliente ya está ocupado, revisa también su ventana. Retirar el permiso no cancela una solicitud que ya comenzó.

El presupuesto adicional que autoriza el harness siempre es cero. `--included --no-overage` confirma tu revisión de las cuentas para los turnos de esta ejecución. Un turno usa tu suscripción. El harness bloquea variables conocidas de facturación externa, comprueba los límites disponibles y limpia variables de proveedor del nuevo espacio. No controla las preferencias internas de las cuentas, los perfiles del shell ni los cargos de terceros. Si hay dudas, usa `--private` para crear solo variantes locales.

## Modo autónomo

En este ejemplo A trabaja con Claude Code, B con Antigravity, C con Codex y D con OpenCode Go. E y F vuelven a usar los dos primeros en carpetas nuevas. Cambia el orden de `--agents` para decidir la prioridad. Con cuatro plazas cada herramienta recibe una creación antes de aplicar posibles relevos.

```powershell
$modeloGo = Read-Host "ID incluido completo de OpenCode Go (opencode-go/...)"
.\Roblox.cmd --power auto tournament run cocina25 `
  --orchestrator herdr --session roblox `
  --agents claude,antigravity,codex,opencode --opencode-model $modeloGo `
  --design examples/venues/restaurant.json --count 6 --autonomous `
  --brief "Atiende pedidos con un equipo y recupera la ronda al fallar" `
  --accept "Cada mesa se cobra una sola vez" `
  --auto-rotate --cross-review --auto-collect --auto-merge --auto-fix `
  --included --no-overage --no-extra-cost --wait 90000 --fallback
```

El límite de espera de este ejemplo son 25 horas. Las entregas pueden llegar antes. Con `--cross-review` se permite una revisión adicional por entrega válida, hasta seis revisiones. Omite esa opción para ahorrar cuota. Los turnos nuevos dependen de una declaración vigente, incluso durante una sesión larga.

**Qué recibe cada IA.** El diseño de `--design` se usa para la compilación local. Por defecto el agente solo recibe el objetivo de `--brief`, los criterios de `--accept`, un enfoque y el contrato de entrega. Puedes cambiar la receta por `--design PROMPT-MAESTRO.md`. Si revisaste el archivo completo y permites compartirlo con los autores, añade `--share-design` y conserva `--brief`. Se admiten hasta 256 KiB de documento público. Un [documento largo con un bloque de diseño](tournament24.md) se conserva para el flujo local. El envío del documento se bloquea si rebasa ese tamaño.

**Privacidad y permisos.** Sin objetivo público o con `--private` no se envían órdenes. La política confidencial se vuelve a consultar mientras se espera. Los términos y rutas protegidos impiden usar agentes interactivos. Cada espacio recibe un directorio temporal distinto con permisos del usuario. La separación de carpetas no es una barrera de permisos del sistema operativo. No uses un perfil con secretos de producción. El coordinador no acepta automáticamente diálogos de confianza, acceso o cobro. Una sesión bloqueada puede necesitar tu atención.

## Máxima diversidad

En seis plazas se reservan las cuatro primeras para tus CLI, E para PromptBlox y F para RoPilot. Prepara sus MCP en los perfiles que van a ejecutarse en las carpetas temporales. Comprueba que las integraciones tienen acceso a la carpeta asignada y que el plan cubre una propuesta. El harness no instala complementos en tus perfiles.

```powershell
.\Roblox.cmd --power auto tournament run feria25 `
  --orchestrator herdr --agents claude,antigravity,codex,opencode `
  --opencode-model $modeloGo --count 6 --diversity `
  --design examples/venues/restaurant.json --brief "Organiza el servicio de una feria" `
  --promptblox-allowance --actions 3 --auto-rotate --cross-review `
  --included --no-overage --no-extra-cost --wait 3600 --fallback
```

- **PromptBlox** requiere `--promptblox-allowance` y un cliente Codex o Claude Code con su MCP. Úsalo solo para un juego incluido y autorizado. Evita la generación en lote. El cliente debe poder descargar el XML al directorio de entrega.
- **RoPilot** requiere Codex, su MCP y una reserva de Actions incluida en el [presupuesto local](ropilot.md). El número 3 es un ejemplo de máximo por encargo. Sustitúyelo por el límite que hayas comprobado. No se usan Credits. Una reserva incierta se conserva para conciliación.
- **Rebirth** es opcional. Sustituye, por ejemplo, `--actions 3` por `--author f=rebirth`, prepara la plaza con [la guía de Studio](studio24.md) e inicia tú la solicitud desde su plugin. No se automatiza el acceso a la cuenta ni el envío al plugin.
- Para una plaza Herdr no abras otro puente `tournament-mcp`. Los [puentes de la versión 24](connect24.md) siguen disponibles en los torneos sin Herdr.

Los MCP de terceros los opera la CLI configurada. El recibo comprueba la entrega en la carpeta, sin certificar que un proveedor concreto creó el juego ni cuánto consumió. La procedencia y las licencias quedan pendientes de revisión.

## Supervisar y recuperar

```powershell
$r = .\Roblox.cmd tournament status cocina25 | ConvertFrom-Json
$r | Select-Object phase, waiting, donor_count, local_count, review_count
$r.jobs
```

| Si necesitas… | Haz esto |
| --- | --- |
| Limitar el paralelismo | Usa `--workers 2` como máximo. El coordinador vuelve a medir CPU, RAM y disco antes de las tandas y respeta el perfil de energía. No abre dos turnos simultáneos del mismo cliente en el torneo. |
| Volver de inmediato | Añade `--wait 0` sin `--fallback`. Vuelve con `resume` o `watch` para recoger y despachar la siguiente tanda. |
| Continuar tras un corte | Ejecuta `.\Roblox.cmd tournament resume cocina25 --included --no-overage --wait 90000 --fallback` solo si mantienes los cupos confirmados. Sin las dos confirmaciones puede recoger entregas, pero no lanzar nuevos turnos. |
| Recoger y terminar con lo disponible | Usa `.\Roblox.cmd tournament resume cocina25 --collect --fallback`. Las respuestas tardías se descartan. No cancela las operaciones ya abiertas por terceros. |
| Recrear una sesión larga | Mantén el mismo usuario, equipo, temporales y sesión Herdr. Con `--wait` puedes esperar hasta siete días. Tras reiniciar el equipo, comprueba primero los paneles y los archivos. |
| Comprobar la final | Ejecuta `.\Roblox.cmd tournament audit cocina25` y abre `$r.result.summary` después de actualizar el estado. |

La ejecución inicial autorizada con Herdr y recogida automática espera por defecto 24 horas. `--fallback` cierra las plazas pendientes al alcanzar el límite. Una entrega nunca se acredita por observar que el panel está inactivo. El estado se guarda antes de enviar. Si se corta la conexión en ese momento, se espera el recibo original y se evita repetir el envío.

`--auto-rotate` habilita a otro cliente autorizado cuando el primero no cumple los controles previos o avisa explícitamente que se quedó sin cuota antes de empezar. Una negativa por cuota excluye a ese cliente del resto de la ronda. No se cambia de cuenta. Una entrega inválida, un error después del envío o una ventana bloqueada no justifican una segunda generación. Las reservas de servicios externos no se repiten.

## Qué se compara y se entrega

Cada turno tiene su propia carpeta `rbx25-<ticket>` en el temporal del sistema. El agente lee `task.md`, escribe `entrega/Juego.rbxlx` o scripts del proyecto Rojo y termina con un recibo `DONE` vinculado al turno. La entrega aceptada queda guardada bajo `.agent-team/tournaments/ID`. Conserva los temporales mientras haya trabajos abiertos. Revisa las carpetas y paneles restantes al cerrar la ronda.

El coordinador rechaza scripts ilegibles, archivos enlazados, duplicados y recibos de otra sesión. No ejecuta scripts externos. Para la revisión cruzada, un cliente distinto recibe únicamente las métricas estáticas y el objetivo público. Su respuesta es un JSON de preferencias restringidas. La revisión puede cambiar qué módulo local se selecciona. No edita el original ni recibe sus scripts.

| Componente | Preferencia admitida |
| --- | --- |
| Mapa | `compact` o `spacious` |
| Mecánicas | `streak`, `rescue`, `relay`, `pulse`, `rhythm` o `reserve` |
| Interfaz | `contrast`, `compact` o `touch` |
| Cámara, iluminación e interacción | Campo visual de 50 a 95 grados, contraste de −0.25 a 0.25 y transparencia de 0 a 1 |
| Botones, señales y audio | Grosor de 1 a 6, escala de 0.1 a 0.8 y agudos de −12 a 0 dB |

La carpeta opcional `ReplicatedStorage/SDD25Behavior` permite declarar estos valores con `StringValue` o `NumberValue`. Se conservan las observaciones estructurales, las preferencias de la entrega y la revisión por separado. Tiene prioridad el contrato local revisado, seguido de la revisión por otro agente, las preferencias declaradas y finalmente las mediciones. El integrador respeta las evaluaciones humanas registradas. Si un cambio falla, `--auto-fix` conserva la última combinación válida. Una mecánica externa sin equivalente necesita desarrollo.

Los PNG opcionales `desktop.png` y `mobile.png` se comparan por dispositivo y resolución con una muestra de 64 por 64 puntos. El porcentaje de diferencia visual no indica calidad artística. Los recuentos de modelos, piezas, mallas o botones pequeños pueden omitir elementos creados solo durante la partida. Las capturas ausentes se marcan como tales.

Para comprobar el juego en un equipo preparado, añade `--studio-qa` a la orden que terminará el torneo, o ejecuta después `.\Roblox.cmd tournament resume cocina25 --studio-qa`. Esto autoriza abrir las copias locales y realizar dos tandas de Play con la misma cámara. Revisa antes la [configuración de Studio](visual24.md). Puede abrir hasta siete ventanas. El resultado con ambas vistas se marca `captured`. Si la sesión se corta, inspecciona Studio antes de iniciar una nueva [comparación visual](visual24.md). Los JPEG se conservan para inspección sin puntaje de píxeles.

`result.summary` muestra las decisiones, `result.report` contiene las evidencias, `result.export` apunta al juego final y `result.bundle` a las variantes locales y su mezcla. Las entregas externas se mantienen aparte en cuarentena. Ningún paso publica la experiencia, concede derechos ni demuestra que jugadores reales la encontraron divertida.
