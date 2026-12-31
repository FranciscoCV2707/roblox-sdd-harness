# Modelos 3D y revisión del diseño en la versión 32

Elige el flujo según el recurso. Usa piezas originales para un prototipo jugable, un kit para mallas que ya puedes utilizar o una lista de solicitudes si falta arte. Las tres rutas caben en el mismo proyecto. En Linux y macOS sustituye `.\Roblox.cmd` por `python3 harness.py`.

## 1. Antes de pedir el plan

```powershell
.\Roblox.cmd game models --query "mesa"
.\Roblox.cmd game models --query "street light" --style realista
.\Roblox.cmd game points --groups
```

Estos comandos trabajan localmente. La búsqueda reconoce nombres comunes en español y usa términos en inglés para el índice. Devuelve hasta tres candidatos del [índice de Mint](../tools/rbx/LICENSE-mint32.txt), con triángulos, estilo, dimensiones aproximadas en studs y, cuando existe, un enlace de foto en `references`. Abrir esos enlaces en el navegador contacta al proveedor. El índice contiene 1,994 entradas, sin archivos de malla ni permisos concedidos al juego.

Con `--auto-coverage`, una selección vacía se detiene antes de reservar el primer turno. Consulta los 108 grupos y elige los rangos con `--points`. Para una mecánica nueva puedes prescindir de la matriz y describirla en el diseño.

> Mecánica central: lanzar la caña y recuperar un pez cuando la tensión esté en la zona verde.

Usa una línea por acción central. El control local busca criterios correspondientes a los fragmentos originales. Puede detectar que el plan solo especifica el HUD de pesca, por ejemplo. Si falla, copia `proposal.json`, corrige los criterios y usa `game revise` para evitar reenviar todo. Si no consigue identificar la acción, deja una advertencia. La coincidencia de palabras es orientativa. Comprueba el resultado en una partida real.

## 2. Crear con Herdr

Sigue [la configuración de los cuatro clientes](../README.md#usar-las-cuatro-ia). Al comando de creación puedes añadir `--kit kit` si ya dispones de un [kit revisado](kit32.md). Para trabajar solo con piezas originales indícalo en el diseño. El planificador puede devolver una solicitud como esta.

```json
{
  "models_wanted": [
    {"id":"Mesa","search":"table","size":[6,3,4],"at":[10,0,4]},
    {"id":"Caja","search":"crate","size":[2,2,2]}
  ]
}
```

El primer bloque concentra hasta 64 solicitudes únicas. Usa un alias ASCII que empiece con letra, de hasta 40 caracteres, con números o guion bajo. `search` admite de una a seis palabras. `size` expresa el tamaño aproximado en studs. Con `at`, el objeto se apoya sobre el punto indicado. El harness añade una maqueta desmontable si queda presupuesto. Sin `at`, el objeto se reserva para clonarlo en ejecución. Pide un criterio manual de Studio sobre modelos, texturas, posición y créditos. Si el kit requiere atribución, comprueba también que se pueda leer la pantalla de créditos.

Los agentes reciben el contrato, los alias y las dimensiones aplicables. Los documentos de procedencia y los enlaces quedan en el proyecto local. Herdr favorece a Claude Code para planificar, Codex para código o revisión independiente, Antigravity para lo visual y OpenCode Go para pruebas y recursos cuando hay un modelo incluido configurado. La disponibilidad, la cuota y la separación entre autor y revisor deciden el reparto real. Una misma tarea se asigna una vez por intento.

El registro de [152 guías](game31.md) continúa siendo local. El presupuesto inicial es de 300 tokens estimados por rol. Si necesitas reglas y comprobaciones más detalladas, añade `--guide-budget 1200` al crear. El autor recibe contenido aplicable dentro del límite y la revisión sigue compacta. Los valores numéricos de las guías sirven de ejemplos para probar el contrato aprobado. Los fragmentos externos mantienen el filtro del documento completo. El número de tokens del encargo completo también depende del plan, el código y los criterios. Comprueba estimaciones, turnos reservados y pendientes en `game status`.

## 3. Preparar el lote una sola vez

Cuando el proyecto ya tenga plan, consulta la lista antes de aprobar. En este ejemplo se usa el ID `mi-juego`.

```powershell
.\Roblox.cmd game models mi-juego
.\Roblox.cmd game models mi-juego --prepare
```

La consulta conserva el orden de candidatos del plan. `--prepare` permite descargar de Mint el primer candidato de cada objeto si falta en la caché, previa comprobación de metadatos. La herramienta reutiliza copias locales y verifica el GLB, sus dimensiones, su huella y el registro. Se comunica el identificador del recurso al proveedor. El diseño se queda local durante esta operación. Para trabajar exclusivamente con copias locales configura `$env:RBX_ASSETS_OFFLINE='1'`. Las restricciones de privacidad se mantienen. Si falla la conexión se evita repetirla para cada objeto de ese lote.

Si prefieres preparar solo algunos objetos, usa por ejemplo `--prepare --pick Mesa=2 --pick Caja=1` cuando existan esas opciones. Repite la misma selección en `--studio`. Un alias no se sobrescribe con otra malla. Revisa `batch.ready`, `batch.pending`, `batch.reasons` y los objetos que quedaron sin candidato en `inventory.pending`. También puedes [registrar modelos propios o con licencia](../.claude/skills/modelos-3d-con-permiso/SKILL.md) y preparar un kit manual. La búsqueda complementaria en Sketchfab es opcional.

**Intervención del titular.** Revisa procedencia y derechos, abre `IMPORTAR.md` en la ruta `batch.batch` y prueba el lote en Studio sin subir archivos. Para los IDs definitivos usa recursos autorizados que controle el propietario del juego. Tú decides si se suben recursos a Roblox. Guarda el grupo con sus alias como XML local. El harness no compra, publica ni concede permisos de uso.

## 4. Sustituir maquetas y aprobar

```powershell
$resultado = .\Roblox.cmd game models mi-juego --studio .agent-team/modelos32/studio.rbxmx | ConvertFrom-Json
.\Roblox.cmd game preview galeria --kit $resultado.kit
.\Roblox.cmd game revise mi-juego --file .agent-team/games/mi-juego/game.plan.json --kit $resultado.kit
.\Roblox.cmd game status mi-juego
```

Si tienes que editar el plan, usa una copia y pásala a `--file`. Evita modificar el contrato guardado. El kit de una revisión reemplaza al anterior, por lo que debe incluir los alias que sigan en uso. Una colocación explícita de `kitstage` tiene prioridad. Las demás se calculan con escala uniforme según el lado mayor. Fuera del rango 0.25 a 4, define una colocación adecuada. El reemplazo solo retira maquetas automáticas intactas. Si modificaste alguna, decide en la copia qué modelo conservar.

El nuevo contrato requiere revisar y aprobar otra huella. Se conservan los turnos consumidos. Pueden conservarse tareas de lógica puras independientes con contrato idéntico. Se vuelven a comprobar el código afectado, la compilación y las evidencias. Una malla pendiente permite probar el prototipo y bloquea la entrega verificada. Comprueba en Studio todas las mallas, texturas y permisos de acceso desde el juego. La ficha y el XML ayudan a detectar cambios, pero no prueban la titularidad ni autentican el contenido servido por un ID remoto.

## Límites de escena

| Perfil | Modelos originales | Piezas por modelo | Piezas totales | Aviso de triángulos del kit estático |
|---|---:|---:|---:|---:|
| mobile | 12 | 32 | 128 | 50,000 |
| standard | 24 | 48 | 512 | 100,000 |
| full | 40 | 64 | 1,200 | 250,000 |

`--model-profile auto` elige mobile si detecta dispositivos móviles en la idea o si el perfil de ejecución tiene un único trabajador. En los demás casos usa standard. Elige full explícitamente para escenas grandes. A partir de 1,001 piezas originales aparece un aviso. Mide el coste de los clones activos y el tiempo de cuadro en un teléfono real.

Las piezas admiten `block`, `ball`, `cylinder` y `wedge`. Para un tejado usa dos cuñas con el borde alto hacia el centro. Ese borde está en +Z local. Gira la segunda 180 grados sobre Y. La vista previa, el GLB y el script Luau parten de las mismas medidas. Puedes añadir `--blender` si tienes Blender local. Una buena coincidencia de siluetas solo mide forma y no otorga permisos.
