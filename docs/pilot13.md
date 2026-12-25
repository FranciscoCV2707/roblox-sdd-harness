# Probar una partida continua con controles

El piloto usa una copia local numerada de una partida de `produce`. Conserva el lugar original, prepara los scripts de ensayo fuera del proyecto entregable y deja las ventas desactivadas. El resultado solo acredita el recorrido declarado. Los proyectos de campañas con portales siguen utilizando [playtest](playtest.md).

## En Windows

Actualiza Studio, inicia sesión y activa [MCP local](studio-mcp.md). Evita sincronizar Rojo durante las pruebas. Desde la raíz del repositorio en PowerShell, con un diseño de cuatro jugadores, puedes utilizar

```powershell
$juego = .\Roblox.cmd produce --query "Restaurante cooperativo para 4 jugadores" | ConvertFrom-Json
.\Roblox.cmd pilot13 $juego.place --genre restaurant --players 2 --execute
.\Roblox.cmd pilot13 $juego.place --genre restaurant --mobile --execute
```

Indica el género de la receta, `restaurant`, `tycoon` o `horror`. Si omites `--execute`, solo se prepara la copia y la ruta de prueba. En un proyecto de un jugador omite `--players`. El parámetro respeta la capacidad declarada. De 2 a 8 solicita un recorrido solo y otro con **dos clientes**. Queda pendiente ensayar la capacidad máxima si el diseño admite más.

El lanzador local de Windows o macOS abre la copia en Studio y selecciona únicamente el nombre o archivo de esa sesión. Verifica un identificador aleatorio dentro del lugar y los identificadores locales de Roblox antes de iniciar la simulación. Si el servidor MCP no informa el nombre ni el archivo, hay ventanas duplicadas, el usuario cerró sesión o falla la selección, revisa las ventanas y vuelve a intentar. La copia queda disponible para inspección. Cierra esa ventana sin guardar al terminar. En Linux puedes preparar la copia y ejecutar las pruebas locales. Para observar una partida abre el proyecto en una máquina con Studio y vuelve a ejecutar el comando.

## Qué comprueba

Los participantes pulsan Jugar. Para cada interacción el avatar sigue una ruta de navegación, se acerca a la estación y usa entradas virtuales. La reserva cenital usa los botones de grupo y mesa. El servidor verifica un avance por acción, la victoria de los participantes en la misma ronda y el total del objetivo. Cada cliente confirma el HUD, el panel final, entradas, fotogramas y tiempos. Se exige una media de 24 FPS por cliente, al menos 30 fotogramas y cero errores registrados con tipo MessageError. El piloto guarda una captura final en la prueba individual.

| Modo | Recorrido de prueba |
| --- | --- |
| Restaurante | Reservar la primera mesa desde arriba, tomar la orden, cocinar, servir y cobrar. Repetir hasta cumplir la meta. |
| Centro de datos | Montar dos racks, esperar ingresos, contratar al técnico, ampliar y completar las instalaciones. |
| Terror | Recuperar los tres fusibles, activar el panel y llegar a la salida. |

La segunda partida usa StudioTestService para alternar turnos entre dos clientes de escritorio. La opción `--mobile` prueba entradas táctiles en un teléfono emulado durante el recorrido individual. El controlador restaura el dispositivo si inició la emulación. La disponibilidad de las funciones depende de la versión y los permisos de Studio.

## Cómo interpretar el resultado

El comando guarda el último intento por perfil en `build/pilot13/<huella>/<perfil>/result.json`. Los registros y capturas se quedan en el equipo. No compartas imágenes con datos personales. Una ejecución nueva invalida el resultado anterior de ese perfil aunque se interrumpa. Cambiar la partida, la copia, el controlador o la captura invalida la comprobación de evidencia.

- `pending` indica que la partida sigue sin comprobarse.
- `failed` conserva el error. Si el segundo recorrido falla, el resultado individual queda visible y la prueba completa sigue pendiente de superar.
- `observed` acredita ambos recorridos solicitados o el individual si así se configuró.

Reserva pruebas aparte para mando, arrastre directo, encargos secundarios, dos acciones simultáneas, desconexión, guardado entre servidores, dispositivos físicos, verificación comercial y revisión artística. Las pruebas locales automatizadas ejecutan los pilotos y reglas Luau con dobles de Studio. Sus resultados no acreditan una sesión de Studio.
