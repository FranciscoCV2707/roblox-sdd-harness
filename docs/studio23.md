# Comparar copias independientes en Studio

El grupo `studio-batch` coordina una o más copias de un experimento de tres a seis variantes y su Final. Utiliza el [MCP oficial de Studio](https://create.roblox.com/docs/studio/mcp) en Windows y macOS. Cada operación se dirige al identificador de una ventana y comprueba un marcador en la copia. Trabaja sobre copias locales sin publicar y mantén un único controlador por ventana. El flujo funciona sin instalar WEPPY ni BloxBot.

## Coordinar agentes y Studio

Si ya usas [BloxBot](https://github.com/paralov/app-bloxbot-ai), consérvalo como cliente alternativo en una copia separada. El harness organiza las sesiones, registra las huellas y dirige las acciones por el MCP oficial. No instala la aplicación, importa credenciales ni se conecta a su servidor interno. Cierra los demás controladores de esa copia antes de iniciar el lote.

Con Claude Code o Codex puedes [consultar una comparación por MCP](mcp.md) cuando el experimento permita compartir su resumen. Para una prueba privada consulta `variants compare` en la terminal. La activación de la consulta de variantes no autoriza el control de Studio.

## Preparar y vincular

Con un experimento llamado `turno`, prepara las copias fuera de la entrega original. La apertura asistida requiere Studio con MCP habilitado. En Windows usa PowerShell desde la raíz del proyecto.

```powershell
.\Roblox.cmd studio-batch prepare turno
.\Roblox.cmd studio-batch open turno --slots a b c
.\Roblox.cmd studio-batch open turno --slots a b c --execute
.\Roblox.cmd studio-batch status turno
```

`prepare` comprueba los originales y agrega una carpeta de identificación en ReplicatedStorage de cada copia de prueba en `build/studio-batch/turno/`. `open` sin ejecución prepara y enumera las copias. Al agregar `--execute`, abre las ventanas una a una, identifica cada archivo y lo vincula tras verificar su marcador. Las ventanas permanecen abiertas. Si hay poca RAM, abre y prueba solo una copia por vez. Para la variante fusionada usa `--slots final`.

También puedes abrir manualmente la copia marcada que devuelve `prepare`. Consulta las ventanas y sustituye el identificador del ejemplo por el real.

```powershell
.\Roblox.cmd studio-mcp list
.\Roblox.cmd studio-batch bind turno a --studio-id ID_REAL
.\Roblox.cmd studio-batch run turno --slots a
.\Roblox.cmd studio-batch run turno --slots a --capture --execute
```

`bind` comprueba la ventana en edición mediante consultas locales. Si se desvincula o reabre el lugar, comprueba el estado de la simulación, detén manualmente cualquier partida pendiente y vuelve a ejecutar `bind` con el ID actual. `studio-batch unbind turno a` libera la asociación sin cerrar la ventana. Un cambio de versión exige preparar y vincular la nueva copia. El marcador vincula la ventana con una copia cuyo archivo se comprueba en disco. No detecta todas las ediciones no guardadas en Studio. Evita cambios manuales, sincronizaciones de Rojo y otros agentes durante las pruebas.

## Prueba secuencial de arranque y captura

```powershell
.\Roblox.cmd studio-batch run turno --slots a b c --play --seconds 6 --capture --camera 30 40 30 0 0 0 --execute
.\Roblox.cmd studio-batch run turno --slots a b c --play --seconds 6 --mobile --capture --camera 30 40 30 0 0 0 --execute
```

Ajusta los seis números al mismo punto de tu mapa. Los tres primeros son la posición de cámara en studs y los otros tres el objetivo. Si se omite `--camera`, se usa la vista actual. `--mobile` emplea el emulador de teléfono y solicita restaurarlo si lo activó el harness. Para comparar con PC, desactiva el emulador antes de la primera vuelta. Usa la misma resolución en las ventanas. Estos pasos requieren soporte del simulador, modelos Edit, Server y Client y captura de pantalla en Studio.

- `run` sin `--execute` comprueba los vínculos en disco y muestra el plan. Si omites `--slots` se requieren todas las ventanas, incluida Final si existe.
- Con `--execute` observa la consola y opcionalmente toma capturas. Solo `--play` inicia y detiene la simulación y solo para propuestas de origen local comprobado del modo completo. Se bloquea Play en XML importados y fusiones que incluyan propuestas externas. Revisa esas fuentes antes de abrirlas por tu cuenta.
- La espera `--seconds` va de 1 a 30. Si el servidor tarda en estar disponible se repite únicamente una sonda de lectura. Tras una desconexión o pérdida del marcador, el lote se interrumpe. Revisa la ventana y el teléfono simulado antes de volver a conectar. No se repite Play ni Stop automáticamente.
- Consulta el informe en `.agent-team/variants/turno/studio-runs/`. Contiene las huellas de los originales y copias, referencias a imágenes locales, una huella de la consola y la cantidad de señales de error. Puede haber mensajes anteriores a la prueba. Limpia la consola antes de cada vuelta y revisa en Studio cualquier aviso. Evita compartir las imágenes privadas.
- Un arranque observado no acredita diversión, pruebas multijugador ni aprobación comercial. Registra por separado la evidencia y las sesiones humanas con [variants](variantes19.md).

## Diagnóstico opcional de WEPPY Basic

Para quien ya tenga el [paquete y el plugin de WEPPY](https://github.com/hope1026/weppy-roblox-mcp) instalados, usa Node.js 22+ y versiones compatibles. El adaptador acepta el manifiesto de una instalación local de `@weppy/roblox-mcp` 2.x y su entrada JavaScript. No descarga ni distribuye el paquete. Sustituye la ruta de ejemplo.

```powershell
$pkg = "C:\herramientas\node_modules\@weppy\roblox-mcp\package.json"
.\Roblox.cmd studio-batch weppy --manifest $pkg
.\Roblox.cmd studio-batch weppy --manifest $pkg --connect
.\Roblox.cmd studio-batch weppy --manifest $pkg --client codex
.\Roblox.cmd studio-batch weppy --manifest $pkg --client claude
```

La primera orden verifica los archivos y calcula la huella. `--connect` ejecuta la instalación local indicada y consulta las herramientas y `system_info` con la acción gratuita `connection`. El resultado solo incluye la versión, los nombres conocidos disponibles y el recuento de clientes cuando se puede determinar. La presencia de una herramienta no demuestra que tengas licencia de todas sus acciones.

`--client` imprime una entrada TOML para Codex o JSON para Claude Code. Combínala con [tu configuración local](mcp.md). Expone exclusivamente `weppy_status` sin parámetros. Se verifica la huella del manifiesto y del archivo de entrada antes de lanzar el proveedor. Regenera la configuración al actualizarlo. El conector solicita `ENABLE_TELEMETRY=false` y evita pasar las claves de entorno del proyecto. El modo confidencial del proyecto bloquea la conexión. Revisa la instalación y sus dependencias antes de ejecutarla. El harness no controla las conexiones propias del programa de terceros ni los ajustes de otros clientes.

El diagnóstico es independiente de la ejecución oficial de Studio. Evita activar simultáneamente varios controladores o sincronizadores en el mismo lugar. El harness no usa herramientas de escritura, compras, publicaciones, servicios Pro ni el servidor interno de BloxBot en esta ruta.
