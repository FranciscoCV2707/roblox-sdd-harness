# Piloto supervisado

Usa el mismo proyecto para cualquier género. El plan y sus criterios determinan qué se puede delegar. La plantilla no tiene tareas de juego preaprobadas. Para probar el flujo con un juego temporal y respuestas simuladas ejecuta `python scripts/test-autopilot.py` desde la raíz después de instalar herramientas. Necesitas Git. El ensayo no consulta cuentas, no cambia tu tablero y no crea remotos.

## Preparación en Windows x64

Usa Git, Python 3.10 o posterior y una copia de confianza. Abre PowerShell o CMD en la raíz de la plantilla. Si no hay Python, instálalo con el lanzador de Windows o incluye python.exe en PATH. Con doble clic en Roblox.cmd se ejecuta el diagnóstico base.

~~~powershell
.\Roblox.cmd install
.\Roblox.cmd new ..\MiJuego --name "Mi juego"
cd ..\MiJuego
.\Roblox.cmd install
.\Roblox.cmd doctor --profile all
.\Roblox.cmd plan check
~~~

En Linux o macOS cambia `.\Roblox.cmd` por `python3 harness.py`, usa barras normales y sustituye `install` por `setup` y después `verify`. Las dos carpetas tienen cachés separadas. La instalación solo descarga herramientas del juego y definiciones. El perfil base no requiere cuentas, WSL ni Roblox Studio. El perfil all incluye el editor, MCP, ambos clientes del piloto y Git con historial. Los elementos opcionales no impiden trabajar con el resto.

1. Completa [el plan](gameplan.md) y aplica la revisión con `plan apply`. Revisa el resultado de `plan check`. El responsable aprueba la huella vigente con `plan approve --digest HUELLA` solo si acepta todo el diseño.
2. Revisa la primera especificación, sus pruebas y archivos. Tras aprobarla, cambia el estado de requirements.md a `status: approved`, marca su casilla humana con fecha real y cambia solo esa tarea a `spec_ready` en feature_list.json. Repite la revisión por tarea. La cobertura del 100 % no concede aprobación.
3. Para ejecutar automáticamente guarda el proyecto en su propio repositorio local. Si es nuevo, usa `git init -b main`. Configura tu identidad local si falta. Revisa `git status`, añade únicamente lo que corresponda, inspecciona `git diff --cached` y haz un primer commit. La carpeta .agent-team debe quedar ignorada. No necesitas crear un remoto.
4. Ejecuta los comandos siguientes para ver el estado y preparar trabajo sin usar las sesiones.

~~~powershell
.\Roblox.cmd preflight --json
.\Roblox.cmd autopilot
.\Roblox.cmd autopilot --prepare opencode --limit 3
~~~

## Alcance

| Modo | Qué hace | Qué queda a tu cargo |
| --- | --- | --- |
| Sin argumentos | Muestra la cola, los motivos de bloqueo, el plan y la próxima tarea compatible | Revisar diseño y entorno |
| `--prepare CLIENTE` | Prepara encargos locales con criterios, guías y pruebas de tareas autorizadas que no comparten rutas | Entregar los encargos a codex, claude, opencode o antigravity y revisar su trabajo |
| `--execute` | Implementa cálculos numéricos puros en módulos Luau compartidos y exige una revisión de otro cliente | Revisar los commits y probar el juego en Studio |

Los encargos asistidos pueden ser de interfaz, redes, 3D, jugabilidad, mapas, guardado o cualquier otra parte del plan. Para localizar modelos y revisar permisos consulta [el catálogo](catalogo.md). El modo de integración automática se limita a tareas de 1–8 módulos aritméticos de src/shared, de 1 a 32 criterios Luau y al menos un caso por módulo. Ejemplos aplicables son distancias de salto, puntos por ronda o bonificaciones. Las funciones públicas reciben de uno a ocho números y devuelven una expresión aritmética. No admite imports ni llamadas arbitrarias. El revisor debe contrastar los resultados esperados con el diseño y buscar casos límite. Conserva los casos existentes. Los cambios a funciones con pruebas ya registradas para el mismo ID requieren revisión asistida.

## Uso voluntario de cuentas

El piloto usa dos clientes locales para separar autor y revisor. En Windows se requieren codex.exe y claude.exe nativos en PATH, instalados fuera del proyecto. Inicia sesión por suscripción y comprueba el acceso de ambos. Desactiva el gasto extra y los pagos por uso en tus cuentas antes de delegar. Retira credenciales de API y proveedores alternativos de esta terminal. Si la cuota es desconocida, usa únicamente el modo local. El harness no puede garantizar el importe facturado por un proveedor. No hace falta comprar otra suscripción para la preparación local.

El modo de ejecución envía el encargo, el diseño de la tarea, sus requisitos, el código acotado y los cambios a los clientes. Revisa la información de tu proyecto. La detección de posibles secretos es una precaución y no garantiza su ausencia. Solo si confirmaste cuota incluida para ambos, registra su vigencia en el proyecto actual.

~~~powershell
.\Roblox.cmd doctor --profile team
.\Roblox.cmd team quota --agent codex --state included --minutes 30
.\Roblox.cmd team quota --agent claude --state included --minutes 30
.\Roblox.cmd autopilot --execute --limit 1 --budget 18000
~~~

El autor predeterminado es Codex y el revisor es Claude. Con `--writer claude` se invierten. Una tarea usa dos consultas si todo sale bien. Se permite una sola corrección de código después de un fallo local, sin cambiar las pruebas. El límite admite de 1 a 20 tareas secuenciales. El presupuesto es por tarea, incluye reintentos y suma los tokens de entrada y salida informados. La caché forma parte de la entrada. El límite se comprueba antes de cada consulta con una estimación y otra vez al recibir el uso real. Una respuesta puede superarlo. En ese caso se pausa la ronda. El presupuesto de guías se regula aparte con `--brief-budget`, inicialmente 800. Se rechazan solicitudes de más de 8000 tokens estimados. No se recortan criterios silenciosamente.

## Revisión y recuperación

El piloto comprueba la rama limpia y las herramientas. Aísla los cambios en un worktree temporal, registra pruebas declarativas y exige que Lune falle antes de implementar. Tras comprobar el código, pide a otro cliente revisar el diff. Exige un veredicto explícito. Genera dos commits locales, uno para el código probado y otro con el SHA de la implementación en la trazabilidad. Ejecuta verify completo y solo integra si la rama de origen sigue limpia y en la revisión inicial. Usa avance rápido de Git. Nunca hace push ni publica en Roblox.

Una tarea mixta se deja en `in_progress`. Comprueba los casos de Studio, completa la tabla de trazabilidad, las casillas y el contador de STATUS.md antes de cerrar la tarea manualmente. Los módulos que solo requieren Luau pueden quedar en `done`. Tras integrar, regenera los artefactos de tu carpeta principal con `verify` y sigue el [control de entrega](delivery.md).

~~~powershell
.\Roblox.cmd queue show
.\Roblox.cmd metrics report .agent-team/native/usage.jsonl --json
git worktree list
git log -2 --oneline
~~~

Si falla una ronda, revisa el motivo y la ruta temporal indicados por la cola. Conserva cualquier trabajo que necesites antes de limpiar la copia con las herramientas de Git. Detén el proceso anterior y comprueba la rama antes de usar `queue recover RBX-001 --ticket REFERENCIA`. La recuperación no envía solicitudes. Vuelve a preparar el trabajo desde la rama local con el consumo previo contabilizado. Si se perdió el recibo durante el envío, se reserva todo el presupuesto anterior. Comprueba el uso en el cliente antes de conceder más. Para retirar la declaración usa `team quota --agent codex --state unknown` y repítelo con claude.
