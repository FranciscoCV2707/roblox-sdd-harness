# Prueba automática con varios clientes de Studio

`multistudio` comprueba si todos los clientes ven el mismo grupo de jugadores y si el servidor conserva el control de un dato replicado. Funciona en una copia local sin publicar con el [puente de Chrrxs](https://github.com/Chrrxs/robloxstudio-mcp). La simulación local con Lune y esta prueba en Studio generan evidencias distintas.

## Plan sin conexión

```sh
python harness.py multistudio --clients 2
```

Este comando describe las comprobaciones sin abrir Studio ni instalar software. Se admiten de dos a ocho clientes. Empieza con dos. Studio abre procesos separados para el servidor y los clientes.

## Preparar una copia

1. En el equipo de Studio instala Node.js 22 o superior, el paquete oficial `@chrrxs/robloxstudio-mcp` **3.7.0** y el plugin de esa misma versión. Usa una instalación de confianza. El harness comprueba el nombre, la versión declarada y la entrada del paquete. El directorio indicado contiene código que Node ejecutará.
2. Abre únicamente una copia local revisada con `PlaceId` y `GameId` iguales a cero. Mantén desconectados los servicios de producción. No ejecutes scripts importados sin revisión. Deja la simulación detenida.
3. Habilita el plugin de Chrrxs en Studio con su configuración local predeterminada. Deja un solo controlador en el puerto 58741. Si otra sesión ya usa ese puerto, ciérrala antes de comenzar. El puente puede reutilizar un servidor previo aunque su configuración sea diferente.
4. Desde la raíz del proyecto consulta los identificadores de las ventanas de edición. Usa el de Chrrxs para esta copia. Es diferente al del [MCP oficial](studio-mcp.md). Si el listado queda vacío, comprueba la versión y la conexión del plugin.

Ejemplo de PowerShell si instalaste el paquete en la carpeta `RobloxTools` de tu usuario.

```powershell
$puente = "$HOME\RobloxTools\node_modules\@chrrxs\robloxstudio-mcp"
.\Roblox.cmd multistudio --list --bridge "$puente"
.\Roblox.cmd multistudio --execute --local-copy --bridge "$puente" --instance-id instance:abc-1ef --clients 2
```

Sustituye el ID de ejemplo por el que acabas de consultar. En otras plataformas cambia `.\Roblox.cmd` por `python3 harness.py` y usa la ruta del paquete instalado en el mismo equipo que Studio. No se usa `npx`, no se descargan dependencias y no se necesitan claves de Open Cloud.

## Comprobar el panel y los perfiles

En una copia equipada con [Fusion u OnyxUI](dashboard18.md) y [ProfileStore temporal](profilestore18.md), añade `--expect-team` a la orden de ejecución.

```powershell
.\Roblox.cmd multistudio --execute --local-copy --bridge "$puente" --instance-id instance:abc-1ef --clients 2 --expect-team
```

Cada cliente debe tener el panel `TeamDashboard`, el botón `TeamToggle` y la etiqueta `TeamCount` con la cantidad real de participantes. Su jugador local debe tener `HarnessProfileMode=mock` y `HarnessProfileStatus=ready`. El sondeo espera hasta ocho segundos por cliente. La prueba falla ante evidencia ausente, incompleta o de otro jugador. El informe muestra cuántos clientes cumplieron estas condiciones en `verified_team_clients`. La comprobación de montaje admite que el panel esté temporalmente oculto por un menú.

## Qué se verifica

| Etapa | Condición para continuar |
| --- | --- |
| Edición | Identificador explícito, una ventana local disponible y ninguna partida de ese grupo en marcha. |
| Inicio | El puente confirma el grupo de la ejecución y los roles esperados. Los sondeos comprueban un marcador único con `StudioTestService:GetTestArgs()`. |
| Servidor | Hay tantas identidades distintas como clientes solicitados. El servidor escribe una marca temporal en ReplicatedStorage. |
| Clientes | Cada cliente ve la lista del servidor y la marca replicada, tiene una identidad diferente y puede modificar su vista local de la marca. |
| Aislamiento | El servidor conserva la lista y la marca original después de las escrituras de los clientes. El sondeo retira la marca. |
| Cierre | El grupo sigue siendo el del inicio. El puente confirma el fin de la prueba y la vuelta a edición local. |

Los sondeos son fijos. La línea de órdenes no admite código Luau. Si una operación queda pendiente, el harness consulta su resultado por ID sin repetir el arranque. Al fallar una comprobación, intenta cerrar solo el grupo iniciado y confirmado para esta prueba. Si el grupo cambió o no se recibió su ID, evita cerrar otra sesión. No solicita el cierre de Studio ni la terminación forzada de procesos.

## Leer el informe

La ejecución genera `build/multistudio/ID.json` con fecha UTC, versión, huella de los sondeos, grupo, etapa, clientes verificados, tiempo y estado del cierre. No conserva identidades de jugadores, textos de consola ni las respuestas completas del puente.

- `passed=true` y `teardown=confirmed` indican que las comprobaciones y el cierre se completaron.
- `passed=false` termina con código de error. Consulta `stage` y `reason`. Si `teardown=unknown`, revisa las ventanas de Studio antes de volver a ejecutar. Una desconexión del transporte puede impedir confirmar la limpieza.
- Una ejecución con éxito cubre identidad y replicación en esa sesión. Siguen pendientes las reglas específicas del juego, guardado persistente, latencia real, controles y rendimiento. El informe no certifica la versión de un archivo de disco ni autoriza su publicación.

Las pruebas del adaptador usan un proceso MCP simulado y un entorno local de Lune. Para repetirlas ejecuta `python -m unittest discover -s tests -p "test_multistudio18.py"`.

Consulta el [contrato de Chrrxs 3.7.0](https://github.com/Chrrxs/robloxstudio-mcp/blob/9c5a4dddb0e2f1ff732be80c00fe5efa4e0997b5/packages/core/src/tools/definitions.ts#L959-L998), la [gestión de ventanas](https://github.com/Chrrxs/robloxstudio-mcp/blob/9c5a4dddb0e2f1ff732be80c00fe5efa4e0997b5/docs/configuration.md#multiplayer-test-windows) y [StudioTestService](https://create.roblox.com/docs/reference/engine/classes/StudioTestService).
