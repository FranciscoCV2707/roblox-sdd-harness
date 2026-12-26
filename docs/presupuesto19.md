# Un presupuesto para las cuatro variantes

`budget status` muestra en una sola moneda las suscripciones, los gastos adicionales y las reservas de ForgeGUI, Rebirth y RoPilot. El alcance es **una copia del proyecto durante el mes UTC**, con todos sus experimentos y procesos locales. La consulta es local y funciona aunque los tres proveedores estén apagados. En Windows puedes sustituir `python harness.py` por `.\Roblox.cmd`.

## Probar sin gastos

```sh
python harness.py budget status
python harness.py budget configure --cents 0 --extras 0
```

Los topes están en **centavos enteros de USD**. El primero incluye suscripciones y extras. El segundo limita recargas y encargos adicionales dentro del primero. Si se omite `--extras`, ambos límites son iguales. Los proveedores nuevos permanecen en `off` hasta configurarlos individualmente. Con cero centavos y sin gastos previos solo caben encargos incluidos que respeten las cuotas y cuenten con autorización. Si no quieres enviar datos, mantén los proveedores apagados y usa el [modo confidencial](privacidad19.md).

## Ejemplo con tres planes

Estas cifras son un ejercicio de contabilidad. Usa los importes de tus comprobantes, incluidos los impuestos. Para un tope de 65 USD con hasta 3.01 USD adicionales puedes configurar lo siguiente.

```sh
python harness.py budget configure --cents 6500 --extras 301
python harness.py forgegui configure paid --credits 150000 --per-credits 500 --cents 2500 --per-cents 50
python harness.py rebirth configure paid --prompts 30 --cents 2300 --per-cents 50
python harness.py ropilot configure credits paid --limit 50 --per-request 2 --cents 2300 --per-cents 50
```

Cada límite monetario por proveedor también debe cubrir su suscripción. La cuota de Rebirth cuenta encargos manuales. Las Actions de RoPilot y sus Credits tienen libros distintos. Los Credits admiten hasta tres decimales. Las cuotas locales son mensuales aunque tu cuenta se renueve semanalmente. Revisa el saldo real antes de consumirlo.

**Ejecuta estos registros únicamente si ya pagaste y verificaste esos importes.** Cambia los identificadores por referencias locales únicas, sin datos de factura ni credenciales.

```sh
python harness.py budget subscription forgegui plan-fg-dic --cents 2200 --confirmed
python harness.py budget subscription rebirth plan-rb-dic --cents 1999 --confirmed
python harness.py budget subscription ropilot plan-rp-dic --cents 2000 --confirmed
python harness.py budget status
```

El ejemplo deja 6,199 centavos registrados y 301 disponibles. Se acepta una suscripción por libro al mes. Para RoPilot se usa `credits` por defecto. Si pagaste Actions, indica `--unit actions`. Para registrar una recarga ya pagada, usa por ejemplo `budget expense forgegui recarga-01 --cents 100 --confirmed`. El importe real se conserva aunque exceda el límite y se bloquean las reservas nuevas si hay exceso.

## Reservas e importes reales

- Antes de ejecutar un encargo revisa `fits_budget`. El harness vuelve a comprobar el saldo bajo bloqueo al reservar, incluso si otro agente ya gastó mientras revisabas la vista previa.
- Un encargo incluido consume cuota y cero centavos adicionales. Usa `--execute --included`. ForgeGUI en modo `paid` requiere haber registrado la suscripción del mes. Con una tarifa extra conocida, usa `--execute --allow-paid --cents N` para esa operación.
- Ante un fallo o un costo incierto la reserva queda retenida. Revisa la cuenta y concilia el ID original mediante [ForgeGUI](forgegui.md), [Rebirth](rebirth.md) o [RoPilot](ropilot.md). El importe real sustituye la reserva en el mes de confirmación. Evita registrar otra vez ese gasto mediante `expense`.
- Al cambiar de mes se conservan los topes y las reservas pendientes. Cada renovación se registra al comprobar el pago con un ID nuevo. El harness nunca suscribe, compra, renueva ni deduce cargos de una tarifa publicada.

| Campo de `budget status` | Qué significa |
| --- | --- |
| `configured` | Si está activo el tope global. Al ser falso siguen vigentes los límites individuales. |
| `subscription_cents` y `extra_cents` | Suscripciones confirmadas y demás consumos monetarios del mes. |
| `spent_cents` y `held_cents` | Total confirmado y máximo reservado todavía pendiente. |
| `remaining_cents` | Saldo global después de descontar gastos y reservas. |
| `available_extra_cents` | Mínimo disponible entre el saldo total y el de extras. También se aplica el límite de cada proveedor. |
| `providers` | Cuota, unidades usadas, retenidas y disponibles por libro. |

## Actualizar desde la versión 18

Con los agentes detenidos, respalda la carpeta local `.agent-team` antes de activar el tope compartido. La primera ejecución de `budget configure` conserva los libros existentes, incluyendo solicitudes pendientes. Los gastos antiguos se clasifican inicialmente como extras. Si ya registraste un plan con `rebirth expense` o `ropilot expense`, identifícalo una vez sin sumarlo de nuevo.

```sh
python harness.py budget subscription rebirth plan-anterior --cents 1999 --existing --confirmed
```

El ID y el monto deben coincidir con un pago del mes actual. Si falta un libro registrado, se daña la base o se elimina el control compartido, restaura el respaldo completo antes de reanudar las reservas. Usa la versión 19 para todos los agentes que compartan ese presupuesto.

Los topes controlan las reservas gestionadas por esta copia. Las operaciones en otras carpetas, en las páginas web o en clientes externos requieren registro manual. Desactiva las recargas automáticas en el proveedor si quieres evitar cargos independientes.
