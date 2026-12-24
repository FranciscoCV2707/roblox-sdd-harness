# Editor visual de escenarios

Diseña una ronda en un mapa cenital. Puedes colocar piezas, desplazar la salida y mover las placas de tu juego. El editor funciona en un navegador moderno sin instalar extensiones, abrir servidores ni enviar los datos fuera del equipo.

## Abrir un mapa

En la raíz del proyecto ejecuta uno de estos comandos. En Windows puedes sustituir `python harness.py` por `.\Roblox.cmd`. En Linux y macOS usa `python3 harness.py`.

```sh
python harness.py lab editor cumbre --mode route --count 6 --layout trail --family sport
python harness.py lab editor puerto --scene examples/lab/harbor.json --mechanics examples/mechanics/relay.json
```

El primer ejemplo genera un recorrido de seis objetivos. El segundo abre un puerto con seis elementos de decorado y cinco objetivos que tienen [reglas personalizadas](lab-mechanics.md).

Abre el archivo `index.html` generado dentro de `build/lab/ID/editor-…/`. Conserva en esa carpeta `recipe.json` y el plano original `scene.json`.

## Controles

| Acción | Cómo hacerlo |
| --- | --- |
| Mover una pieza | Arrastra con ratón o dedo. También puedes seleccionar por nombre y escribir las coordenadas X y Z en studs. El centro del terreno es el origen. |
| Afinar la posición | Ajusta el paso y enfoca el mapa. Usa las flechas. Esc cancela un arrastre en curso. La cuadrícula visual se simplifica al alejar la vista. |
| Explorar | Amplía con +. Arrastra el fondo para desplazarte. Pulsa el porcentaje para volver al encuadre completo o la mira para centrar la selección. |
| Añadir decoración | Elige bloque, esfera o cilindro. Ajusta el tamaño, color, material y colisión. La esfera conserva su diámetro en los tres ejes. El cilindro mantiene la base circular. |
| Reutilizar o quitar | Pulsa **Duplicar** para copiar una pieza en un espacio libre o **Eliminar** para quitarla. La tecla Supr funciona con el mapa enfocado. |
| Corregir una edición | Usa los botones de deshacer y rehacer o Ctrl+Z y Ctrl+Y. Se conservan hasta 60 ediciones durante la sesión. |
| Verificar el acceso | Selecciona un objetivo y activa **Paso a pie**. El trazo verde muestra un camino desde la salida. Las líneas discontinuas indican el orden o las dependencias entre objetivos. |

La cantidad y la numeración de las placas corresponden a la receta. Para cambiarlas crea otra sesión con `--count` o modifica la lista de objetivos de las reglas. El editor conserva la identidad de cada placa al moverla.

## Guardar y probar

1. Pulsa **Guardar JSON** antes de cerrar la página. Para el ejemplo del puerto, mueve la descarga `puerto-scene.json` a la raíz del proyecto. Si el navegador añadió un sufijo al nombre, quítalo o adapta el comando.
2. Abre **Cómo llevar este escenario a Roblox Studio** bajo el mapa. Copia el comando que contiene la ruta real de la receta. Su forma es la siguiente, donde `editor-XXXX` corresponde a la carpeta que generaste.

```sh
python harness.py lab build puerto --recipe build/lab/puerto/editor-XXXX/recipe.json --scene puerto-scene.json
```

3. Abre el nuevo `game.rbxlx` en Roblox Studio y pulsa Play. Revisa las distancias, el paso entre los obstáculos y la cámara. Consulta [las pruebas en Studio](lab-studio.md).
4. Para retomar la edición, abre el editor y usa **Importar** con el JSON descargado. El archivo contiene solo el plano. Las reglas y el estilo siguen en la receta. También puedes volver a ejecutar `lab editor` con `--recipe` y `--scene`.

## Límites y comprobaciones

El terreno admite de 64 a 256 studs por lado. El plano acepta entre 3 y 16 objetivos y hasta 80 piezas con tamaños enteros de 1 a 32 studs. Cada coordenada admite tres decimales. Las posiciones se proyectan en planta y la altura se mide desde el suelo.

El editor marca en rojo los conflictos. Deja al menos 14 studs entre centros de salida y placas, y 10 desde cada centro al borde. Las cajas de las piezas deben permanecer un stud dentro del perímetro, sin superponerse y con dos studs libres alrededor de cada placa y de la salida. Estos márgenes también aplican a la decoración sin colisión.

La prueba de paso usa una cuadrícula de un stud. Considera obstáculos las cajas de las piezas con colisión y reserva espacio para el avatar. Si una placa queda aislada, mueve la barrera, ensancha el corredor o desactiva la colisión de la pieza decorativa. Esta aproximación presupone desplazamiento a pie y suelo plano. El compilador repite la comprobación. Los saltos, la física y la visibilidad requieren jugar en Studio.

La importación admite un JSON de escena de hasta 128 KiB con el mismo número de objetivos. Si la página rechaza un archivo conserva la edición actual. La descarga queda bajo el control del navegador. Comprueba que se guardó antes de cerrar la pestaña.
