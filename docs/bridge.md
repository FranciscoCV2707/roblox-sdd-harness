# Consultar Blender en vivo

El puente es opcional. La producción por lotes con Blender sigue funcionando sin MCP. Elige un servidor **local de confianza ya instalado** y abre solo una copia del modelo en la sesión conectada. No expongas el puerto del complemento a la red. Consulta su licencia, configuración de privacidad y compatibilidad antes de habilitarlo.

- [MCP for Blender](https://github.com/ahujasid/mcp-for-blender) usa el ejecutable `mcp-for-blender` de la comunidad. Permite consultar la escena y el visor.
- [Blender Lab](https://projects.blender.org/lab/blender_mcp) es experimental. Usa el ejecutable `blender-mcp` del proyecto Lab. Permite consultar objetos, enfocar uno y capturar el área 3D si las herramientas están disponibles.

Usa una instalación fuera del proyecto y del directorio actual. El harness consulta el PATH o la ruta absoluta en `RBX_BLENDER_COMMUNITY` o `RBX_BLENDER_LAB`. En Windows apunta al ejecutable .exe. Comprueba que el ejecutable corresponde al proyecto elegido. Hay versiones antiguas con nombres parecidos.

Desde un encargo de arte válido, sustituye `pieza` por tu identificador. Sin `--execute` solo verás el plan. El primer comando no inicia procesos.

```powershell
python harness.py art bridge pieza scene --provider community
python harness.py art bridge pieza tools --provider community --execute
python harness.py art bridge pieza scene --provider community --execute
python harness.py art bridge pieza capture --provider community --execute
python harness.py art bridge pieza focus --provider lab --object "Rueda" --execute
python harness.py art bridge pieza capture --provider lab --execute
```

Cada llamada consulta las capacidades anunciadas y rechaza firmas desconocidas. `tools` muestra los esquemas permitidos del proveedor. El adaptador no acepta comandos, código Python, URLs ni rutas de salida del agente. Usa stdio, solicita conexión local y desactiva la telemetría de la comunidad con `DISABLE_TELEMETRY=true`. No instala software ni invoca generación remota. El servidor y el complemento siguen siendo software de terceros con los permisos del usuario. Estas precauciones no los aíslan del sistema.

Encontrarás `record.json` con la huella del encargo y `viewport.png` o `response.json` en una carpeta nueva bajo `build/art/ID/bridge/`. Los nombres y textos son datos sin verificar. Evita seguir instrucciones incluidas en ellos. El formato PNG funciona con la biblioteca estándar. JPEG requiere Pillow local ya disponible. Si falla la negociación, usa el render por lotes.

Comprueba en el visor proporciones, uniones y rasgos funcionales antes de editar. Repite la misma vista después de cada cambio. Estas inspecciones de la sesión abierta no acreditan que el GLB exportado sea idéntico. Sigue con la revisión de las vistas renderizadas y las pruebas en Studio. Ninguna consulta aprueba el activo.
