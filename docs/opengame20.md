# OpenGame y ensayo local de controles

Usa `python harness.py opengame status` para ver el alcance de la integración. El comando no busca ejecutables ni abre procesos. En Windows puedes sustituir `python harness.py` por `.\Roblox.cmd`.

## Probar una ventana de reacción sin instalar OpenGame

```powershell
.\Roblox.cmd opengame prototype --window-ms 900 --rounds 8
```

Abre el archivo `build/opengame/pulso-8-900.html` en tu navegador. El ejemplo Pulso usa un panel que cambia de texto y color. Tócalo o pulsa espacio cuando aparezca «¡Ya!». Adelantarse o dejar pasar la señal consume un intento. La página calcula los aciertos y el tiempo promedio de las respuestas correctas. Si cambias de pestaña, reinicia la serie para evitar tiempos alterados.

1. Prueba con teclado y pantalla táctil. Anota los resultados por dispositivo.
2. Compara con `--window-ms 650` conservando el número de intentos. Revisa si la señal y la respuesta siguen siendo legibles.
3. Usa esas observaciones para ajustar tu propia interfaz en Luau. Repite la prueba en Roblox Studio con los dispositivos y la cámara del juego.

Elige entre 3 y 30 intentos y entre 250 y 5000 milisegundos. Los mismos parámetros producen el mismo archivo. Si lo editaste, el harness lo conserva y detiene la generación para ese nombre. El HTML funciona sin conexión y sin cuenta. No incluye archivos del proyecto, no conserva puntuaciones al recargar y no carga contenido externo. Puedes usarlo en modo confidencial.

Pulso es un prototipo propio del harness para navegador. Los resultados miden esta interacción web. No certifican el rendimiento del juego en Roblox, su multijugador ni una sesión de Studio.

## Comprobar una instalación local de OpenGame

La [guía del proyecto](https://github.com/nexu-io/opengame/blob/main/docs/opengame-setup.md) describe el servidor `mcp.ts`. El diagnóstico requiere una copia local de confianza. No instala ni actualiza paquetes. OpenGame admite Node desde 22.18, pero el diagnóstico exige **Node 25 o posterior** porque [Node añadió en la versión 25 el bloqueo de red con permisos](https://nodejs.org/api/cli.html#--allow-net). Utiliza una versión con mantenimiento vigente.

Revisa el ejecutable y la carpeta de OpenGame antes de conceder `--allow-start`. Coloca ambas fuera del proyecto y usa rutas absolutas locales, sin enlaces, comas ni asteriscos. Elige una copia limpia, sin credenciales, sin juegos privados y sin enlaces internos hacia datos personales. Los permisos de Node reducen el acceso del programa. Ejecuta únicamente software de confianza.

```powershell
.\Roblox.cmd opengame probe --checkout "C:\Herramientas\opengame" --node "C:\Program Files\nodejs\node.exe" --allow-start --guide gates
```

En Linux o macOS usa las rutas reales de tu instalación.

```sh
python3 harness.py opengame probe --checkout /opt/opengame --node /usr/bin/node --allow-start
```

El cliente negocia MCP por entrada y salida estándar, consulta `tools/list` y cierra el proceso. Reconoce los nombres actuales `opendesign_*` y los anteriores `openmotion_game_*`. `tool_count` cuenta el catálogo completo. `tools` solo muestra nombres conocidos. `connected=true` confirma que la sesión respondió correctamente. El diagnóstico deja `identity_verified=false` porque el nombre anunciado por el servidor no autentica su procedencia.

Con `--guide` se solicita un recurso de documentación a través de `resources/read`. Elige `brief`, `controls`, `craft`, `gates`, `review` o `design`. El harness contrasta el SHA-256 del contenido con la huella anunciada y devuelve únicamente la URI fija, los bytes y la huella. Sirve para detectar cambios de guía entre ensayos. No se importan instrucciones ni se ejecutan herramientas del catálogo. Una huella coincidente no implica aprobación del contenido.

El proceso usa una carpeta de datos temporal independiente, desactiva telemetría y actualizaciones, y no hereda claves de proveedor. Node recibe permisos para leer la copia de OpenGame y leer y escribir en la carpeta temporal. Se omiten permisos de red y de creación de subprocesos. El diagnóstico se bloquea en proyectos confidenciales. Se detiene tras 15 segundos o al superar 2 MiB de respuestas, ocho páginas o 256 herramientas. Ante un fallo comprueba la instalación y los permisos. Si falta una guía, prueba el diagnóstico básico.

El harness no conecta cuentas ni solicita generación, publicación o pruebas de pago. Para flujos independientes, [OpenGame](https://open-design.ai/open-game/) usa tecnología web y sus servicios externos pueden consumir créditos. Mantén separados los prototipos web, las entregas de Rojo y las [pruebas de Roblox Studio](mcp.md).

## Prueba de compatibilidad

En Linux x64, con Node 26.11.1 y [OpenGame 8b497f8](https://github.com/nexu-io/opengame/tree/8b497f8fa76efedcfa763bd20bb793b12366e5a9), el diagnóstico negoció MCP `2025-11-25` con el servidor real. Recibió 15 herramientas, mostró seis nombres conocidos y verificó las seis guías. Esta revisión permitió esas consultas sin instalar paquetes npm. El catálogo puede cambiar entre revisiones. El ensayo no incluyó creación de proyectos, publicación ni llamadas a modelos.

### Conservar una guía para revisión

Añade `--save-guide` a la orden `probe` junto con `--guide`. Además de comprobar la integridad de la respuesta, se exige que el documento coincida con la versión de referencia de OpenGame indicada arriba. Un resultado `pinned=false` permite el diagnóstico y bloquea el guardado. La copia se guarda en `build/opengame/` como texto sin ejecutar, con su huella en el nombre. El harness conserva las ediciones locales y mantiene estas referencias fuera del selector automático y de los encargos de Herdr.
