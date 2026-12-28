# RoPilot como variante opcional

Usa RoPilot cuando quieras una propuesta sobre tu propio juego que puedas comparar con las versiones locales. Si el proyecto es privado o no quieres gastos, usa `variants auto nodo --design examples/venues/nodo-cero.json --no-extra-cost`. Ese experimento queda en modo local.

El harness prepara el encargo y una [plantilla aislada](privacidad19.md), importa XML y selecciona componentes según la evidencia disponible. La edición se hace en Studio desde [RoPilot](https://ropilot.ai/roblox-mcp-server), bajo tu control. La [conexión MCP opcional](mcp.md) permite entregar una vez el texto revisado a Codex o Antigravity y consultar el catálogo si tu cliente ofrece una URL HTTP local. El harness no instala el cliente ni lee el saldo de la cuenta. Consulta los [planes](https://ropilot.ai/pricing), las [condiciones](https://ropilot.ai/terms) y la [privacidad](https://ropilot.ai/privacy) antes de compartir un juego. El informe evalúa el juego propio. La procedencia de una edición es declarada por quien devuelve la copia.

## RoPilot como cuarta candidata

La opción `--four` añade D local y reserva ese lugar para una propuesta de RoPilot. Este ejemplo solo genera y previsualiza.

```sh
python harness.py variants auto cuatro --design examples/venues/nodo-cero.json --four --mode custom --provider ropilot
python harness.py variants privacy cuatro
python harness.py variants request cuatro ropilot guia --component interfaz --actions 5 --prompt "Crea una guía de objetivos que se lea en móvil"
```

Si decides usar el proveedor, configura una cuota como se explica en la sección 2 y añade `--execute --included` a la solicitud únicamente si el uso ya está cubierto. Revisa y envía manualmente el texto en tu cliente. Guarda el XML en la ubicación indicada por el encargo y vuelve con estos comandos.

```sh
python harness.py variants adopt cuatro guia --provider ropilot
python harness.py variants contract cuatro
python harness.py variants compare cuatro
```

Se integra únicamente el cambio solicitado sobre D. A, B y C se conservan aunque hayan llegado otras propuestas mientras trabajabas. La fusión anterior deja de ser vigente. Inspecciona el código de D y registra su revisión por huella antes de elegirlo. En este modo se omiten `--rival` y `--as`. Utiliza el servicio para crear tu propio juego y compara sus versiones locales. Consulta las restricciones de sus términos sobre productos competidores y mediciones competitivas del servicio.

## 1. Flujo de tres versiones y experimento separado

En Windows puedes cambiar `python harness.py` por `.\Roblox.cmd`. Ejecuta `setup` si aún necesitas Rojo y Lune. Usa un ID de experimento nuevo al repetir una generación.

```sh
python harness.py variants auto nodo --design examples/venues/nodo-cero.json --mode custom --provider ropilot
python harness.py ropilot status
python harness.py variants budget nodo
python harness.py variants request nodo ropilot turno-01 --whole-game --actions 15 --prompt "Mejora la ruta, la cooperación y la guía móvil de las misiones"
```

Se generan A, B, C y la fusión en local. La vista previa indica `eligible=false` mientras la cuota está apagada. Los números del ejemplo son límites elegidos para ilustrar el flujo. Comprueba el saldo y el coste por tu cuenta.

- `--whole-game` prepara plantillas vacías para las piezas editables del contrato. Con un diseño completo son `mapa`, `mecanicas` e `interfaz`. El núcleo, las misiones y la configuración se conservan.
- `--component interfaz` limita el encargo a una pieza y su grupo indivisible. Las piezas protegidas se conservan.
- `custom` habilita solo los proveedores nombrados. Para incluir los tres usa `--mode competitive`. En `hybrid` hace falta una pieza recomendada y presupuesto disponible. Un encargo de juego completo requiere `custom` o `competitive`.
- Un lugar XML sin diseño usa el contrato clásico. Revisa `variants contract ID --paths` y configura las [rutas del juego](variantes.md) antes de encargar modificaciones.

## 2. Reservar únicamente si decides usar RoPilot

Hay dos registros mensuales locales, uno por unidad. Usa Actions enteras con `--actions` o Credits de hasta tres decimales con `--rp-credits`. Elige la unidad que muestre tu cuenta. Los importes en centavos de dólar son adicionales y se suman en `variants budget`. Las reservas pendientes siguen bloqueando cuota hasta conciliarse. Cada ID es único entre ambas unidades.

Si tienes acciones incluidas, este ejemplo permite hasta 30 al mes y 15 por solicitud.

```sh
python harness.py ropilot configure actions free --limit 30 --per-request 15
python harness.py variants request nodo ropilot turno-01 --whole-game --actions 15 --prompt "Mejora la ruta, la cooperación y la guía móvil de las misiones" --execute --included
```

Como alternativa, para un gasto autorizado en Credits elige límites propios. Este ejemplo fija 2 USD al mes y 50 centavos por solicitud. La segunda línea solo previsualiza el encargo. Para reservar añade `--execute --allow-paid`.

```sh
python harness.py ropilot configure credits paid --limit 10 --per-request 2 --cents 200 --per-cents 50
python harness.py variants request nodo ropilot hud-01 --component interfaz --rp-credits 1.25 --cents 30 --prompt "Haz visible la misión activa en pantallas pequeñas"
```

**El límite local solo controla la preparación de encargos.** El servicio externo puede consumir más. Comprueba el uso en la cuenta, evita recargas automáticas y detén la sesión si se acerca al tope. No uses secretos, datos reales de jugadores ni recursos sin autorización.

## 3. Trabajar en Studio y devolver la copia

1. En la carpeta `intercambio/` indicada por `directory`, conserva intacto `encargo.txt`. Mantén en privado el directorio superior. Abre únicamente `trabajo.rbxlx`. Desconecta la sincronización de Rojo y deja un solo controlador de Studio activo.
2. Revisa el texto de `encargo.txt` y úsalo en tu cliente de RoPilot. Guarda el resultado como `Resultado.rbxlx` en la raíz del proyecto. Si guardas sobre `trabajo.rbxlx`, omite `--place`.
3. Devuelve el XML al harness. Usa `--as` con un nombre nuevo. La reserva se concilia por separado aunque la edición haya fallado.

```sh
python harness.py variants adopt nodo turno-01 --provider ropilot --as revision --place Resultado.rbxlx
python harness.py variants contract revision
python harness.py variants compare revision
```

| Plaza en revision | Contenido |
| --- | --- |
| A | Fusión vigente al preparar el encargo o la A inicial si aún no había fusión. |
| B | Otra versión original. Puedes elegirla en la adopción con `--rival a`, `--rival b` o `--rival c`. |
| C | Base de A con las piezas permitidas de la devolución. |

El harness verifica la reserva, el encargo, las huellas de las versiones originales y el contrato. Si la base cambió, conserva el resultado externo y recupera la base correcta antes de volver a intentarlo. El archivo `cambios.json` enumera los cambios efectivos después de descartar los ajenos al contrato. El campo `paths` indica cuáles se aplicaron a C. Lune lee la candidata y compila sus fuentes sin ejecutarlas. No se transfieren revisiones ni puntuaciones previas.

## 4. Comparar y fusionar

Inspecciona las fuentes de C antes de ejecutarlas y usa la huella de cada componente revisado que muestre `variants contract revision`. La misma regla se aplica a componentes sensibles de B. Ejemplo para una interfaz ya revisada, sustituyendo la huella.

```sh
python harness.py variants review revision c interfaz --sha256 HUELLA_DE_LA_PIEZA --reviewed
python harness.py variants checkout revision
```

Prueba las copias con la misma cámara, resolución y estado de juego. Registra las capturas reales y repite por pieza. Puedes importar [una captura MCP](integraciones-roblox.md) o usar `--capture`. Para mecánicas, compara el comportamiento real en pruebas equivalentes y registra tu valoración con `--quality` de 0 a 100. Una buena captura no prueba la lógica del servidor.

```sh
python harness.py variants evidence revision a interfaz --capture A.png
python harness.py variants evidence revision b interfaz --capture B.png
python harness.py variants evidence revision c interfaz --capture C.png
python harness.py variants compare revision
python harness.py variants merge revision --auto-fix
python harness.py variants audit revision
```

Abre el HTML indicado por `board`. La fusión mantiene A si faltan datos comparables o revisiones de código. El resultado externo se guarda en `Juego.zip` con XML y recibo. Los proyectos Rojo originales permanecen en `Versiones.zip`. Vuelve a medir el resultado en Studio y consulta las [pruebas pendientes](variantes.md).

## 5. Confirmar el consumo y cerrar

Una vez verificado el consumo, sustituye los marcadores por el valor real, incluso si superó la reserva. Usa cero únicamente si comprobaste que no hubo consumo. Para un pago independiente, como una suscripción, usa `ropilot expense actions ID --cents IMPORTE --confirmed` en modo de pago. Registra el pago una sola vez.

```sh
python harness.py ropilot reconcile actions turno-01 --actual ACCIONES_REALES --cents CENTAVOS_REALES --confirmed
python harness.py ropilot status
python harness.py ropilot configure actions off
python harness.py ropilot configure credits off
```

Las copias y las cuentas locales están bajo `.agent-team/ropilot/`. No las subas a Git. Ante una interrupción comprueba las reservas pendientes y los archivos antes de volver a trabajar.
