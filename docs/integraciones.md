# Equipos de IA y modelado opcional

Para una primera partida basta con la [prueba de Studio](ejemplo.md). Elige esta guía cuando quieras repartir trabajo o producir recursos. Los comandos parten de la raíz del proyecto. En Windows puedes usar `py -3` en lugar de `python`, y en Linux, `python3`.

## Preparar una tarea con tus cuatro clientes

```sh
python harness.py status
python harness.py brief RBX-001 --agent claude
python harness.py brief RBX-001 --agent codex
python harness.py brief RBX-001 --agent opencode
python harness.py brief RBX-001 --agent antigravity
```

Elige un encargo, revisa su contenido y entrégalo en la sesión del cliente correspondiente. Generar el texto es local. Enviarlo al cliente consume cuota y puede compartir código con su proveedor. La plantilla incluye un modo automático con admisión por suscripción para Claude y Codex. Usa la entrega manual para OpenCode Go y Antigravity con los ajustes de tu plan. Evita activar el modo externo si buscas mantener el costo actual.

| Cliente | Antes de enviar el encargo |
| --- | --- |
| [Claude Code](https://support.claude.com/es/articles/11145838-usa-claude-code-con-tu-plan-pro-max-o-ultra) | Comprueba tu cuenta Max con `claude auth status`. Deja sin definir `ANTHROPIC_API_KEY` en esa terminal y desactiva el uso extra. |
| [Codex](https://help.openai.com/es-419/articles/11369540-using-codex-with-your-chatgpt-plan) | Comprueba con `codex login status` que usas ChatGPT y revisa `/status`. Evita la facturación por API y las recargas automáticas. |
| [OpenCode Go](https://opencode.ai/docs/console/go/) | Selecciona Go con `/connect`, elige un modelo incluido de `opencode-go/` y desactiva **Use balance** para detenerte al agotar la cuota. |
| [Antigravity](https://antigravity.google/docs/plans/) | En la CLI `agy`, abre `/config` y desactiva **Use AI Credits**. En la aplicación revisa **Enable AI credit overages** y evita asociar una clave por consumo. |

Si un plan no muestra claramente la cuota disponible, pausa las solicitudes. El repositorio carece de control sobre los cargos de un cliente que abras por tu cuenta.

## Usar Herdr

Instala una [versión estable de Herdr](https://github.com/herdrdev/herdr/releases) y verifica que `herdr --version` funcione. Para sesiones manuales, Herdr admite [Windows nativo](https://herdr.dev/tui/docs/windows-beta/) y Linux. Para el coordinador Bash usa Linux o WSL con Git, Python, Herdr y los clientes instalados en ese mismo entorno. Mantén Studio y su cliente MCP juntos en Windows o macOS.

### Sesiones manuales

Ejecuta `herdr --session roblox` y abre los clientes en paneles distintos. Asigna una sola persona o agente por conjunto de archivos. Una sesión puede mantener procesos vivos al cerrar la interfaz. Para consultar los estados desde otra terminal usa lo siguiente.

```sh
python tools/integrations/herdr_status.py --session roblox
```

El [adaptador](../tools/integrations/herdr_status.py) consulta `herdr agent list` y muestra solo los recuentos de toda la sesión, incluidos otros proyectos en ella. Omite rutas, títulos y conversaciones. Sin `--session` usa el contexto predeterminado de Herdr. El código de salida 2 indica argumentos o instalación incorrectos, 3 un fallo de consulta y 4 un formato desconocido. El estado `done` describe el panel. Para acreditar el trabajo revisa el diff, el informe y las pruebas.

Para mejorar la detección, consulta `herdr integration status`. Los [hooks opcionales](https://herdr.dev/tui/docs/integrations/) modifican la configuración del cliente. Revisa los cambios antes de usar `herdr integration install` seguido de `claude`, `codex`, `opencode` o `antigravity-cli`. Ese último identificador corresponde al ejecutable `agy`. Puedes retirarlos con `herdr integration uninstall` y el mismo identificador.

### Coordinador de la plantilla

Desde la copia principal, con al menos un commit local, comprueba el estado antes de lanzar rondas.

```bash
bash scripts/harness team doctor
bash scripts/harness team quota
bash scripts/harness team resources
bash scripts/harness team plan
```

1. Si aún no tienes `.claude/agent-team.md`, créalo con `bash scripts/harness team propose`. Revisa la configuración y los permisos. Para probar con poca RAM, elige Claude y Codex, configura `max_parallel` en 1 y conserva la revisión independiente. El titular marca la aprobación con fecha.
2. Revisa la cuota real y los [controles de suscripción](providers.md). Solo cuando confirmes la cobertura de ambos clientes, puedes declarar un intervalo corto mediante `bash scripts/harness team quota claude included 30` y `bash scripts/harness team quota codex included 30`. Son 30 minutos de vigencia de tu declaración compartida entre proyectos. El proveedor sigue determinando el límite real.
3. En el [ejemplo de plataformas](ejemplo.md), el coordinador usa el nombre `ruta-de-islas` de [feature_list.json](../feature_list.json) para la tarea `RBX-001`. Revisa los [requisitos y la aprobación](specs.md), guarda los cambios en Git y comprueba que `team plan` indique que puede empezar.
4. Para iniciar **solo esa implementación**, ejecuta `bash scripts/harness team start ruta-de-islas claude`. Consulta `bash scripts/harness team status`. Al terminar, pide revisión con `bash scripts/harness team review ruta-de-islas codex`. Estos lanzamientos sí consumen cuota. Revisa los resultados antes de integrar.
5. Para una cola aprobada, `bash scripts/harness team run` puede lanzar otras tareas elegibles, pedir correcciones e integrar cambios en la rama local. Consulta [operación y recuperación](team-operations.md) antes de usarlo. Si el estado es incierto, revisa `team status` y los paneles antes de reintentar. Usa `bash scripts/harness team stop ruta-de-islas` para solicitar la pausa.

El coordinador puede crear su propia sesión fuera de Herdr. Para seguir el trabajo de esa sesión usa `bash scripts/harness status --json`. La sesión manual llamada `roblox` es independiente.

## Roblox Studio MCP

El [servidor oficial de Studio](https://create.roblox.com/docs/studio/mcp) funciona localmente. Prueba una sola conexión al principio, con una copia sin datos de producción. Un cliente conectado puede modificar lugares accesibles desde tu cuenta.

1. En Studio abre **Assistant → … → Settings → MCP Servers** y activa **Enable Studio as MCP server**.
2. Elige un cliente con el [complemento de Roblox](https://github.com/Roblox/roblox-studio-agent-plugin). En Claude Code, abre `/plugin` e instala Roblox Studio. Para Codex CLI ejecuta `codex plugin marketplace add Roblox/roblox-studio-agent-plugin`, usa `/plugins` para instalarlo y habilita **ChatGPT (codex)** en **Quick Connect** de Studio. Inicia una sesión nueva.
3. Verifica la conexión con `/mcp` en Claude o `codex mcp list`. Primero pide una comprobación de lectura.

> Lista las ventanas con list_roblox_studios y devuelve nombre, identificador de sesión e identificador del lugar. Si hay varias, espera mi selección. Usa get_studio_state con el studio_id elegido. Detente sin editar ni ejecutar código.

Mantén los archivos de Rojo como fuente de los scripts sincronizados. Para una prueba autorizada, pide el [recorrido de aceptación](aceptacion.md), confirma que se detenga la simulación y revisa la consola. Mantén desactivadas las acciones de publicación, compras y subidas. Desactiva MCP al terminar.

## Modelos 3D

La [PC beige](arte.md) puede generarse con Python. Como segunda opción, esta plantilla incluye un switch paramétrico para [Bob](https://github.com/Bndrwe/bob).

![Switch de seis puertos, generado con Bob](../tools/integrations/switch.png)

El [GLB listo para inspección](../tools/integrations/switch.glb) contiene 808 triángulos y nueve mallas. Para producir variantes, usa la [versión 1.1.1](https://github.com/Bndrwe/bob/releases/tag/v1.1.1) de Linux x86-64 o WSL. Verifica el SHA-256 de la descarga, coloca el ejecutable como `bob` en el PATH y ejecuta en Bash.

```bash
mkdir -p build
bob eval --json --scene --set ports=6 --out build/switch.glb --render build/switch.png tools/integrations/switch.pipe
```

Prueba con 4, 6 o 12 puertos. Conserva `--scene` para exportar todas las piezas. El modelo usa metros. Comprueba el tamaño, los materiales y la orientación en el importador. Al importar con Blender, selecciona solo las mallas si deseas excluir luces y cámara. El switch es una decoración opcional y se entrega separado del escenario.

El complemento comunitario [MCP for Blender](https://github.com/ahujasid/mcp-for-blender) permite ejecutar Python en Blender. Si lo habilitas, trabaja en una copia, limita la conexión a localhost, revisa cada ejecución y deja apagados los servicios de generación externos. El ajuste `DISABLE_TELEMETRY=true` desactiva la telemetría del servidor. El exportador de esta plantilla funciona sin ese complemento.

### Cobertura de la entrega

Se generaron las variantes de Bob de 4, 6 y 12 puertos en Linux. Los tests de Python verifican la estructura y el presupuesto del GLB de seis puertos y simulan las respuestas de Herdr. Para aceptar una instalación local comprueba el recuento abriendo un cliente en un panel, confirma la identidad del lugar por MCP y ejecuta una partida en Studio. Estos pasos requieren tu entorno.
