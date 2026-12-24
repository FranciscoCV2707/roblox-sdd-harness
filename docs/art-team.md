# Dos propuestas de arte con Herdr

Desde la carpeta Git del juego, prepara primero un [encargo de arte](art.md). Aquí `guia` es el identificador de ejemplo. En Linux usa `python3`. En Windows usa Python y los clientes nativos en PATH.

## Revisar antes de enviar

```powershell
python harness.py crew doctor
python harness.py art team guia
```

La segunda orden muestra los encargos completos, una estimación del tamaño de cada uno y los paneles que admite el equipo. Puedes copiar las propuestas de trabajo y usar tus sesiones manuales. La vista previa funciona sin Herdr, sin sesión de proveedor y sin enviar solicitudes.

La primera variante explora masa y asimetría. La segunda prueba una silueta abierta y otra proporción. Ambas reciben función, estilo, rasgo distintivo, presupuesto, cámara, paleta y comprobaciones del tipo de activo. Si hay un render vigente, el encargo incluye hasta seis notas breves de revisión o incidencias. Examina esas notas para quitar información privada antes de compartirlas. Si cambiaste el modelo o el encargo tras renderizar, actualiza las vistas con `art render`.

## Iniciar una ronda opcional

Comprueba el plan y las [cuotas incluidas de cada cliente](crew.md). Solo el titular debe declarar su disponibilidad. Desactiva consumo extra y recargas, y retira variables de API externas. En una terminal inicia `herdr --session roblox`. Desde otra usa la orden siguiente si autorizas compartir esos textos con Codex y Claude.

```powershell
python harness.py art team guia --execute
```

Para una sola propuesta usa `--workers 1`. Elige la primera cuenta con `--first claude` o `--first codex`. Cada panel pide una sola receta JSON al cliente de suscripción sin herramientas, desde una carpeta temporal. Las referencias visuales y los archivos del juego se quedan en el equipo. `--budget` acepta de 2 000 a 30 000 tokens por panel, con 12 000 por defecto. La estimación se revisa antes de enviar y el consumo informado al volver. Una respuesta que rebasa el presupuesto se descarta. Esto no controla la facturación del proveedor.

## Comparar sin sustituir la malla actual

Cada panel comunica una carpeta en `build/art/guia/candidates/`. Abre su `record.json`. En estado `proposed`, `recipe` indica la ruta que debes usar. El harness prueba cada receta con el [escultor paramétrico](sculpt.md) y el presupuesto del activo, hasta 30 000 triángulos. Rechaza las mallas binarias idénticas de la misma ronda, aunque los nombres sean distintos. Comprueba tú que las alternativas sean visualmente diferentes.

Sustituye A y B por los identificadores impresos. Con Blender instalado, compara las vistas. Solo cuando elijas una propuesta usa `art make` para generar el modelo del juego.

```powershell
python harness.py art compare guia build/art/guia/candidates/A/recipe.json build/art/guia/candidates/B/recipe.json
python harness.py art make guia build/art/guia/candidates/A/recipe.json --render
```

Una propuesta estática todavía requiere revisión de escala, estilo, derechos y prueba en Studio. Para un personaje articulado usa una pieza por segmento o prepara el rig en Blender.

## Si se interrumpe

Cada ticket caduca en tres minutos para iniciar el envío y solo puede utilizarse una vez. Una ronda activa bloquea otra para el mismo activo durante un máximo de siete minutos. Si un panel queda en `sending` o `uncertain`, confirma su estado y el consumo con el proveedor antes de iniciar una ronda nueva. No hay reintentos automáticos. Conserva los resultados que necesites antes de limpiar build.

## Comparación y corrección acotada

Añade --evaluate a la ejecución con dos paneles para esperar hasta cinco minutos por ronda, validar, renderizar y comparar los candidatos. Requiere Blender. Solo con --vision modelo:etiqueta envía las vistas al [visor local](eyes.md). Si además eliges --rounds 2, el equipo puede pedir otras dos alternativas cuando ninguna de las primeras alcance 85 sin bloqueos y haya correcciones concretas. La segunda ronda comparte hasta seis observaciones de texto con los clientes de suscripción. Puede consumir hasta cuatro turnos de clientes y cuatro críticas locales. Un fallo de red, de cuota, de formato o de un panel detiene la coordinación sin relanzar solicitudes.

```powershell
python harness.py art team guia --execute --evaluate --vision modelo:etiqueta --rounds 2
```

La selección final queda en manos del responsable. Usa la ruta source del informe que te convenza con art make. Si necesitas continuar tras un cierre, los modelos quedan en las carpetas de candidatos. Usa art compare con las recetas ya generadas.
