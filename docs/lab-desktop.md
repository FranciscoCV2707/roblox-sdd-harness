# Laboratorio de escritorio

Convierte una idea o el plan del proyecto en una ronda jugable de Roblox desde una ventana local. Puedes cambiar la distribución del mapa, comparar resultados y abrir el lugar en Studio. El generador interpreta palabras clave y opciones explícitas. Funciona sin cuentas, API, servicios de IA ni suscripciones adicionales.

## Abrir el laboratorio

Desde la carpeta del proyecto, en Windows con PowerShell ejecuta

```powershell
.\Roblox.cmd lab desktop
```

En macOS o Linux ejecuta

```sh
python3 harness.py lab desktop
```

La ventana necesita Python 3.10 o posterior con Tk y una sesión gráfica. El control **Diagnóstico** (F5) comprueba las herramientas instaladas y muestra cómo resolver los faltantes. Preparar el entorno con `python harness.py setup` es un paso separado que descarga herramientas. El escritorio nunca inicia esa instalación.

## Crear y revisar una partida

1. Escribe un identificador como `faro`. Usa hasta 40 caracteres. Empieza con una letra minúscula y añade letras sin acentos, números o guiones. Puedes ponerle un título visible de hasta 48 caracteres.
2. Escribe una idea como «En equipo, activen 8 balizas en una plaza espacial». Otra opción es marcar **Tomar el plan del proyecto** para usar `game.plan.json` en lugar del texto. El plan debe incluir el género, la visión o la dirección de arte. Evita datos privados y claves. La indicación viaja como argumento de un proceso local.
3. Ajusta los controles o conserva los valores iniciales. La elección explícita tiene prioridad sobre las palabras clave.
4. Pulsa **Generar y probar** o Ctrl + Enter. El laboratorio procesa una tarea a la vez, en segundo plano. En **Plano del mapa** verás la salida y las balizas desde arriba. La línea punteada indica el orden de un recorrido. En **Pruebas y archivos** consulta los resultados de la simulación y selecciona los archivos que quieras leer.
5. Abre **Vista web** para consultar el tablero local. **Abrir lugar** pide al sistema abrir `game.rbxlx` con la aplicación asociada. Si no hay una asociación disponible, usa el menú de apertura de archivos de Studio en Windows o macOS. **Abrir ZIP** abre el paquete con la aplicación que tengas configurada.

| Ajuste | Efecto |
| --- | --- |
| Modalidad | Recorrido en orden, recolección individual libre o progreso cooperativo. |
| Distribución | Sendero, anillo o plaza. |
| Estilo | Expedición, órbita, deporte, suspenso, arcade o clásico. |
| Objetivos | De 3 a 16. En automático puedes escribir la cantidad con cifras, como «8 balizas». |
| Jugadores simulados | De 1 a 16 para pruebas locales. No abre clientes de Roblox. |
| Semilla | De 0 a 999999. Usa la misma receta y semilla para reproducir el escenario. |

## Historial y límites

El selector muestra las 60 ejecuciones locales más recientes en `build/lab/<id>/run-*/`. Al seleccionar una, el escritorio comprueba sus archivos. **Verificar** vuelve a ejecutar las pruebas locales. El árbol permite leer la receta, el escenario, el proyecto de Rojo, las fuentes Luau y el informe sin editarlos. Arrastra el divisor para dar más espacio al lector. Antes de cada lectura se vuelve a reconstruir una copia temporal desde las plantillas para comprobar los archivos. Necesitas las herramientas locales instaladas. El lector muestra los primeros 64 000 caracteres.

El laboratorio solo abre los tres archivos indicados mediante sus botones, después de comprobarlos. El árbol no ejecuta los scripts. Las pruebas locales no certifican el funcionamiento en Studio, la legibilidad del HUD en distintos dispositivos ni el juego en línea. Comprueba esos puntos antes de publicar. El escritorio no publica, inicia servidores ni realiza compras.

## Sin pantalla o sin Tk

La misma operación se puede realizar en la terminal. Reemplaza la ruta del último comando por el valor de `report` que devolvió el segundo.

```sh
python3 harness.py doctor
python3 harness.py lab build faro --prompt "En equipo, activen 8 balizas en una plaza espacial" --players 4 --seed 42
python3 harness.py lab check build/lab/faro/run-EJEMPLO/report.json
```

En Windows sustituye `python3 harness.py` por `.\Roblox.cmd`.
