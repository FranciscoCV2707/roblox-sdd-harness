# Rebirth opcional en Studio

Rebirth permite cambiar un lugar desde su plugin de Roblox Studio. Este flujo prepara una [plantilla aislada](privacidad19.md), reserva el uso previsto y revisa el resultado local. El usuario controla el inicio de sesión, el envío y la conciliación. El harness nunca entra en la cuenta, envía prompts a Rebirth, contrata planes ni publica el juego.

El [plugin oficial](https://create.roblox.com/store/asset/124244262358116/Rebirth) se conecta al [panel de Rebirth](https://userebirth.com/dashboard) según [la guía del proveedor](https://userebirth.com/blog/how-to-make-a-roblox-game-with-ai). Sus [condiciones](https://userebirth.com/terms) restringen el acceso automático y el envío mediante bots. El MCP opcional usado para capturar la pantalla es el de **Roblox Studio**. [ForgeGUI MCP](forgegui.md) tiene su propia conexión y su propio presupuesto.

## Ensayo local sin cuenta

En PowerShell sitúate en la raíz del juego. En Linux o macOS sustituye `.\Roblox.cmd` por `python3 harness.py`. Si ya tienes un archivo XML de Studio, indica `--place .\MiJuego.rbxlx` en lugar de compilar. Las herramientas de `setup` se necesitan para compilar con Rojo.

```powershell
.\Roblox.cmd rebirth status
.\Roblox.cmd build
.\Roblox.cmd rebirth prepare luces --target Lighting --prompt "Ajusta la luz ambiental para un taller" --accept "Usa una luz cálida"
```

El estado inicial es `off`. Sin `--execute`, el ensayo revisa el XML y el presupuesto, sin reservar saldo, abrir Studio ni guardar el encargo. La vía local habitual, como `ui production`, `verify`, `create` o `autoproduce`, nunca solicita trabajo a Rebirth. Para consultar sin conexión los recursos ya disponibles, usa los comandos de la última sección.

## Elegir el presupuesto

| Modo | Uso permitido |
| --- | --- |
| `off` | Ensayos, inspección, revisión de encargos anteriores, conciliación y recursos locales |
| `free` | Encargos que el titular confirma incluidos, sin costo adicional |
| `paid` | Encargos incluidos, registro de suscripciones y reservas de gasto explícitas |

Un encargo equivale a una instrucción manual. `--credits` y `--prompts` son sinónimos. Con Unlimited la unidad sigue siendo un encargo local aunque el proveedor no descuente créditos. Los límites son mensuales por copia del proyecto, con cambio de mes a las 00:00 UTC del día primero. Los importes se expresan en centavos de dólar estadounidense. Elige **una** configuración. Los números son ejemplos de límites elegidos por el usuario.

```powershell
.\Roblox.cmd rebirth configure free --prompts 5
```

Para permitir como máximo 20 encargos, 12 USD en total y hasta 0.50 USD adicionales por encargo, usa este ejemplo.

```powershell
.\Roblox.cmd rebirth configure paid --prompts 20 --cents 1200 --per-cents 50
```

En modo `paid`, si ya pagaste una suscripción o una recarga, registra **una sola vez** el importe real del recibo, incluyendo impuestos. Por ejemplo, para un cobro de 10 USD usa `rebirth expense plan-diciembre --cents 1000 --confirmed`. Este registro no realiza compras. Si el pago ya cubre las instrucciones, selecciona `--included` para evitar contar dos veces el gasto.

El harness desconoce la factura, las renovaciones, las recargas, el saldo real y las sesiones externas. Comprueba el [plan de tu cuenta](https://userebirth.com/pricing) antes de enviar. El límite solo controla las reservas de esta copia. Se conserva en `.agent-team/rebirth/budget.sqlite3`, aparte de ForgeGUI. Para compartir el control entre agentes usa la misma copia. No borres la carpeta con reservas pendientes.

## Preparar una modificación

1. Usa `verify` para tener el lugar y el mapa de Rojo al día. Para un lugar ya creado desde Studio, guarda un XML `.rbxlx` y usa `--place`. El formato binario `.rbxl` requiere volver a guardar como XML desde Studio.
2. Comparte solo la plantilla de la pieza solicitada. El plugin puede leer scripts y contexto de Studio. Consulta la [política de privacidad](https://userebirth.com/privacy). Trabaja sin datos reales ni secretos. No uses Rebirth con diseños privados.
3. Prepara el texto y una copia de trabajo con un identificador nuevo. Por ejemplo, para una instrucción incluida en tu plan usa lo siguiente.

```powershell
.\Roblox.cmd rebirth prepare luces --target Lighting --prompt "Ajusta la luz ambiental para un taller" --accept "Usa una luz cálida" --execute --included
```

Usa `--target` por cada ruta lógica del lugar que deba recibir cambios. Al omitirlo se prepara únicamente un contenedor vacío de `StarterGui`. Los nombres personalizados se sustituyen por alias y se conservan los nombres públicos de las plantillas del harness. Puedes sustituir `--prompt` por `--task RBX-001` para usar el objetivo y los criterios de una tarea del tablero. El comando no aprueba ni completa la tarea. Si hay un importe adicional confirmado, sustituye `--included` por `--allow-paid --cents 25` con la cantidad correspondiente. `--private` o `--no-extra-cost` impiden preparar un encargo externo. En Windows puedes añadir `--open` para abrir la copia de trabajo con la aplicación asociada a los lugares de Studio.

4. Abre **trabajo.rbxlx** en `.agent-team/rebirth/jobs/luces/intercambio/`. Conserva intacto `encargo.txt` y evita compartir el directorio superior. Desconecta Rojo, Team Create y otros editores automáticos de esta copia. Abre el plugin oficial, vincula la sesión desde el panel y comprueba la ventana del juego.
5. Revisa el texto de `encargo.txt` y envíalo manualmente en el panel. Si necesitas cambiar el objetivo antes de enviarlo, libera la reserva sin uso y crea otro ID. Cada mensaje adicional necesita su propia reserva para llevar el conteo.
6. Guarda el resultado en `trabajo.rbxlx` o en otro XML. Desconecta el plugin antes de continuar. Revisa el código antes de pulsar Jugar. No conectes Rojo a la copia modificada, pues podría reemplazar los cambios.

## Recibir y revisar el resultado

```powershell
.\Roblox.cmd rebirth review luces
.\Roblox.cmd rebirth review luces .\Resultado.rbxlx --capture .\despues.png --reference .\antes.png
```

Cada revisión queda en un directorio nuevo indicado en `directory`. El informe `report.json` describe altas, bajas, cambios de propiedades y scripts por ruta. El archivo `resultado.rbxlx` reconstruye el lugar privado con los cambios autorizados. Solo se entrega al proveedor la plantilla de `intercambio/`. Los archivos de trabajo y las capturas quedan fuera de Git y de los juegos nuevos. No se ejecuta Luau del resultado ni se altera el código fuente.

- **Luau.** Las fuentes nuevas o modificadas con ruta inequívoca se guardan como texto. Si el mapa `build/sourcemap.json` de Rojo asocia el script a un archivo de `src/` cuyo contenido coincide con la base, se propone `cambios.patch`. Solo incluye ediciones de scripts existentes. Los objetos 3D, scripts nuevos, borrados, cambios de clase y conflictos requieren integración manual. Revisa el parche y la procedencia antes de usar `git apply --check RUTA`. Tras integrar lo que decidas conservar, ejecuta `verify` y prueba una copia en Studio.
- **Capturas.** Puedes reemplazar `--capture` por `--studio-id ID` después de consultar `studio-mcp list`. Usa una ventana local sin publicar y con la simulación detenida. La captura requiere el [MCP local de Studio](studio-mcp.md) y un PNG compatible. Comprueba que la ventana y el XML correspondan a la misma versión. Si el cliente devuelve JPEG, guarda una captura PNG y usa `--capture`.
- **Alcance.** La revisión detecta cambios estructurales, contraste, transparencias, bordes y diferencias respecto a una referencia. `review` pide inspección, `reject` señala una captura inválida y `pass` expresa únicamente que se superaron los controles técnicos. Sin captura o con cambios en el lugar queda pendiente una revisión humana. `--strict` devuelve un código de error cuando el resultado no es `pass`.
- **Límites.** XML de Roblox versión 4 en UTF-8, hasta 32 MiB y 20,000 instancias. El informe resume hasta 200 diferencias, prioriza scripts y exporta hasta 80 fuentes que sumen como máximo 8 MiB. Los nombres repetidos pueden limitar la identificación. Un cambio de ruta figura como baja y alta. Una comparación estática no comprueba jugabilidad, permisos de uso o seguridad del código.

## Confirmar el consumo

```powershell
.\Roblox.cmd rebirth status --request luces
.\Roblox.cmd rebirth reconcile luces --prompts 1 --cents 0 --confirmed
.\Roblox.cmd rebirth configure off
```

El ejemplo registra un mensaje incluido que ya enviaste. Si confirmaste que nunca se envió, usa cero en ambos campos. Cuando el resultado sea incierto, conserva la reserva y revisa el historial en el panel. Una revisión del XML no confirma el gasto. El gasto se registra en el mes UTC de confirmación. Las reservas pendientes se conservan al cambiar de mes o apagar el servicio. Un exceso confirmado bloquea encargos durante el resto del mes. No se puede reutilizar un ID.

## Recursos locales sin suscripción

Puedes inspeccionar un modelo XML, importar un PNG, GLB o ZIP y vincular el ID de un recurso que ya tengas en Roblox. Sustituye los nombres y el ID de ejemplo por los tuyos.

```powershell
.\Roblox.cmd rebirth inspect .\Taller.rbxmx
.\Roblox.cmd rebirth import moneda .\Moneda.png
.\Roblox.cmd rebirth verify moneda
.\Roblox.cmd rebirth bind moneda --name Moneda --roblox-id 123456789
.\Roblox.cmd ui production tienda --prompt "Menú, HUD y tienda" --rebirth-icon coin=Moneda --no-extra-cost
.\Roblox.cmd assets audit
```

También puedes añadir `--forgegui-icon bag=Bolsa` si ya existe ese enlace de ForgeGUI. Cada icono admite una sola fuente. El importador mantiene los recursos en `assets/rebirth/` y los módulos en `src/shared/RebirthAssets/`. Se aplican los [controles locales de formatos](forgegui.md#importar-y-evaluar) y el [registro de derechos](rights.md). Ningún comando sube archivos a Roblox, concede permisos ni publica el lugar.
