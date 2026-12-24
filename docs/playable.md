# Prototipos jugables de referencia

Los tres planes de ejemplo incluyen mecánicas, HUD y una escena de piezas propias. La instalación es local y determinista. No envía encargos a agentes, instala modelos externos, ofrece compras ni publica el juego.

## Crear una copia para probar

Ejemplo en PowerShell desde la raíz del harness. Para probar los otros planes cambia el nombre de la carpeta de destino y el archivo de diseño. En Linux puedes sustituir el lanzador por `python3 harness.py`.

```powershell
.\Roblox.cmd new ..\Faro --plan examples/plans/cooperativo.json
cd ..\Faro
.\Roblox.cmd plan check
.\Roblox.cmd playable --json
```

Revisa el plan, las especificaciones y los archivos indicados en la vista previa. Para instalar el ejemplo completo en esa copia nueva, el titular sustituye HUELLA en ambos comandos por la huella completa del plan que ha revisado.

```powershell
.\Roblox.cmd plan approve --digest HUELLA
.\Roblox.cmd playable --apply --digest HUELLA
.\Roblox.cmd setup
.\Roblox.cmd verify
```

Si ya tienes las herramientas verificadas en esta copia puedes omitir `setup`. Abre `build/game.rbxlx` en Studio y ejecuta **Jugar**. Para Faro inicia un servidor de prueba con dos clientes. Revisa los casos de `delivery matrix`. La instalación deja pendientes las tareas y las observaciones en Studio. Las aprobaciones de especificaciones, el cierre de tareas y la evaluación de rendimiento siguen su proceso habitual.

| Plan | Controles y meta | Casos en Lune |
| --- | --- | --- |
| `obby.json` | Salta entre las cinco islas, toca cada faro en orden y pulsa **Repetir** al terminar. Una caída devuelve al último punto. Se admiten hasta ocho corredores. | Orden, aislamiento y mejor vuelta. |
| `cooperativo.json` | En dos clientes, elige tu símbolo y pulsa **Enviar pista**. Selecciona el símbolo recibido en el otro panel y confirma en un intervalo de cinco segundos. Repitan tres veces y voten **Revancha**. | Plazas, símbolos, caducidad, intentos antiguos y votos. |
| `creativo.json` | En un cliente, acepta el aviso, selecciona material y casilla. Confirma la previsualización con **Colocar**. Puedes deshacer, borrar o pausar la panorámica. Arrastra desde fuera del tablero para girar. La obra se descarta al salir. | Propiedad, límites, historial de 20 cambios y modos de edición. |

Las huellas se fijan en `tools/rbx/playable.py`. El instalador se detiene si cambia el plan, si el proyecto base ha sido editado o si lo ejecutas por segunda vez. Para diseños propios usa el flujo de desarrollo por especificación. Los ejemplos pueden servir como material de referencia sin asignar sus resultados de pruebas a un diseño distinto.

## Reproducción local y límites

Las pruebas puras se pueden repetir con Lune sin abrir Studio. Por ejemplo, `lune run tools/playable/cooperativo/Specs.luau`. En cada juego instalado el comando `verify` integra estas pruebas con la prueba de base y compila los scripts mediante Rojo. Los servidores indican el escenario y el arranque en los atributos `HarnessScenario` y `HarnessReady` de Workspace. La interfaz se llama `HarnessUI`.

La prueba automática de reglas no reproduce el motor físico, los controles táctiles, el mando ni una sesión con varios clientes. Verifica los presupuestos de rendimiento indicados en cada plan, la legibilidad de iconos y el comportamiento tras desconexión en los dispositivos de destino. Ajusta los cupos del servidor en tu configuración de Roblox antes de cualquier despliegue.
