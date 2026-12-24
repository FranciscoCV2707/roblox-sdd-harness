# Composición y controles en Roblox

El formato 2 conserva los identificadores del diseño. El cliente se genera desde datos validados y usa instancias nativas. Los textos y el JSON nunca se interpretan como Luau. Para probar el resultado utiliza `ui build ID --studio`, abre la copia que indica `place` y pulsa Jugar. La prueba de navegador sirve de referencia. Las fuentes, medidas y áreas seguras definitivas corresponden al cliente de Roblox.

## Distribuciones

| Nombre | Uso y comportamiento |
| --- | --- |
| panel, rail | Lista centrada o junto al margen izquierdo. |
| hud, hotbar | Indicadores en el extremo superior derecho o barra de herramientas inferior. Dejan la escena visible. |
| grid | Mosaico de hasta tres columnas con icono y etiqueta. |
| split | Lista con ficha lateral. Si falta espacio la ficha aparece arriba. |
| radial | Hasta ocho controles alrededor de una ficha. Pasa a cuadrícula o lista si faltan columnas o sobran opciones. |
| track, tree | Hitos de progreso y ramas de objetivos según el orden de los controles. Las líneas representan una jerarquía visual. El servidor decide si se cumplen los requisitos. |
| map | Ruta esquemática alternando puntos. Las posiciones ilustrativas se calculan por índice, sin coordenadas del mundo. |
| dialogue | Opciones de respuesta en el borde inferior con una o dos columnas. |
| carousel | Ficha destacada sobre las miniaturas disponibles. |

La ficha cambia al enfocar, señalar o activar la opción. `Action`, `Navigate`, `Update` y `Snapshot` mantienen su contrato. En la instancia de interfaz los atributos `InputCount`, `LastInput` y `LastActionId` registran respectivamente las activaciones, el identificador del último control pulsado y su acción local o cadena vacía al navegar. Un salto directo con `Navigate` no incrementa el contador. Estas señales facilitan las pruebas de interacción y nunca autorizan operaciones del servidor.

Las pruebas de Lune simulan controles, navegación y texto en las doce distribuciones. Comprueban que el contenido quepa en el lienzo desplazable y que las opciones no se solapen entre sí ni con la ficha. Conviene repetir las tareas en Studio con el texto final, la cámara y los controles del juego.

## Controles y preferencias

En la versión 2, las flechas y la cruceta buscan un vecino en la dirección indicada. Al volver a una pantalla se restaura el último botón enfocado si sigue disponible. Tab y F6 conservan el orden de lectura, Mayús lo invierte, Enter activa el control y F7 libera el foco. La barra rápida reserva los laterales para los pulgares al jugar con pantalla táctil horizontal y se mueve arriba en un teléfono estrecho.

La interfaz mide el texto de nuevo al cambiar `GuiService.PreferredTextSize`. El motor ya incorpora la preferencia al medir con `TextService:GetTextSize`. El fondo respeta `PreferredTransparency`. La transición de apertura usa `style.motion` en milisegundos y se omite cuando el sistema solicita movimiento reducido. El juego también puede establecer el atributo booleano `ReduceMotion` en la interfaz. Un interruptor local cuya acción sea `motion` cambia este atributo al pulsarse.

## Integraciones opcionales

Se configuran en una copia de desarrollo después de importar el cliente. Los diseños externos no eligen piezas ni descargan medios.

- **Ficha 3D.** En ReplicatedStorage crea una carpeta `HarnessPreview_ID` sustituyendo ID por el identificador de tu diseño. Añade una subcarpeta con el identificador de la pantalla. Dentro pon un Model del mismo nombre que el control. Por ejemplo, `ReplicatedStorage/HarnessPreview_viaje/shop/details-trail`. Las fichas en split, carousel y radial usan un ViewportFrame con cámara local. Se admite una maqueta clonable con al menos una pieza y hasta 128 descendientes entre piezas, carpetas, modelos, SurfaceAppearance, SpecialMesh y Decal. Se descartan modelos que contienen scripts. Si falta la maqueta se conserva el icono del control. Verifica las licencias de todos los objetos y materiales.
- **Interfaz en el escenario.** Agrega al LocalScript un ObjectValue llamado `SurfaceTarget` que apunte a una pieza de Workspace. Al iniciar el cliente se montará un SurfaceGui en la cara frontal. Usa una pieza con CanQuery activo, comprueba la cámara y la distancia. Si la referencia no está disponible al inicio se usa ScreenGui. Revisa un juego con streaming cuando aparezca la pieza. Mantén las demos de prueba sin estas personalizaciones para su verificación automática.
- **Reordenar herramientas.** En el LocalScript activa el atributo booleano `AllowReorder`. En grid y hotbar arrastra las tres líneas de un botón de acción sobre otro para intercambiar sus posiciones. También puedes usar el BindableEvent `Reorder` de la interfaz. Por ejemplo, `ui.Reorder:Fire("inventory", "inspect-key", "inspect-map")`. La operación es local a la sesión. Conserva el identificador y la acción de cada botón, sin activar compras, transferir objetos ni mover los destinos de navegación. El servidor valida todas las solicitudes que el juego conecte con `Action`.

Comprueba la respuesta al arrastre y el foco en dispositivos reales antes de distribuir. Las pruebas con Lune simulan estos servicios para comprobar la lógica y la selección de recursos. No renderizan la escena.

[Accesibilidad de Roblox](https://create.roblox.com/docs/production/publishing/accessibility) · [UIDragDetector](https://create.roblox.com/docs/reference/engine/classes/UIDragDetector)
