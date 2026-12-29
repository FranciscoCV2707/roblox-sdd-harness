# Recibir un juego de RoPilot o Rebirth desde Studio

En un torneo de diversidad, cada plaza de Studio en espera puede empezar con un archivo `.rbxlx` vacío, sin scripts ni contenido del juego base. El harness prepara el archivo, comprueba la ventana y recoge la propuesta para compararla. En el modo autónomo y en proyectos confidenciales, esta ruta está desactivada.

## Abrir la copia de una plaza

En Windows o macOS, habilita el [MCP oficial de Studio](https://create.roblox.com/docs/studio/mcp). Reserva una ventana en la pantalla de inicio. Mantén las otras ventanas con tu trabajo abiertas y sin cambios. En estos ejemplos sustituye `demo` y `f` por el ID y la plaza en espera. En macOS usa `python3 harness.py` en lugar de `.\Roblox.cmd`.

```powershell
.\Roblox.cmd studio-batch draft demo f
.\Roblox.cmd studio-mcp list
.\Roblox.cmd studio-batch draft demo f --open --studio-id ID_INICIO --execute
```

La primera orden devuelve la ruta `file` dentro de `.agent-team/tournaments/demo/studio/`. Sin `--execute`, el harness solo prepara o consulta el registro local. Al abrir la copia, verifica que el resultado diga `phase: open`. Usa el valor de `studio_id` de **esa respuesta** en los pasos siguientes. El identificador puede cambiar al abrir el archivo.

## Encargar y recibir el juego

**RoPilot** puede editar una copia de su plaza, por ejemplo `e` en el torneo de seis. Al usar el [puente del torneo](connect24.md) con el identificador de la ventana correspondiente, permite que el cliente confirme el fin con `tournament_finish` y evita repetir el guardado.

**Rebirth** requiere a la persona que controla el plugin. Comprueba [el presupuesto y los prompts disponibles](rebirth.md). Si confirmas el cupo incluido y los cargos adicionales desactivados, reserva un único encargo para esta plaza.

```powershell
.\Roblox.cmd rebirth status
.\Roblox.cmd tournament task demo f --included --no-overage --execute
```

Copia el texto de `brief` en el plugin de la ventana verificada. Espera a que termine y revisa la propuesta. El harness no inicia sesión ni opera la interfaz del plugin. Si no hay cupo suficiente, omite el encargo y usa el reemplazo local del torneo.

Conserva la carpeta `SDD24_…` en ReplicatedStorage y deja la ventana en edición. Evita guardar con otro nombre, iniciar una simulación o conectar otro controlador a la misma copia. Nunca autorices un gasto para completar el torneo.

Si terminaste de editar y el cliente **aún no entregó** la propuesta, confirma el fin, guarda y reanuda el torneo con una sola orden.

```powershell
.\Roblox.cmd tournament resume demo --finish f --studio-id ID_EDICION --execute
```

También puedes separar el guardado y la reanudación. Elige una sola de las dos rutas.

```powershell
.\Roblox.cmd studio-batch draft demo f --save --studio-id ID_EDICION --finished --execute
```

El harness comprueba el turno, archivo, ventana y marcador. Guarda en la misma copia local, quita el marcador de la entrega, revisa posibles secretos y compila los scripts con Lune sin ejecutarlos. Conserva el original y crea `inbox/f.rbxlx` de forma atómica. Si ya hay otro archivo en ese destino, lo preserva. Si el coordinador dejó de esperar y aún falta recoger la entrega, reanuda el torneo.

```powershell
.\Roblox.cmd tournament resume demo
```

## Si se interrumpe Studio

Una desconexión no dispara otro intento de apertura o guardado. Si Studio no ofrece las herramientas compatibles o ya guardaste la propuesta, verifica la ruta `file`, termina de guardar el XML en esa misma copia y recupera desde disco. Se exige el marcador del turno y se aplican los mismos controles de entrega.

```powershell
.\Roblox.cmd studio-batch draft demo f --recover --finished --execute
.\Roblox.cmd tournament resume demo
```

Este flujo no cierra ventanas, ejecuta juegos, publica versiones ni aprueba derechos de uso. Revisa los scripts de terceros antes de probarlos. Para ensayos de variantes locales consulta [las pruebas por lotes](studio23.md).
