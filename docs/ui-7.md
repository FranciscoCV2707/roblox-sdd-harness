# Taller de interfaces por juego

## 6.2.0 · Dirección artística

Ejecuta `python harness.py ui direction --from-plan` en un proyecto con género, visión o arte definidos. Para explorar sin plan usa `python harness.py ui direction --prompt "RPG de exploración en primera persona para teléfono y mando"`. En Windows puedes sustituir `python harness.py` por `.\Roblox.cmd`.

El análisis aplica reglas locales a la descripción, género, arte, audiencia, controles y ciclo del juego. El resultado propone ritmo, áreas reservadas, pantallas, familias tipográficas y pautas de composición. Si el juego combina géneros, fija una base con `--family journal`, `orbit`, `shadow`, `sport`, `arcade`, `classic`, `kitchen`, `tycoon` o `terminal`. Las referencias `--reference assets/guia.png` se identifican por huella y dimensiones. El [análisis local de color y composición](ui26.md) orienta la paleta y la distribución. Usa solo material autorizado y registra permisos antes de monetizar. La dirección es una sugerencia y no firma el plan ni envía el texto a un proveedor.

## 6.3.0 · Composición y migración

```powershell
.\Roblox.cmd ui compose viaje --prompt "Exploración, menú, HUD, mapa, inventario, misiones y ajustes"
.\Roblox.cmd ui build viaje --studio
.\Roblox.cmd ui compose cabina --source viaje --family orbit --theme orbita --layout inventory=radial
```

El diseño queda en `ui/ID/ui.json`. Para migrar indica el identificador de destino primero y el anterior en `--source`. El original queda intacto. Se conservan los contratos de navegación, valores y eventos. La versión 2 del formato añade `style` y admite panel, hud, grid, split, radial, rail, track, map, dialogue, tree, carousel y hotbar. El diseño de cada pantalla puede cambiarse por separado. Los elementos se distribuyen visualmente y las relaciones entre objetos, las compras o el estado de una misión siguen a cargo del juego. Los datos iniciales son de ejemplo.

## 6.4.0 · Identidad y estilos

Abre el HTML de `ui build viaje` para explorar el diseño de formato 2. Cambia los atributos de `style` y `theme` en la fuente y vuelve a compilar. Las nueve familias admiten variaciones propias. La familia arcade exporta iconos de píxel.

`python harness.py ui kit viaje --studio` genera un atlas verificado de los símbolos utilizados con cuatro estados, un manifiesto de huellas y un modelo `theme.rbxmx` con 13 atributos en un StyleSheet. Sin Rojo omite `--studio`. Puedes importar el modelo junto a tus hojas de diseño y vincular los atributos en el [editor de estilos](https://create.roblox.com/docs/ui/styling/editor). El LocalScript usa la misma fuente JSON y funciona por separado. Los cambios manuales a la hoja en Studio no se sincronizan de vuelta. Los recursos externos requieren revisión en `rights check`.

[Usar el editor sin conexión](ui-workbench.md) · [Consultar las distribuciones del cliente](ui-runtime.md)

## 6.5.0 · Adaptación y movimiento

`ui check ID` estima las columnas y el espacio ocupado en doce áreas, registra rutas desde el inicio, prueba textos un 35 % más largos y señala menús extensos o primeras acciones ocultas. Estas estimaciones son independientes de la medida del motor. El cliente recompone la pantalla según el texto, el foco y el tipo de entrada. Admite arrastre opcional, vistas 3D de objetos propios y montaje sobre piezas. Consulta [controles y preferencias](ui-runtime.md).

## 6.6.0 · Estados y confirmación

Los diseños de formato 2 incluyen los módulos UIStates y UIRequests. Valida estados de espera, fallos y duplicados con `ui simulate ID`. Lee [cómo conectarlos](ui-states.md). La copia de Studio continúa aislada y no invoca el servidor de tu juego.

## 6.7.0 · Composiciones con Herdr

Ejecuta `ui team viaje --screen inventory` para preparar dos encargos breves. Puedes pasarlos manualmente a OpenCode o Antigravity. `ui team viaje --execute` solicita dos composiciones a sesiones existentes de Codex y Claude Code en Herdr. Se requiere un proyecto Git con plan aprobado, cuota incluida vigente declarada en el coordinador y capacidad para dos paneles. Consulta [la configuración](integraciones.md). La previsualización no abre sesiones.

Cada panel puede elegir una distribución permitida por pantalla y recibe solo estructura, títulos y familia. Un ticket se usa una vez. El proceso verifica los datos de salida, descarta diseños equivalentes y completa con variantes locales si se repiten. El límite de `--budget` se verifica antes del envío con una estimación y al recibir la respuesta con el consumo comunicado. No es un límite de facturación del proveedor. Desactiva recargas y excedentes en cada cuenta. Si una operación falla revisa build/ui/team antes de repetir. El modo local no necesita cuotas.

## 6.8.0 · Recorridos en Studio

Usa `ui tour viaje --input keyboard --steps go-inventory inspect-key return` para preparar una prueba. Para ejecutarla se requiere el servidor MCP de Studio y la copia local identificada. Puedes comparar evidencias equivalentes y probar diferentes condiciones de luz. Consulta [recorridos, capturas y límites](ui-tour.md).

## 6.9.0 · Correcciones, memoria y crítica independiente

`ui refine viaje --rounds 2 --studio` compara una copia con el original y ensaya hasta dos reparaciones de contraste, densidad, espacio y distribución. Conserva únicamente avances sin nuevos bloqueos. En `ui remember viaje --decision prefer --note "Conservar el mapa lateral"` usa `--design build/ui/…/design.json` si quieres recordar una variante. Usa `avoid` para descartarla. El archivo local ui/ID/preferences.json guarda la razón y la firma estructural. Cambiar el plan o las acciones invalida la memoria.

El indicador técnico comienza en 100 y resta penalizaciones por obstáculos de lectura o navegación. Un bloqueo deja el resultado en cero. No mide belleza ni concede aprobación. Consulta [evaluación de capturas sin autor](ui-blind.md) para revisar alternativas después de probarlas en Studio.

## 7.0.0 · Producción autónoma

La ruta más rápida en Windows es abrir la terminal en la raíz y escribir lo siguiente. En Linux y macOS cambia `.\Roblox.cmd` por `python3 harness.py`. La compilación local para Studio requiere Rojo. La prueba de estados requiere Lune. Sin esas herramientas omite `--studio` y conserva el editor HTML y el código generado. El programa no las descarga.

```powershell
.\Roblox.cmd ui production viaje --prompt "Menú, HUD, inventario, mapa, misiones y ajustes de exploración" --title "Brújula de Ámbar" --autonomous --studio
```

Si ya existe un diseño en `ui/viaje/ui.json` se conserva como entrada. Para iniciar otro proyecto desde el plan escribe lo siguiente.

```powershell
.\Roblox.cmd ui production --from-plan --autonomous --variants 3 --quality 90 --all-devices --no-extra-cost --studio
```

El identificador predeterminado es `interfaz`. La descripción se interpreta con reglas y las fuentes permanecen intactas. Usa `--screens menu hud inventory settings` si quieres controlar la selección inicial. Para un género fuera del catálogo usa un JSON propio, importa el formato 1 o 2 con `ui init ID --design RUTA` y ejecuta `ui production ID`. Las etiquetas iniciales de objetos, objetivos y saldos son ejemplos. Sustitúyelas con datos del juego. La herramienta nunca da por aprobado un plan nuevo.

### Qué revisar

1. Abre `board` para comparar las propuestas. Entra a los editores, usa el selector de tamaños y revisa el recorrido con y sin color. Los doce tamaños siempre se calculan. `--all-devices` lo deja explícito.
2. Consulta `selected`, `report` y cada `audit.json`. Se comparan entre una y tres composiciones sin usar el autor, la paleta o el texto como prueba de diversidad. Se ensayan hasta dos reparaciones por opción. Los rechazos registrados y fallos bloqueantes impiden que se sugiera esa opción. La mejor alternativa aceptable queda disponible aunque no alcance la meta. En ese caso el proceso termina con código 1. `passed` cubre solo las verificaciones realizadas. No representa una calificación artística ni la aprobación para publicar.
3. Descomprime `archive`. Contiene un índice, las carpetas de alternativas y el kit de la sugerida, si existe. En Studio abre `demo.rbxlx` de una carpeta y pulsa Jugar. Las rutas del informe se refieren al proyecto de origen. Para el equipo local los archivos se identifican también por su nombre dentro de cada carpeta.
4. `--autonomous` suma las pruebas de estado si hay Lune. Si `simulated` queda vacío, siguen pendientes. Para comprobar una copia abierta ejecuta el comando de `next` y después añade `--studio-id VENTANA --execute`. También puedes repetir production con el mismo diseño y esos dos argumentos además de `--studio` para verificar la propuesta seleccionada. Se comprueba la huella antes de enviar entradas. Para vistas reales de la demo usa `--light day` o `--light night` y `--input keyboard` o `--input mouse`.
5. Registra cualquier decisión con `ui remember`. Para conservar el resultado bajo un identificador nuevo usa `ui init elegido --design RUTA` con el campo `design` o la descarga del editor. Ejecuta `ui build elegido` y revisa por separado la instalación descrita en [la guía de interfaces](ui.md). La integración en la experiencia, validación de los datos del servidor y publicación son pasos explícitos.

### Autonomía y costos

El modo normal genera las variantes, corrige, clasifica y empaqueta sin cuentas. `--no-extra-cost` describe la política fija. No hay llamadas automáticas a proveedores de pago ni descargas de modelos. El modo de equipo requiere `--herdr --execute` y sesiones ya configuradas. Solo `--herdr` genera localmente y registra la solicitud como previsualización. Con problemas de cuota o de sesión el resultado vuelve al modo local. Si `team.sent` es nulo, comprueba el panel antes de iniciar otra ronda. Desactiva recargas externas. El harness no controla la facturación de los clientes. `--vision MODELO:ETIQUETA` usa un modelo existente en la máquina local con la captura de Studio, nunca con la simulación HTML. Las críticas no se convierten en código. No se contrata un revisor ni se envían imágenes al proveedor de los agentes.

Para reanudar conserva los mismos parámetros y añade `--resume RUTA` con el valor de `checkpoint`. Un cambio de herramientas, plantilla, plan, memoria o contrato exige una producción nueva. Se conservan propuestas de los paneles ya recibidas. Los artefactos HTML y Luau se vuelven a validar. Los binarios de Studio se reconstruyen, los recorridos y las evaluaciones visuales se repiten si se piden. Una interrupción durante un envío se detiene para evitar cargos o repeticiones inciertas.

### Límites de la entrega

En la carpeta generada pueden quedar pendientes permiso de recursos, prueba en el juego integrado, rendimiento real y revisión con personas. El resumen de derechos consulta el registro del proyecto. Las referencias gráficas no pasan al juego por el mero hecho de haber sido utilizadas como guía. Para cualquier material añadido registra derechos, autoría y evidencia comercial en [derechos](rights.md). La demo no compra, publica ni entrega premios.
