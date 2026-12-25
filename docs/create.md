# Crear una experiencia editable

En Windows, usa PowerShell en la raíz. Si falta el entorno, ejecuta `.\Roblox.cmd doctor --profile base` y `.\Roblox.cmd setup`. En Linux o macOS sustituye el lanzador por `python3 harness.py`. Una vez preparadas las herramientas, la producción local funciona sin sesiones externas.

```powershell
$j = .\Roblox.cmd create --design examples/production/litoral.json --autonomous --professional --commercial --no-extra-cost | ConvertFrom-Json
$j.package
$j.audit.commercial_blockers
Invoke-Item $j.place
```

Empieza en el taller. Reúne mineral y fabrica un pico. Entra en Desafíos para elegir oficio y alianza. Defiende la vía y completa la obra antes de visitar al Centinela. Entrega cada misión en la ruta. Para cooperar, los requisitos de portal se verifican por persona. El estado del desafío es compartido. Comprueba en dos clientes quién puede regresar y entregar cada objetivo.

| Diseño de examples/production | Experiencia |
| --- | --- |
| litoral.json | Inventario, especialidades, pesca, oleadas, construcción y jefe |
| defensa.json | Defensa cooperativa con cuatro oleadas |
| fabrica.json | Generador, taller, fabricación y ventas de ensayo |
| radio.json | Sigilo, rescate de radio y laberinto |
| circuito.json | Tres vueltas de aerodeslizador y sprint a pie |
| coral.json | Oficio personalizado de tres etapas, con materiales y tiempos definidos en el diseño |

## Diseñar otro juego

Prueba `python harness.py create --query "Tower defense cooperativo con cuatro oleadas y un jefe"`. El intérprete de [diseños](contract.md) es local y se basa en reglas. Los borradores conservan advertencias comerciales. Elige las mecánicas y los requisitos de entrada según [campañas](gameplay.md) y [circuitos](systems.md). Una idea no cubierta puede requerir un nuevo módulo Luau con sus pruebas. Personaliza el [mapa](scenery.md), los [personajes](actors.md), la [utilería](art-mount.md), el [HUD](skin.md), el [guardado](commercekit.md) y los [productos](commerceoffers.md). Para probar otra versión conserva el mismo id de juego y cambia el diseño o usa `--run prueba2`.

## Leer los resultados

- `package` contiene proyecto.zip. Extrae sus archivos antes de abrir INICIO.html. Incluye código editable, lugar de Studio, instrucciones, contrato, pruebas previstas, audio WAV y MIDI y, en modo profesional, propuestas de interfaz. No distribuyas las fuentes sin comprobar derechos.
- `place` es el lugar de juego. `audio.player` abre la escucha local. Para incorporar audio a Roblox completa [los permisos](game-production.md) y usa `--use-reviewed-audio`. El lugar de ensayo sin IDs es silencioso.
- `controls` es una copia de pruebas diferente, fuera del ZIP. Ábrela en Studio y consulta [playtest](playtest.md) para realizar el recorrido manualmente o por MCP. Los perfiles preparados están pendientes hasta que exista evidencia de esa versión. La [copia rápida](worldqa.md) sirve para dos clientes y simula hitos.
- `audit.technical` registra integridad y pruebas locales. `--commercial` exige evidencias para la candidatura comercial y deja las ventas apagadas. Comprueba el estado con `production audit RUTA_BASE --commercial`, que devuelve error si faltan evidencias. El nuevo comando create entrega borradores incluso cuando hay bloqueos comerciales. Consulta [auditoría](productionaudit.md).
- `--audience all` muestra requisitos potencialmente sujetos a una tarifa. No consulta ni modifica cuentas. Usa [liveops](liveops.md) para comparar dos periodos de estadísticas agregadas.
- `--herdr` prepara revisión de audio. El envío necesita además `--execute-team`, un plan aprobado y cuota incluida para ambas sesiones. El arbitraje de fallos se solicita por separado en [repair](repair.md). Los agentes de terceros y las rutas de pago no se activan como respaldo. Usa [crew](crew.md) para delegar programación aislada de tareas aprobadas.

La creación no publica ni compra nada. Comprueba cada versión con personas en los dispositivos de destino. El rendimiento, la diversión y las ventas dependen del juego y su público.
