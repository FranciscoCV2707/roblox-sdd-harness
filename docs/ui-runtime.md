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
