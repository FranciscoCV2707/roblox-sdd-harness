# Crear un juego con Herdr

Usa `game` para implementar las reglas de tu documento con programas Luau. Cada ID tiene su diseño, su historial Git privado y su proyecto Rojo independientes del proyecto anfitrión. El flujo admite mecánicas que no existen en las recetas del torneo. La calidad depende del diseño, del código que produzcan los clientes y de las pruebas disponibles.

Consulta también la [guía de la versión 28](game28.md) para reanudar, limitar turnos y comprobar interacciones en Studio.

## Inicio

Necesitas Python 3.10+, Git, las herramientas de `setup` y dos o más clientes elegibles para separar autor y revisor. En Windows usa los ejecutables nativos `herdr.exe`, `claude.exe`, `codex.exe`, `agy.exe` y `opencode.exe` instalados fuera del proyecto. En Linux y macOS cambia `.\Roblox.cmd` por `python3 harness.py`. Comprueba las versiones y los perfiles antes de iniciar una sesión larga.

Guarda el documento de diseño como `idea.md` en la raíz. Puedes hacer un primer inventario totalmente local con otro ID.

```powershell
.\Roblox.cmd setup
.\Roblox.cmd game create lectura --design idea.md --no-extra-cost
.\Roblox.cmd game status lectura
Start-Process .agent-team\games\lectura\Resumen.html
```

Para usar tus cuentas, abre cada cliente, resuelve los diálogos de inicio de sesión y comprueba la cuota incluida. Desactiva recargas, excedentes y **Use balance** en Go. Desconecta claves, servicios por consumo y extensiones que puedan generar cargos. El harness no compra saldo, no llama directamente a una API de pago ni puede controlar la facturación externa. Deja sin declarar toda cuenta que no puedas verificar.

En una primera terminal ejecuta `herdr --session roblox` y déjala abierta. En una segunda terminal usa el diagnóstico compartido de Herdr. El comando `game` genera su propio contrato.

```powershell
.\Roblox.cmd game doctor --session roblox
.\Roblox.cmd team quota --json
```

Solo si verificaste las cuatro cuentas, declara su disponibilidad y autoriza la planificación. Aceptar un turno permite compartir con los clientes el texto de diseño correspondiente y los contratos de trabajo. Para un documento privado consulta la [política de privacidad](privacidad19.md). El filtro de secretos, enlaces y términos protegidos puede detener el envío.

```powershell
foreach ($a in 'claude','codex','antigravity','opencode') {
    .\Roblox.cmd team quota --agent $a --state included --minutes 60
}
$go = Read-Host "Modelo incluido de Go con prefijo opencode-go/"
.\Roblox.cmd --power auto game create mi-juego --design idea.md `
  --orchestrator herdr --session roblox --agents claude,codex,antigravity,opencode `
  --opencode-model $go --rounds 2 --workers 4 --autonomous `
  --included --no-overage --no-extra-cost
Start-Process .agent-team\games\mi-juego\Resumen.html
```

- `--included` y `--no-overage` confirman el uso de la cuota para **esa ejecución**. El límite adicional es siempre cero. Una declaración de cuota dura entre 1 y 1440 minutos. Para retirarla usa `team quota --agent codex --state unknown`.
- Elige los clientes al crear el ID. OpenCode necesita `--opencode-model opencode-go/…` explícito. Se comprueban las sesiones compatibles de Claude y Codex. Antigravity y Go dependen de tu comprobación de cuenta. Un modelo de otro proveedor se rechaza.
- La capacidad se ajusta a CPU, RAM, disco, perfil y `--workers`. Se distribuyen los turnos entre clientes disponibles, favoreciendo a quienes han recibido menos encargos. La selección usa la vigencia del cupo. No estima el saldo en tokens de una suscripción.
- `--autonomous` concede hasta 3600 segundos de espera a Herdr por ejecución. `--wait 86400` permite esperar hasta un día. `--poll` hace una pasada sin espera. Una sesión abierta no renueva una cuota.
- `--rounds` admite de 0 a 10 correcciones por tarea, dos por defecto. Una idea breve consume, como mínimo, un turno para el plan y dos por tarea para autor y revisor. Los documentos largos, las correcciones y las consultas del cliente pueden consumir más cuota.
- Las respuestas pendientes se recogen al reanudar con los permisos vigentes. Un envío incierto conserva su recibo y no se reenvía automáticamente. Un rechazo explícito por falta de cuota antes de empezar permite usar otro cliente. Para volver a usar el mismo se requiere renovar la declaración tras verificar la cuenta.
- Los encargos usan carpetas temporales separadas. No constituyen una barrera de seguridad del sistema operativo. Conserva los temporales mientras haya turnos abiertos y revisa después los datos privados de las carpetas `rbx27-…` y de `.agent-team/games`.

## Corregir el plan

El original y su SHA-256 se guardan antes del primer envío. Se admite texto UTF-8 local sin enlaces simbólicos, hasta 16 MiB, o `--query "mi idea"`. Incorpora al documento el contenido relevante de los anexos. El lector no sigue vínculos ni interpreta por sí solo archivos PDF, ZIP o imágenes.

`inventory.json` identifica cada línea no vacía y divide las muy largas cada 800 caracteres. Si hay varios bloques de hasta 24 000 caracteres, se coordinan mediante resúmenes y una arquitectura común. Los planificadores de cada bloque reciben los fragmentos originales. Los resúmenes coordinan nombres y dependencias. Los criterios deben referir todos los fragmentos, incluidos los del final del documento.

Revisa `Resumen.html`, `game.plan.json`, `feature_list.json`, `specs/` y `UI.html` si existe. Comprueba todos los verbos y restricciones de cada línea. Una referencia indica trazabilidad. La revisión de IA tampoco garantiza que haya entendido tu intención.

```powershell
Copy-Item .agent-team\games\mi-juego\game.plan.json plan-revisado.json
notepad plan-revisado.json
.\Roblox.cmd game revise mi-juego --file plan-revisado.json
```

Si falló la validación inicial, parte de `proposal.json` cuando exista. Corrige lo indicado en `notices`. Expresa las decisiones acordadas en el contrato y deja `questions` vacío solo al resolverlas. La revisión crea una nueva huella. Antes de la entrega verificada, puedes cambiar el alcance con el mismo ID. El cambio requiere una nueva aprobación.

El esquema parte del [plan SDD](gameplan.md). Añade `assumptions` y `questions` como listas de textos, un `contract` por sistema para compartir la API, y `refs` en cada criterio. Las rutas son exclusivas. Debe haber entradas de servidor y de cliente, al menos un caso Studio y como máximo 500 tareas. Los módulos puros exportan funciones que reciben escalares y devuelven un escalar. Este fragmento ilustra dos criterios de una tarea.

```json
[
  {
    "accept": "La tirada cuatro entrega una mascota épica.",
    "test": "Ejecutar el límite superior de las tiradas épicas.",
    "refs": ["S00001"],
    "mode": "luau",
    "check": {"file":"src/shared/Egg.luau","function":"rarity","args":[4],"equals":"epic"}
  },
  {
    "accept": "La incubadora está fija al entrar en la sala.",
    "test": "Inspeccionar la propiedad Anchored al iniciar la partida.",
    "refs": ["S00001"],
    "mode": "studio",
    "probe": {"path":"Workspace/Incubadora","property":"Anchored","equals":true}
  }
]
```

Si el texto también exige equipar y renacer, ambas reglas necesitan sus propios casos. Las sondas solo observan el estado inicial en cliente. Para acciones complejas usa `mode: studio` sin `probe` y redacta el procedimiento manual. Se admiten hasta 64 sondas sobre objetos únicos bajo `Workspace`, `ReplicatedStorage` o `PlayerGui`.

## Aprobar y programar

Cuando el estado sea `approval_required`, copia la huella revisada. Para probar automáticamente con Studio añade `--studio-qa` a la aprobación únicamente si confías en la configuración de desarrollo y aceptas ejecutar el código generado. También puedes inspeccionarlo antes de la primera partida.

```powershell
$huella = Read-Host "Huella de 64 caracteres del plan revisado"
.\Roblox.cmd game approve mi-juego --digest $huella --included --no-overage --no-extra-cost
.\Roblox.cmd game audit mi-juego
```

La aprobación enlaza documento, plan, recursos, contexto de guías, configuración de agentes, interfaz y rondas. El coordinador genera especificaciones, abre las tareas con dependencias satisfechas y selecciona las guías locales relevantes para cada una. Los autores entregan un objeto JSON de rutas y código. El límite por turno es 1 MiB de entrada y 512 KiB de respuesta. Divide los sistemas grandes en módulos de hasta 64 KiB por fuente.

El harness rechaza rutas ajenas al contrato, colisiones de instancias, fuentes sin `--!strict` y capacidades reservadas. El filtro estático por sí solo no acredita que un programa sea seguro. Los módulos de reglas se cargan con un entorno Luau limitado, sin acceso a archivos, red ni módulos del host. Los demás scripts se analizan y compilan. Un revisor distinto comprueba el código, los criterios y los posibles requisitos omitidos en cada fragmento. Solo se construye el conjunto cuando todas las tareas superan la revisión.

Cada propuesta válida tiene una rama `tasks/…` en `.agent-team/games/mi-juego/history.git`. La rama `main` de ese Git local se crea al verificar todas las evidencias. El comando no hace push a GitHub ni modifica las ramas del repositorio anfitrión.

### Pantallas y recursos

El plan puede definir `interface` con `family`, `start` y `screens` personalizadas. El [taller móvil](ui26.md) compara tres diseños conservando sus acciones y navegación. Genera `src/client/GameUI.client.luau`. Los controladores conectan los eventos `Action`, `Navigate` y `Update` del ScreenGui `HarnessUI_<id>`. Con `interface` nulo el autor puede programar una interfaz propia. Esa opción no pasa por la comparación del taller.

Los autores pueden crear el mapa y los modelos en tiempo de ejecución. Para reutilizar recursos que ya tienes autorizados añade `--assets recursos.json` a `game create`. El archivo local relaciona alias con `kind` (`mesh`, `image`, `animation` o `audio`), `id` numérico de Roblox y `permission` con una descripción de la autorización. Los agentes reciben alias y tipo del manifiesto. El código final usa `ReplicatedStorage.Shared.Assets`. Verifica que el propietario de la experiencia pueda usar cada recurso. Este flujo deja fuera las descargas de canciones, la compra de modelos y la publicación de archivos.

## Studio y entrega

Con Studio MCP disponible en Windows o macOS, ejecuta el siguiente comando para probar el candidato. Usa una cuenta de desarrollo y una copia local sin permisos de producción. Para limitarte a probar el candidato ya construido omite `--included --no-overage`. Las correcciones que necesiten agentes quedarán pendientes.

```powershell
.\Roblox.cmd game resume mi-juego --studio-qa --included --no-overage --no-extra-cost
.\Roblox.cmd game audit mi-juego
```

El controlador comprueba la huella y el marcador de la copia antes de iniciar Play. Evalúa escritorio y teléfono emulado, señales de error en consola, capturas distintas, texto recortado y sondas declarativas. Una corrección conserva las demás tareas y exige repetir la compilación y las evidencias de Studio. Cambiar un contrato invalida también sus dependientes. Si hay dudas sobre la ventana o la captura, revisa Studio antes de reanudar. Linux puede generar el proyecto, pero necesita un entorno compatible para la prueba real.

| Estado | Qué hacer |
| --- | --- |
| `quota_required`, `waiting` o `blocked` | Consulta `waiting`. Comprueba la sesión, los permisos y los recibos antes de usar `game resume` con el mismo ID. |
| `questions` o `needs_revision` | Corrige el contrato y usa `game revise`. |
| `approval_required` | Revisa el documento, supuestos, interfaz y pruebas antes de aprobar. |
| `repair_limit` | Consulta `audit.json` y los intentos fallidos. Usa [la recuperación de v28](game28.md) con el mismo ID. |
| `studio_pending` | Abre la carpeta de `build`, revisa los scripts y usa `--studio-qa`. |
| `evidence_pending` | Juega cada caso manual y registra lo que observaste. |
| `verified` | Los criterios registrados tienen evidencia. Aún debes juzgar el juego, sus licencias y la publicación. |

Para un caso manual superado, usa el ID real del informe y la huella del lugar que probaste. No registres como éxito un comportamiento que no observaste.

```powershell
$sha = Read-Host "place_sha256 de Juego.rbxlx"
$nota = Read-Host "Qué hiciste y qué observaste durante la partida"
.\Roblox.cmd game attest mi-juego --case RBX-003-R1 --sha $sha --note $nota
```

`Resumen.html` y `audit.json` viven en `.agent-team/games/mi-juego/`. Las fuentes, `default.project.json`, `Juego.rbxlx` y las capturas están en la carpeta que indica `build`. Conserva ambas carpetas. `game audit` comprueba el estado guardado, el documento, el contrato, los archivos del candidato y las capturas acreditadas antes de generar el informe. La huella local detecta cambios accidentales y no es una firma de terceros. Publicar sigue siendo una decisión manual.
