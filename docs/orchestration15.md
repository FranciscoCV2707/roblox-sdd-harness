# Herdr con una sola plaza y recuperación por intervención

La producción local funciona sin cuentas de IA. Para revisar qué se compartiría, ejecuta desde la raíz del juego en Windows, con las herramientas instaladas.

```powershell
.\Roblox.cmd --power eco produce --design examples/venues/restaurant.json --team herdr --no-extra-cost
```

La vista previa conserva los datos en el equipo. Solo al añadir `--execute-team` puedes enviar los requisitos de [misiones](authors13.md) y las métricas de [audio](audio.md) a las sesiones autorizadas. El flujo separado `audio team` usa `--execute`. Revisa el contenido, el plan aplicado, el presupuesto por intervención y las [declaraciones de cuota](crew.md) antes de ejecutar. No incluyas datos privados en los requisitos.

## Cómo se decide el trabajo

El planificador `orchestration15.plan` consulta los recursos y la disponibilidad de clientes. Para un encargo sensible elige producción local. Ante falta de plazas, cuota incluida sin confirmar o un cliente externo ausente, explica la decisión con el campo `reason`. La recomendación carece de efectos sobre las cuentas. Las solicitudes explícitas de envío que fallen las comprobaciones se detienen.

| Trabajo | Quién interviene |
| --- | --- |
| Compilación, simulaciones, revisión técnica y empaquetado | Herramientas locales |
| Propuesta de misiones pendientes | Codex y revisión independiente de Claude. Hasta cuatro intervenciones |
| Métricas de audio | Codex y Claude. Hasta dos intervenciones |
| OpenCode, Antigravity, Kilo y OmniRoute | Roles sugeridos. Este flujo carece de despacho automático para estos clientes |

Eco y Ultra Eco usan una plaza por flujo y reutilizan un panel de Herdr para ejecutar primero un cliente y después el otro. Cada petición abre un proceso aislado. En perfiles de dos plazas, los comentarios de audio pueden prepararse en paralelo. La revisión de una misión espera a recibir su propuesta.

Los clientes nativos vuelven a comprobar sesión y cuota incluida al enviar. No se activa una API de pago. El límite de 2000 a 16000 tokens por intervención controla la estimación previa y frena el flujo si el proveedor informa un exceso. El proveedor determina el uso de la intervención en curso. Mantén desactivadas las recargas y el consumo adicional en tus cuentas.

## Cómo continuar tras una interrupción

Repite la orden original con el mismo plan, la misma toma y el mismo presupuesto. Se comprueba el identificador de cada intervención, la petición registrada y el resultado validado. Si llegó una respuesta completa mientras el coordinador estaba detenido, se recupera y se inicia únicamente el trabajo pendiente. Un error, una respuesta ausente o una modificación del registro detienen el flujo. El coordinador no fuerza un reenvío.

- `used` incluye las respuestas anteriores que se pudieron validar. `used_this_run` cuenta las nuevas respuestas válidas. Ninguna cifra incluye llamadas cuyo resultado sea incierto.
- `cached` indica que se reutilizó todo el resultado. `sent` señala si se lanzaron nuevas intervenciones durante esa ejecución.
- Conserva las carpetas `build/produce/ID/authors`, `build/authors13`, `build/audio/team` y `.agent-team/native/orders` fuera de Git. Los marcadores de esta última carpeta ayudan a detectar que se borraron registros de trabajo.
- Si falta un registro, revisa el ticket en la sesión del titular y recupera una copia íntegra de las carpetas antes de reanudar. Las reservas antiguas incompletas siguen bloqueadas. Evita borrar el marcador o inventar una respuesta.

Las sugerencias conservan el estado de revisión pendiente. El uso comercial y la publicación requieren las comprobaciones del proyecto y del titular.
