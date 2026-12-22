# Modelos, consumo y caché de compilación

## Antes de lanzar el equipo

El modo predeterminado `subscription` se aplica al instalar y al actualizar.
Requiere Python 3.9 o posterior. Admite Claude Code y Codex. Antes de enviar
trabajo, comprueba la sesión del cliente, la declaración local de cuota y
la ausencia de variables conocidas de API o de proveedores alternativos.

Consulta la declaración local sin enviar preguntas ni cambiar las cuentas.

```bash
bash scripts/harness team quota
```

Solo el titular debe declarar cuota incluida. Comprueba antes que queda cuota
y que el consumo adicional y las recargas automáticas están desactivados en
cada cuenta. Revisa los ajustes del cliente y del proyecto por si seleccionan
otro proveedor. Consulta las guías de [Claude](https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans)
y [Codex](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan).
Si no puedes comprobarlo, deja la cuota sin verificar.

Ejemplos para declarar 60 minutos de vigencia o retirar la autorización de un cliente.

```bash
bash scripts/harness team quota claude included 60
bash scripts/harness team quota codex included 60
bash scripts/harness team quota claude exhausted
```

El plazo válido es de 1 a 1440 minutos. La declaración se comparte entre
proyectos del usuario en `~/.local/state/harness/subscriptions/`, por cliente.
Retírala antes de cambiar de cuenta. La orden no mide el saldo ni modifica
la facturación. Un cambio de plan, de sesión o de configuración durante el
plazo puede invalidar lo declarado. El límite efectivo depende del proveedor.
El control solo cubre los lanzamientos que gestiona este coordinador.

Si no hay un cliente elegible, el coordinador pausa el trabajo. Al recuperar
cuota, renueva la declaración y repite `team run` o `team specs --all`.
Un error de límite reconocido puede marcar el cliente como agotado. Comprueba
el estado de cualquier ronda incierta antes de reintentarla. La selección
automática solo cambia de cliente antes del envío y conserva la independencia
de la revisión. Un cliente fijado explícitamente se respeta.

**Modo externo opcional.** OpenCode, Antigravity, OmniRoute y OpenRouter
requieren `HARNESS_SPEND_POLICY=external` en la terminal del titular.
Puede generar cargos. Evita guardar esta excepción en el proyecto, el perfil
de la terminal o una sesión de trabajo. El coordinador nunca la activa al
agotar la cuota.

## Lectura automática de la cuota

Las ventanas de cuota miden el porcentaje disponible de un límite del
proveedor. La autorización local caduca por separado. Confirmar la cuota
incluida sigue siendo una decisión del titular.

**Codex.** Ejecuta `bash scripts/harness team quota refresh codex` una vez
para leer las ventanas de la sesión de ChatGPT mediante
[account/rateLimits/read](https://developers.openai.com/codex/app-server/).
El protocolo por entrada estándar no genera una respuesta de modelo. En las
admisiones posteriores se actualiza al pasar 90 segundos o alcanzar el reinicio.
Solo se usan los límites generales de Codex. El proveedor puede aplicar otros
límites específicos de cada modelo.

**Claude Code.** Las nuevas órdenes `team query` en suscripción capturan las
ventanas de `rate_limit_event` si están presentes. En una sesión interactiva
puedes enviar el JSON de la [barra de estado](https://code.claude.com/docs/en/statusline)
a `bash scripts/harness team quota import claude` por entrada estándar.
Añade la llamada en tu script de barra de estado, conservando su salida
habitual. Usa la ruta absoluta de la copia principal si trabajas en otra
carpeta. Si aún no hay una respuesta con `rate_limits`, espera al próximo
evento. La orden también acepta un único evento JSON de límite de Claude.

`team quota` muestra la última lectura válida de cada cliente. Se guardan
solo ventanas, tiempo y bloqueo en la carpeta privada del titular. No se
guardan los identificadores de cuenta ni el texto de la sesión. El porcentaje
puede estar redondeado. Una lectura de Codex con más de cinco minutos o de
Claude con más de una hora se considera caducada. Si el coordinador ya tiene
una lectura, un límite agotado o una lectura inválida impide usar ese cliente.
Sin una primera lectura, se conserva el flujo de declaración manual. Las
órdenes de cuota nunca activan excedentes, recargas ni reinicios de pago.

## Elegir el modelo antes de lanzar una ronda

Crea `docs/team-models.json` en la copia principal. Sustituye los nombres de
ejemplo por modelos disponibles en cada cuenta. Incluye solo los clientes
que usarás. Cada cliente debe definir los tres niveles.

```json
{
  "claude": {"light": "haiku", "standard": "sonnet", "complex": "opus"},
  "codex": {"light": "modelo-pequeno", "standard": "modelo-base", "complex": "modelo-grande"},
  "omniroute": {"light": "local/mini", "standard": "local/base", "complex": "local/grande"},
  "openrouter": {"light": "vendor/mini", "standard": "vendor/base", "complex": "vendor/grande"}
}
```

Sustituye `mi-tarea` por una entrada de `feature_list.json`. La vista previa
imprime modelo solicitado, nivel y motivo. Funciona sin red ni saldo.

```bash
bash scripts/harness team model mi-tarea implementer claude
bash scripts/harness team model mi-tarea reviewer codex
```

| Primera condición aplicable | Nivel |
|---|---|
| Perfil Full, revisor, corrección o relevo | complex |
| Ruta crítica declarada, o alcance desconocido con rutas críticas configuradas | complex |
| Prioridad P0 o P1, cinco archivos o más, o dos dependencias o más | complex |
| Un archivo, sin dependencias, en Lite o sin perfil | light |
| Resto | standard |

Activa `TEAM_MODEL_ROUTING=1` en `init.config.sh` para pasar `--model` a
Claude Code, Codex u OpenCode en Herdr. Una política incompleta o un cliente
incompatible, como `agy`, detiene el lanzamiento antes de reservar. Se mantiene
la comprobación de independencia del revisor y el cierre fresco. Las rutas
declaradas orientan la selección inicial. El control de cambios reales sigue
siendo obligatorio. Si se mide el turno, `route.tsv` conserva lo solicitado.
El proveedor puede resolver un alias a otro nombre. El informe muestra el
modelo devuelto o `unknown` cuando el cliente lo omite.

Para previsualizar la elección con el equipo aprobado y las sesiones locales,
usa `bash scripts/harness team model mi-tarea query auto`. Con Herdr y
`TEAM_MODEL_ROUTING` desactivado se usa el modelo predeterminado del cliente.

La selección considera las últimas 30 rondas cerradas de cada combinación de
rol, cliente, modelo solicitado y nivel. Con menos de tres muestras usa una
puntuación neutra. Después prioriza la proporción ajustada de éxitos
`(éxitos + 1) / (rondas + 2)`. Desempata por la mediana de tokens conocidos
de los éxitos, su duración, la carga y el orden del equipo. La implementación
cuenta como éxito al integrar. Un revisor puede cumplir su tarea rechazando
una entrega. Cada reserva aporta como máximo un resultado.

### Ajustar el nivel con resultados anteriores

Cada ronda registrada guarda su hora de inicio al lanzar el agente. El cierre
manual con `team integrate` y el automático con `team run` usan el mismo
veredicto para guardar un resultado por ronda en
`.agent-team/usage/<ronda>/outcome.tsv`. Un rechazo válido cuenta como
revisión completada y como intento fallido de implementación. Consultar
`team status` mantiene intacto el historial. El resultado sirve para elegir
modelo. La conciliación de costes requiere el recibo correspondiente.

Con `TEAM_MODEL_ROUTING=1` y `TEAM_ADAPTIVE_ROUTING=1`, el selector consulta
las últimas tres rondas cerradas del mismo cliente, rol, modelo solicitado
y nivel. Si al menos dos fallaron, sube un nivel dentro de los modelos
permitidos. Con menos de tres muestras conserva la política habitual. Full,
revisiones, rutas críticas y reintentos conservan el nivel complejo. Activarlo
puede aumentar el consumo. Comprueba la decisión con `team model` antes
de iniciar el turno.

## Consultar y medir

El registro de rondas se activa automáticamente en modo de suscripción.
En modo externo activa `TEAM_TRACK_USAGE=1` o configura un
[presupuesto con reserva](team-operations.md#tokens-y-coste).
Ejecutar `query` consume cuota y en modo externo puede generar un cargo. Requiere la política
de modelos incluso si la selección en Herdr está desactivada. Elige **una**
orden, desde la copia principal y con un texto que puedas compartir.

```bash
bash scripts/harness team query mi-tarea auto < pregunta.txt
bash scripts/harness team query mi-tarea claude < pregunta.txt
bash scripts/harness team query mi-tarea codex < pregunta.txt
```

Cada orden reserva una ronda de rol `query` y devuelve la respuesta por
pantalla. Claude y Codex se ejecutan en un directorio temporal sin los archivos
del proyecto. Las consultas HTTP envían un mensaje de usuario. Si falla la
respuesta, comprueba la reserva antes de repetir. Cada invocación es un nuevo
intento. Una consulta no aprueba una tarea ni sustituye la revisión del equipo.

| Cliente | Evidencia automática |
|---|---|
| [Claude Code](https://code.claude.com/docs/en/headless) | JSON de resultado. Suma entrada, creación y lectura de caché. Distingue el precio de lista de otros importes comunicados. |
| [Codex](https://developers.openai.com/codex/noninteractive) | JSONL de turnos completos. Los tokens de caché ya están en la entrada. El importe queda pendiente. |
| [OmniRoute](https://github.com/cheaper-inference/OmniRoute/wiki/API-Reference) | Comprueba el catálogo local y envía la consulta a `/v1/chat/completions`. Si llega `usage.cost`, queda como comunicado por el intermediario. |
| [OpenRouter](https://openrouter.ai/blog/tutorials/llm-cost-per-customer/) | Con `OPENROUTER_API_KEY`, lee `usage.cost` de la respuesta HTTPS directa e identifica el cargo por el ID de generación. Las tarifas externas de una clave propia requieren su propio justificante. |

En modo externo, sustituye el cliente explícito de `query` por `omniroute` o
`openrouter` para consultar esos servicios. Para OmniRoute proporciona `OMNIROUTE_API_KEY` mediante tu gestor de secretos
y ajusta el puerto local. La siguiente orden solo consulta el catálogo.

```bash
export HARNESS_OMNIROUTE_URL=http://127.0.0.1:20128/v1
HARNESS_SPEND_POLICY=external bash scripts/harness team omniroute
```

Solo se admite HTTP en 127.0.0.1, sin proxy ni redirecciones. El catálogo
filtra nombres incompatibles con la política. La presencia de un nombre no
garantiza que el servicio tenga un proveedor conectado. Comprueba también
dónde reenvía los datos la instancia local.

## Conciliar por proveedor

`bash scripts/harness team report` muestra el historial por tarea y rol y
añade subtotales por cliente, proveedor, modelo y tipo de importe. Solo
`billed` acredita un cargo. `list`, `reported` e importe desconocido mantienen
pendiente la ronda. Si la observación supera los tokens reservados, el
presupuesto retiene el valor mayor. Los cargos directos conservan los
decimales en USD y el saldo redondea cada uno hacia arriba al microdólar.

Para importar localmente el resultado de una ronda de Claude o Codex ya
registrada, toma su identificador de `.agent-team/usage/rounds.tsv`. Comprueba
que el resultado corresponda a ese turno antes de importarlo.

```bash
bash scripts/harness team observe round.ABC12345 < salida-del-cliente
```

Herdr sigue siendo interactivo. El harness no extrae tokens de las pantallas. Para
automatizar la conciliación, configura `TEAM_RECEIPT_DIR` en `init.config.sh`
con una carpeta absoluta privada del usuario, modo 700, fuera del proyecto
y exclusiva para esa instalación. El adaptador de confianza recibe
`HARNESS_ROUND_ID` y publica de forma atómica un archivo por cargo en
`$TEAM_RECEIPT_DIR/$HARNESS_ROUND_ID.json`. Este es un ejemplo ficticio de
la estructura, con el total de la ronda y un identificador único del proveedor.

```json
{
  "round_id": "round.ABC12345",
  "client": "claude",
  "provider": "anthropic",
  "model": "modelo-efectivo",
  "basis": "billed",
  "receipt_id": "cargo-123",
  "input_tokens": 120,
  "output_tokens": 30,
  "cost_micro_usd": 900
}
```

El adaptador debe verificar el origen del cargo. El harness confía en esa
carpeta y comprueba estructura, identidad, duplicados y concordancia con los
tokens observados. Importa al pedir el informe y antes de admitir otra ronda.
Conserva una huella del identificador para detectar reutilización. Un conflicto
bloquea la admisión. Las integraciones anteriores con `HARNESS_USAGE_FILE`
siguen funcionando. Usa una sola fuente de liquidación por ronda. El TSV
antiguo carece de proveedor, por lo que solo participa en los totales generales.
La plantilla no consulta la factura mensual ni deduce cargos a partir de
precios de catálogo.

Si el adaptador confirma que la suscripción cubrió esa ronda de Claude o
Codex, usa la misma estructura con `"basis": "included"`, `"cost_micro_usd": 0`
y sin `charged_usd`. La declaración `team quota` por sí sola deja el cargo
pendiente. Un adaptador también puede publicar el resultado estructurado en
`<round_id>.claude.json` o `<round_id>.codex.jsonl` en la misma carpeta.
El informe importa automáticamente los contadores. Protege el archivo original,
que puede contener el texto de la conversación.

### Importación por lotes y cierre contable

El adaptador también puede publicar `$TEAM_RECEIPT_DIR/receipts.jsonl` mediante
un cambio de nombre atómico. Cada línea contiene un objeto como el anterior.
Se admiten hasta 16 MiB por lote y 16 KiB por línea. Usa un identificador
por ronda y un lote exclusivo del proyecto. Los identificadores repetidos,
ajenos o incompatibles con recibos anteriores bloquean la importación.
Repetir un lote válido conserva los totales.

El coordinador busca recibos al comprobar el presupuesto y al terminar
`run` o `integrate`. Si el justificante llega después, ejecuta
`bash scripts/harness team billing --strict`. Publica en la terminal un JSON
del historial registrado por proveedor y rol, con importes en microdólares,
tokens, reservas y rondas pendientes. Devuelve 3 si faltan justificantes o
no hay rondas. Los registros antiguos que solo tengan `usage.tsv` tampoco
acreditan el coste por proveedor. Sin `--strict` permite consultar un cierre
parcial. Un error de lectura o validación falla en ambos modos. En modo
externo activa `TEAM_TRACK_USAGE=1` para registrar los turnos aunque no
haya un límite de presupuesto. El informe solo cubre rondas registradas.

## Contrastar el coste total de una organización

Si ya dispones de exportaciones de una cuenta de API, `team report` admite
dos archivos opcionales en `TEAM_RECEIPT_DIR`. El adaptador que los
deposita debe comprobar su origen y publicar cada archivo de forma atómica.
Usa un solo periodo por proveedor. El informe suma los resultados de cada
intervalo una vez, sin acumular de nuevo los archivos de ejecuciones anteriores.

| Archivo | Origen y unidad |
|---|---|
| `openai-costs.json` | [Costs de OpenAI](https://platform.openai.com/docs/api-reference/usage/costs), `amount.value` en USD y `currency` igual a `usd`. |
| `anthropic-costs.json` | [Cost Report de Anthropic](https://platform.claude.com/docs/en/manage-claude/usage-cost-api) de `/v1/organizations/cost_report`, `amount` en centavos decimales de USD. |

Usa los campos `data` y `has_more: false` con intervalos completos,
consecutivos, ordenados y sin solapamientos. Si hay varias páginas, el
adaptador debe consolidarlas antes de publicar el archivo. Las exportaciones
pueden incluir otras aplicaciones. Se muestran separadas del saldo y de las
rondas individuales. Los archivos de costes de API no acreditan la cobertura
de una suscripción. El harness no necesita una clave administrativa.

## Estimar costes equivalentes

`docs/team-rates.json` es opcional. Escribe las tarifas por millón de tokens
en USD y usa el nombre efectivo del modelo o, si el cliente lo omite, el
solicitado. Estos importes ficticios muestran el formato.

```json
{
  "codex": {"modelo-pequeno": {"input": 2, "cache_read": 1, "output": 5}},
  "reference": {"input": 3, "cache_read": 1, "output": 5}
}
```

`team report` cuenta cada token una sola vez en la estimación. Si hay creación
de caché, incluye `cache_write`. Se omiten estimaciones sin los precios
necesarios. Con `reference` también muestra la diferencia para el mismo
consumo. Estas cifras sirven para comparar tarifas y quedan fuera del saldo
y de los cargos confirmados.

## Compilaciones con sccache

Instala [sccache](https://github.com/mozilla/sccache) y crea una carpeta local
privada por proyecto, por ejemplo con `mkdir -p -m 700 "$HOME/.cache/demo-sccache"`.
Usa un entorno sin configuración de almacenamiento remoto. En `init.config.sh` añade

```bash
HARNESS_SCCACHE=1
HARNESS_SCCACHE_DIR="$HOME/.cache/demo-sccache"
HARNESS_SCCACHE_SIZE=1G
```

Usa una ruta propia, sin enlace simbólico y de hasta 85 caracteres para el
socket. Elige un tamaño entero en M o G. El harness configura el intermediario
de Rust, desactiva la compilación incremental de Cargo y configura los
lanzadores C y C++ de CMake. Genera un árbol de CMake nuevo para que lea el
entorno. Si ya hay otro intermediario, el paso falla. Para ver estadísticas
del servidor de esta caché, carga primero las variables del proyecto de confianza.

```bash
source ./init.config.sh
SCCACHE_SERVER_UDS="$HARNESS_SCCACHE_DIR/server.sock" sccache --show-stats
bash scripts/harness team resources
```

El equipo comprueba el espacio del volumen antes de admitir trabajo. La caché
es compartida entre las copias y queda fuera de la limpieza de artefactos.
Desactivar la opción conserva los datos y el servidor existente.
