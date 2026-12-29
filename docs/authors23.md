# Tres a seis versiones de un mismo juego

`authors` reparte un objetivo y pruebas de aceptación comunes. Cada plaza recibe un enfoque propio y empieza con un lugar vacío. El mapa, los scripts y las otras respuestas se conservan fuera del encargo. Para partir de un diseño y generar alternativas automáticamente en el equipo también está [variants](variantes.md).

## Primera ronda con tres lugares locales

En la raíz del proyecto, con Lune disponible, reserva tres plazas. Cambia `--count` a 4, 5 o 6 para ampliarlas. Usa un resumen sin secretos, datos personales, enlaces ni código. La consola puede guardar el historial.

```sh
python harness.py authors plan faro --count 3 --private --brief "Rescata a la tripulación antes de que suba el agua" --accept "Dos jugadores pueden terminar y reiniciar" --accept "Se entiende el objetivo en móvil"
python harness.py authors task faro a
python harness.py authors task faro b
python harness.py authors task faro c
```

`--private` o `RBX_CONFIDENTIAL=1` eligen entregas manuales y bloquean los envíos y las exportaciones. Trabaja localmente en tres archivos separados. `task` muestra texto de diseño en tu terminal y `status` solo muestra huellas y estado. Ninguno genera un juego. Aplica la [política de privacidad](privacidad19.md) y conserva la carpeta local `.agent-team/authors/faro/` fuera del control de versiones.

Guarda cada lugar como XML `.rbxlx` con sus scripts y nombres de instancia inequívocos. Usa rutas absolutas para copias fuera del proyecto. Desconecta plugins y sincronización, y evita pulsar Jugar con scripts pendientes de revisión.

```sh
python harness.py authors receive faro a --place A.rbxlx
python harness.py authors receive faro b --place B.rbxlx
python harness.py authors receive faro c --place C.rbxlx
python harness.py authors status faro
```

`receive` comprueba formato, posibles secretos y rutas. Lune deserializa el lugar y compila sus scripts sin ejecutarlos. El coordinador rechaza copias con el mismo inventario de estructura y código, aunque cambien identificadores XML. Esta comprobación no garantiza autoría independiente, seguridad, jugabilidad ni derechos.

**Revisa la base antes de usarla.** Inspecciona el XML indicado por `quarantine`, los scripts de servidor, eventos remotos, guardado y assets. Elige la implementación que quieras conservar como punto de partida. Si eliges B, sustituye `HUELLA_B` por el SHA-256 revisado de `jobs.b.result.sha256`.

```sh
python harness.py authors collect faro --as faro-prueba --base b --base-sha256 HUELLA_B
python harness.py variants compare faro-prueba
python harness.py variants licenses faro-prueba a --init
```

`collect` requiere todas las plazas. Sin `--base` usa A. Si eliges otra, intercambia esa plaza con A únicamente en el ensayo. En el ejemplo, A del comparador procede de B de la ronda y B del comparador procede de A. Consulta `source_slot` para seguir la procedencia original. Comprueba de nuevo las huellas y entrega los XML a `variants generate` con `--private --no-extra-cost`. Admite `--contract Contrato.json` para definir los componentes a comparar. El ensayo guarda el origen de cada plaza y las revisiones pendientes. La ficha `author/input` incluye el núcleo del autor de la base aun si eliges las piezas de otros autores. Las entregas manuales tienen procedencia declarada. Una devolución directa del cliente queda como `native`. Conserva los permisos de uso, plan, versión del modelo, recibos y cambios propios. Sigue la [guía de licencias y pruebas](variantes19.md) antes de fusionar o publicar.

## Autores opcionales con cuota ya incluida

Reserva otra ronda solo si el resumen puede compartirse. El orden predeterminado para seis plazas es A Codex, B Claude Code, C OpenCode Go, D PromptBlox, E RoPilot y F Rebirth. Con tres se usan A, B y C. Puedes repetir `--author` y cambiar cualquier plaza, por ejemplo `--author a=manual --author c=codex`. Usa una sesión nueva y vacía para cada trabajo, incluso al repetir cliente.

```sh
python harness.py authors plan costa --count 6 --brief "Rescata a la tripulación antes de que suba el agua" --accept "Dos jugadores pueden terminar y reiniciar"
python harness.py authors run costa a
python harness.py authors export costa d --to ../costa-d
```

Sin `--execute`, `run` y `export` solo muestran una previsión. No comprueban disponibilidad ni reservan cuota. Si ignoras el saldo o los límites, usa la ruta privada. Desactiva cobros adicionales, recargas y proveedores alternativos antes de declarar cuota incluida. El harness bloquea variables conocidas de API y un presupuesto global excedido. Una declaración manual no limita la facturación de un proveedor.

### Codex y Claude Code

Solo después de comprobar cada suscripción, declara su disponibilidad temporal y autoriza el turno concreto. Si tu proyecto requiere un plan aprobado y aplicado, compruébalo con `plan check`.

```sh
python harness.py team quota --agent codex --state included --minutes 30
python harness.py team quota --agent claude --state included --minutes 30
python harness.py authors run costa a --execute --included
python harness.py authors run costa b --execute --included
```

Cada turno usa el [cliente nativo](integraciones.md) ya instalado, en un directorio temporal, sin herramientas del proyecto. Pide el XML completo como respuesta, valida y guarda la devolución directamente en cuarentena. Es práctico para prototipos pequeños. Un resultado truncado o incierto requiere revisar el consumo antes de abrir otra ronda. No hay reintentos automáticos. Para una sesión manual, elige `authors export` en lugar de `run` antes de reservar esa plaza.

### Clientes manuales y plugins

`export` escribe únicamente `encargo.txt` y `cliente.json` en un directorio nuevo fuera del proyecto. Las listas de argumentos en el JSON son instrucciones para revisar. El harness no instala paquetes, modifica perfiles, inicia estos clientes ni les envía el texto. Usa un perfil separado sin otras cuentas, herramientas, repositorios o permisos de Studio y comparte solo el texto revisado. Una carpeta distinta por sí sola no restringe el acceso de una aplicación al equipo.

| Plaza | Requisito antes de exportar |
| --- | --- |
| C | Comprueba [OpenCode Go](https://opencode.ai/docs/console/go/), desactiva **Use balance** y sustituye `MODELO` por un modelo incluido en tu cuenta. |
| D | Confirma la cuota de tu cliente y la de PromptBlox. Elige `--client codex` o `--client claude`. Se verifica el Node.js de PATH mediante `node --version`, con mínimo 20.3.0. |
| E | Configura un límite incluido de [RoPilot](ropilot.md). Elige una sola unidad, con `--actions` o `--credits`. |
| F | Configura un límite incluido de [Rebirth](rebirth.md). Una exportación reserva una instrucción manual. |

```sh
python harness.py team quota --agent opencode --state included --minutes 30
python harness.py authors export costa c --to ../costa-c --model opencode-go/MODELO --execute --included
python harness.py authors export costa d --to ../costa-d --client codex --allowance --execute --included
python harness.py authors export costa e --to ../costa-e --actions 1 --execute --included
python harness.py authors export costa f --to ../costa-f --execute --included
```

Para D, revisa las guías de PromptBlox para [Codex](https://promptblox.ai/roblox-mcp/codex) o [Claude Code](https://promptblox.ai/roblox-mcp/claude-code). La conexión es opcional. El instalador indicado en `connect` descarga software y cambia la configuración de usuario. Úsalo únicamente en un perfil desechable y conserva la selección de un solo cliente. Verifica el paquete y los permisos antes de autorizar la conexión. PromptBlox puede guardar el proyecto y consumir su propia cuota. Descarga el XML sin publicar en Roblox. Al terminar, retira la configuración con `disconnect` y revoca el acceso en PromptBlox Connect. `RBX_PROMPTBLOX_OFFLINE=1` bloquea esta exportación.

En E y F, usa el plugin manualmente sobre un lugar nuevo y aislado. Los ejemplos suponen saldo suficiente. Concilia cada reserva con su identificador `request` y el consumo real, incluso si cancelas. Repite `authors receive costa c --place C.rbxlx` cambiando plaza y archivo para cada entrega manual. Los campos `sent` y `billing` describen la operación actual. Consulta `jobs` para ver las reservas, entregas y tokens que sí informó el cliente. `external_usage=unverified` indica que el harness desconoce el consumo real de la cuenta.

## Segunda ronda por componente

Cuando las demás plazas ya tengan resultado, abre otra ronda con un objetivo acotado. Conserva los demás XML y el historial original. Solo se comparte el resumen, el enfoque y la nueva meta de la plaza reabierta.

```sh
python harness.py authors retry faro b --as faro-dos --component mapa --goal "Acorta el trayecto de vuelta al muelle"
python harness.py authors task faro-dos b
python harness.py authors receive faro-dos b --place B2.rbxlx
python harness.py authors collect faro-dos --as faro-prueba-dos --base b --base-sha256 HUELLA_B2
```

Usa la huella nueva de B2. Entrega un lugar completo y comprueba también las diferencias fuera del componente. Para cambiar de autor en una ronda pública puedes usar `--author manual`. Las reservas y las revisiones previas nunca autorizan un turno nuevo.
