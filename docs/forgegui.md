# ForgeGUI opcional en Roblox SDD Harness

Consulta la [política de privacidad local](privacidad19.md) antes de generar. El modo confidencial impide conectar, consultar y generar. Revisa los permisos de las referencias y la configuración del [catálogo de ForgeGUI](https://forgegui.com/terms). Evita compartir enlaces a imágenes privadas. Los controles del harness no cambian los ajustes de tu cuenta.

El estado inicial es **off**. Sin una cuenta puedes crear juegos, importar recursos que ya tengas, revisar capturas y compilar las interfaces. `new` crea proyectos con su propio presupuesto desactivado. `verify`, `autoproduce`, `ui production` y `assets audit` nunca piden generaciones a ForgeGUI.

En Windows ejecuta los ejemplos desde la raíz del proyecto en PowerShell. En Linux y macOS cambia `.\Roblox.cmd` por `python3 harness.py`. Python 3.10 o posterior incluye las bibliotecas necesarias. Solo la compilación de Roblox requiere las herramientas de `setup`.

## Probar sin una cuenta

```powershell
.\Roblox.cmd forgegui status
.\Roblox.cmd forgegui evaluate assets/pc-beige/preview.png
.\Roblox.cmd forgegui generate ensayo-01 --type gui_icon --prompt "Moneda de cobre con una estrella" --credits 100
```

Sin `--execute`, la generación muestra la huella de la petición y si la reserva cabe en el presupuesto. No reserva saldo ni consulta precios. Las cifras de esta guía son ejemplos, no tarifas. Si tienes un recurso exportado, sigue directamente a [Importar y evaluar](#importar-y-evaluar).

## Elegir cuánto se puede gastar

| Modo | Alcance | Requisito por generación |
| --- | --- | --- |
| `off` | Sin acceso a ForgeGUI por red. Las operaciones locales siguen disponibles. | Ninguna generación |
| `free` | GUI e imágenes con créditos que el titular ya confirmó incluidos. Reserva monetaria cero. | `--execute --included` |
| `paid` | GUI, imágenes y modelos. Límites positivos de créditos y dinero. | `--execute --allow-paid` con créditos y centavos positivos. Con [suscripción pagada registrada este mes](presupuesto19.md), `--execute --included` permite créditos incluidos a cero centavos adicionales. |

Para usar únicamente saldo incluido, por ejemplo hasta 1,000 créditos al mes y 200 por operación, configura el modo correspondiente.

```powershell
.\Roblox.cmd forgegui configure free --credits 1000 --per-credits 200
```

Si el titular autorizó presupuesto de pago, un ejemplo de límite mensual es 5,000 créditos y 5 USD. Cada operación queda limitada a 500 créditos y 0.50 USD. Todos los importes son enteros en créditos y **centavos de dólar estadounidense**. Si se omite un límite por operación, se usa el mensual.

```powershell
.\Roblox.cmd forgegui configure paid --credits 5000 --cents 500 --per-credits 500 --per-cents 50
.\Roblox.cmd forgegui status
```

**El límite controla reservas locales.** Comprueba en el proveedor que la operación está incluida o conoce su costo antes de enviarla. Desactiva recargas y excedentes automáticos de tu cuenta. Si se desconoce el costo, conserva la previsualización. El harness no compra créditos, contrata suscripciones ni cambia tu plan. No puede imponer a ForgeGUI el importe de la factura ni contar lo utilizado en su web, en otro cliente MCP o desde otra copia del repositorio. Para llevar un solo presupuesto, dirige a los agentes a la misma copia y usa esta CLI para todos los envíos.

## Conectar el cliente MCP

1. En [ForgeGUI](https://forgegui.com/) abre **Profile → MCP API keys**. Genera una clave revocable de producción. Para leer trabajos se requiere `generation:read`. Concede `generation:write` únicamente si autorizas generar. Esta integración no necesita permisos de publicación.
2. Proporciona `FORGEGUI_API_KEY` solo al proceso o a su terminal desde tu gestor de secretos. No pegues el valor en chats, argumentos, archivos del repositorio ni registros. En PowerShell 7 puedes introducirla con el campo oculto de abajo.
3. Con un modo habilitado, ejecuta `probe` para revisar los tipos de recursos y parámetros expuestos. La consulta enumera herramientas y no genera ni valida el saldo.

```powershell
$env:FORGEGUI_API_KEY = Read-Host "Clave MCP de ForgeGUI" -MaskInput
.\Roblox.cmd forgegui probe
```

El cliente usa [el destino de producción del complemento](https://github.com/elwinhe/forgegui-plugins/blob/292748bca127fecc6740efe13ac18827fa972a07/plugins/forgegui-roblox-builder/.mcp.json) y [su configuración](https://github.com/elwinhe/forgegui-plugins/blob/292748bca127fecc6740efe13ac18827fa972a07/SETUP.md). Admite respuestas JSON o eventos SSE, negocia la versión y comprueba el esquema antes de reservar. La clave viaja por HTTPS al destino fijo. No sigue redirecciones ni reenvía la clave al descargar. No instala complementos, modifica los ajustes del cliente de IA ni controla Studio. Evita conectar en paralelo un cliente de generación que eluda el presupuesto local.

## Generar y recuperar una solicitud

Estos ejemplos **solo simulan**. Para enviar, añade las dos opciones de autorización de la tabla a una petición revisada. Usa el modo que corresponda y sustituye las cantidades por tus propias reservas. La instrucción de texto se envía tal cual. Escribe únicamente lo que quieras compartir.

```powershell
.\Roblox.cmd forgegui generate moneda-01 --kind gui --type gui_icon --prompt "Moneda de cobre con estrella, silueta limpia y fondo transparente" --credits 100 --import-as moneda
.\Roblox.cmd forgegui generate faro-01 --kind model --quality standard --prompt "Faro costero compacto, sin suelo ni fondo" --credits 400 --cents 40 --import-as faro
```

Cada solicitud genera una pieza. Para GUI están contemplados `gui_icon`, `gui_button`, `gui_asset`, `gui_frame` y `gui_panel`. Para imágenes elige `--kind image` y consulta los tipos con `probe`. En 3D la calidad inicial es `standard` y puede elegirse `high`. El esquema disponible en la cuenta tiene la última palabra. Puedes indicar hasta cuatro `--reference-id` de imágenes ya alojadas en el proveedor. La opción `--reference archivo.png` compara localmente después de importar y no envía la referencia.

Si quedó en cola, consulta con el mismo identificador. Cada `poll` consulta una sola vez y nunca regenera. Respeta el tiempo de espera del proveedor. Cuando el trabajo termine puedes elegir el archivo con `--index` desde cero.

```powershell
.\Roblox.cmd forgegui status --request moneda-01
.\Roblox.cmd forgegui poll moneda-01 --import-as moneda
```

La importación directa admite imágenes PNG incrustadas y enlaces HTTPS de almacenamiento del servidor configurado. Si falta el enlace, el dominio es distinto o la cuenta solo expone una referencia, exporta el original desde ForgeGUI y usa `forgegui import moneda ruta.png --request moneda-01`. Conserva el ID del trabajo. No pagues una segunda generación para cambiar el método de descarga.

### Si hubo un corte o el consumo sigue pendiente

- `spent` contiene los cargos conciliados, `held` las reservas y `remaining` el saldo local disponible. `pending` lista las reservas sin conciliar. Una respuesta que incluye el archivo puede seguir sin informar su costo.
- La reserva se escribe antes de enviar. Si hay un fallo o una respuesta ambigua, queda retenida. El mismo identificador nunca genera dos veces. Sin `job_id`, revisa el historial del proveedor con el identificador `provider_request` y evita abrir otra solicitud para el mismo trabajo.
- La conciliación automática solo usa una respuesta final satisfactoria con ambos enteros explícitos en `billing.credits_charged` y `billing.usd_cents_charged`, sin cargo diferido. Es posible que el proveedor no entregue esos campos. Cuando falten, verifica el consumo en tu cuenta y regístralo una sola vez. Un error de red no acredita un reembolso.
- Si confirmaste, por ejemplo, 80 créditos incluidos y ningún gasto adicional, ejecuta `forgegui reconcile moneda-01 --credits 80 --cents 0 --confirmed`. Si la cifra real supera cualquiera de las dos reservas se registra íntegra y se bloquea la generación durante el resto del mes UTC.
- Al empezar otro mes se renueva el límite y las reservas pendientes siguen retenidas. Cada cargo cuenta en el mes UTC de confirmación. Cambiar de modo conserva la historia. El presupuesto SQLite y los recibos se guardan en `.agent-team/forgegui/`, excluidos de Git y de las plantillas. No borres esta carpeta si tienes operaciones abiertas. El historial almacena identificadores y huellas, sin instrucciones originales, claves ni enlaces firmados.

Para apagar el servicio y retirar la clave de la terminal, usa lo siguiente. La conciliación manual sigue disponible.

```powershell
.\Roblox.cmd forgegui configure off
Remove-Item Env:FORGEGUI_API_KEY -ErrorAction SilentlyContinue
```

`RBX_FORGEGUI_OFFLINE=1` impide toda comunicación con el proveedor incluso con presupuesto activo. En `generate`, `--private` y `--no-extra-cost` impiden enviar. La ruta local sigue siendo la predeterminada en el resto del harness.

## Importar y evaluar

```powershell
.\Roblox.cmd forgegui import insignia .\exportaciones\insignia.png --reference .\referencias\insignia.png
.\Roblox.cmd forgegui verify insignia --reference .\referencias\insignia.png
.\Roblox.cmd forgegui import taller .\exportaciones\taller.zip
.\Roblox.cmd forgegui evaluate .\capturas\actual.png --reference .\capturas\antes.png --strict
.\Roblox.cmd assets audit
```

Usa identificadores nuevos de 1 a 48 caracteres que comiencen por una letra minúscula y contengan letras minúsculas, dígitos o guiones. En `assets/forgegui/ID/` se conservan los archivos y `manifest.json` con huellas SHA-256, origen y métricas. Cada lote se agrega completo sin sobrescribir otros. La verificación detecta cambios locales. El recibo no certifica la autoría ni la licencia.

| Entrada | Revisión y límites |
| --- | --- |
| PNG | RGB o RGBA de 8 bits sin entrelazar. Hasta 20 MiB, 4096 por eje y 4,194,304 píxeles. Rechaza imágenes invisibles y uniformes. Advierte de poco contraste, silueta al borde, dimensión menor de 32 px o cobertura inferior al 1 %. |
| Referencia PNG | Un PNG por lote cuando se compara. La cuadrícula de 64 × 64 ignora colores invisibles. Advierte al cambiar la proporción más del 5 % o si más del 10 % de las celdas visibles difieren por más de 24 en algún canal. Sin la referencia original, `verify` conserva la comparación histórica y lo indica. |
| GLB | GLB 2.0 autocontenido de hasta 48 MiB con triángulos. Valida índices, buffers, geometría y materiales. Analiza una muestra de hasta 8,192 caras de las mallas activas, detecta áreas nulas y calcula áreas proyectadas en tres planos. Solo rechaza por degeneración si pudo comprobar todas las caras estáticas. Se necesita ver el modelo en Studio. |
| ZIP | Hasta 32 entradas y 64 MiB en origen y expandidos. Máximo 16 megapíxeles de PNG en conjunto. Solo PNG y GLB sin enlaces, cifrado, ZIP64, archivos de código o nombres duplicados al aplanar las carpetas. |

`pass` supera los controles técnicos. `review` solicita inspección. `reject` conserva el lote para diagnóstico y bloquea el archivo rechazado. Con `--strict`, una revisión también devuelve código de salida 1. Las mediciones no juzgan el estilo artístico ni sustituyen una partida en teléfono o Studio.

## Usar un recurso con Rojo

Tras revisar el recurso, sus permisos y el ID que ya tienes en Roblox, vincúlalo localmente. Sustituye el número de ejemplo por el ID del activo, nunca por el ID de una solicitud de ForgeGUI.

```powershell
.\Roblox.cmd forgegui bind insignia --name Moneda --roblox-id 123456789
.\Roblox.cmd ui production tienda --prompt "Menú y tienda" --forgegui-icon coin=Moneda --no-extra-cost --studio
.\Roblox.cmd verify
.\Roblox.cmd rights inventory --json
```

Para un ZIP selecciona `--file nombre.png`. Si el archivo requiere revisión, `--reviewed` indica que ya atendiste sus advertencias visuales. El comando crea `src/shared/ForgeAssets/Moneda.luau` con una URI de Roblox y la huella del recurso. No sube archivos ni sustituye módulos. En una interfaz propia puedes usar `imagen.Image = require(game:GetService("ReplicatedStorage").Shared.ForgeAssets.Moneda)`.

En `ui production` se pueden enlazar hasta doce iconos PNG mediante `--forgegui-icon` repetido. Elige iconos presentes en el diseño, por ejemplo `coin`, `gear` o `bag`. El editor HTML usa miniaturas locales y el cliente Luau mantiene el glifo de respaldo hasta que cargue la imagen. El taller genera una copia para probar. Los proyectos independientes que crea `autoproduce` no heredan módulos ni presupuesto de tu juego.

Usa el [registro de derechos](rights.md) para documentar la procedencia. Para incluir recursos de ForgeGUI en `delivery.assets`, aporta la ficha de licencia `AI` de cada archivo utilizado, con su huella, permisos, autor, fuente HTTPS, prueba, modelo, plan, términos, referencias, modificaciones, dependencias, `reviewed` y `evidence`. Los modelos del proyecto requieren declaración aunque aún no estén enlazados. Conserva los descartes fuera de los activos que entregarás. Ninguna revisión técnica concede permisos comerciales, aprueba ni publica el juego.
