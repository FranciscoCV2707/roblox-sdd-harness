# Conectar el harness a Roblox Studio

Abre una copia local de desarrollo en Windows o macOS. En Studio abre el menú de Assistant, elige **Manage MCP Servers** y habilita **Enable Studio as MCP server**. Ejecuta el CLI en ese mismo equipo con Python nativo. En Windows también puedes usar `py -3`.

```sh
python harness.py studio-mcp tools
python harness.py studio-mcp list
python harness.py studio-mcp state --studio-id ID
```

Sustituye ID por el identificador de la ventana deseada. Puede cambiar al cerrar el lugar. Verifica el lugar y su estado. Usa un solo controlador durante la prueba. El cliente negocia la versión MCP, consulta las firmas que ofrece Studio y exige un identificador explícito incluso con una sola ventana. Si el servidor no ofrece la firma requerida, el comando falla.

```sh
python harness.py studio-mcp play --studio-id ID
python harness.py studio-mcp capture --studio-id ID
python harness.py studio-mcp console --studio-id ID
python harness.py studio-mcp stop --studio-id ID
```

El inicio comprueba mediante Luau fijo en Edit que la simulación esté detenida y los identificadores de lugar y experiencia sean cero. Jugar ejecuta los scripts de la copia. Usa código revisado sin servicios de producción. El cierre de la conexión MCP no garantiza que la simulación haya terminado. Si se agota el plazo, comprueba el estado antes de repetir una acción. Detén solo la prueba iniciada para este fin.

Las capturas PNG o JPEG quedan en `build/`. La consola y la lista de ventanas se imprimen localmente. Revisa cualquier información privada antes de compartirlas. El adaptador no incluye guardado, publicación, selección de servidores remotos ni una consola para enviar código arbitrario. Deshabilita MCP cuando termines.

## Compatibilidad

El cliente usa la configuración oficial de [Studio MCP](https://create.roblox.com/docs/studio/mcp) y [MCP sobre stdio](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports). En Windows invoca el archivo de Roblox en `%LOCALAPPDATA%\Roblox\mcp.bat` y en macOS el ejecutable de la aplicación en `/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP`. No requiere una suscripción de IA. Las pruebas de transporte usan un subproceso de Python que simula respuestas. Falta confirmar las firmas y una partida con una instalación real.
