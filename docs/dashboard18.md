# Panel de equipo con Fusion y OnyxUI

La interfaz original conserva los objetivos, menús y acciones de cada juego. Activa el panel adicional para mostrar el tamaño del grupo, el aporte del jugador y el estado de su perfil. Funciona en las partidas continuas y campañas del [generador de variantes](variantes.md).

| Opción | Módulos que requiere el panel | Qué verás |
| --- | --- | --- |
| `--ui native` | Ninguno | Interfaz habitual. Es la opción predeterminada. |
| `--ui fusion` | [Fusion 0.3.0](https://github.com/dphfox/Fusion/tree/77e603534ff4013f4049611826ff0309d6000b15) | Panel reactivo con controles de Roblox. |
| `--ui onyx` | Fusion, [OnyxUI 1.0.4](https://github.com/loneka/onyx-ui/tree/e2892403819b6668d40b77d33b517c0aa249040d) y [ColorUtils 1.4.1](https://github.com/csqrl/colour-utils/tree/418b56115163881a7930b75ee7ad166ad7c5c646) | El mismo panel con los componentes de texto y la barra animada de OnyxUI. |

Las [versiones y huellas](../tools/oss/packages18.lock.json) se comprueban localmente. El panel no requiere una cuenta de IA, imágenes de pago ni acceso a los datos guardados. Solo la instalación con `--download` descarga los paquetes seleccionados de GitHub.

## Probar el panel

Desde la raíz del proyecto, prepara Rojo y Lune con `python harness.py setup` si aún no están disponibles. Los ejemplos usan identificadores nuevos. En Windows también puedes utilizar `.\Roblox.cmd` en lugar de `python harness.py`.

```sh
python harness.py packages install --ui onyx --download
python harness.py packages status
python harness.py variants auto partida --design examples/venues/tycoon.json --ui onyx
```

La instalación de OnyxUI incluye Fusion. Puedes probar otra presentación sobre una entrega compatible del mismo experimento.

```sh
python harness.py variants equip partida --ui fusion
```

Abre el lugar equipado en Roblox Studio. Pulsa **Jugar** y entra en la partida para ver el botón **Equipo**. Despliega los detalles con un clic, un toque o el botón de aceptación del mando.

- **Equipo** cuenta las personas conectadas al servidor. La barra compara esta cifra con `players` del diseño. Al superar la meta la barra queda llena y el contador sigue indicando el número real. El panel no impone un límite de entrada.
- **Mi aporte** muestra las acciones aceptadas por el servidor en una partida continua o los puntos de ronda en una campaña. La raya indica que aún no llegaron los datos.
- **Perfil** muestra las victorias y el récord al estar disponibles. Si activaste [ProfileStore](profilestore18.md) con almacenamiento de prueba, la etiqueta «Prueba» identifica ese modo. Los estados de carga, error y cierre se indican sin mostrar resultados anteriores como actuales.

## Cómo funciona

El cliente recibe los módulos de interfaz en `ReplicatedStorage.Packages`. OnyxUI espera encontrar allí a `Fusion` y `ColorUtils`. [Dashboard.client.luau](../tools/integrations18/Dashboard.client.luau) observa eventos de entrada y salida, cambios de resolución y atributos del jugador local. [DashboardModel.luau](../tools/integrations18/DashboardModel.luau) prepara las etiquetas, la proporción del grupo y la distribución del panel. El cliente no concede puntos ni modifica el perfil.

El botón mide 110 × 46 píxeles. El detalle aparece a su izquierda en horizontal o debajo en pantallas estrechas con suficiente altura. Se reservan 70 píxeles inferiores para la cámara y la mochila. Por debajo de 278 píxeles útiles de alto se compactan los renglones. Si el área segura es menor de 270 píxeles de ancho o 240 de alto, se oculta el panel opcional hasta recuperar espacio. Respeta el área segura, se oculta al abrir el menú de la partida, la vista cenital o la bitácora de campaña y sobrevive a la reaparición del personaje. Al quitar el panel se liberan las conexiones y el estado de Fusion.

## Validación

```sh
python -m unittest discover -s tests -p "test_dashboard18.py"
```

Las pruebas ejecutan el cliente con Lune y dobles de los módulos y señales. Cubren ambos motores de interfaz, las dos familias de juego, catorce tamaños de pantalla, entradas duplicadas, salidas, reconexión, perfil y limpieza. El análisis estático revisa las fuentes del cliente con un mapa de Rojo.

En Studio prueba dos clientes a la vez. Comprueba el contador al salir uno de ellos, el valor individual de cada jugador, el foco del mando al alternar menús, la legibilidad en ambos sentidos del móvil y la reaparición sin duplicar el panel. La animación, la replicación y el comportamiento de los paquetes reales requieren esa sesión.
