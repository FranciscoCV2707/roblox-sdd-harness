# Laboratorio de escritorio

Convierte una idea, una receta o el plan del proyecto en una ronda jugable de Roblox desde una ventana local. Puedes cambiar la distribución del mapa, comparar resultados y abrir el lugar en Studio. El generador interpreta palabras clave y opciones explícitas. Funciona sin cuentas, API, servicios de IA ni suscripciones adicionales.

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
3. Ajusta los controles o conserva los valores iniciales. La elección explícita tiene prioridad sobre las palabras clave. En **Archivos JSON** puedes cargar la receta, las mecánicas o el mapa desde el proyecto.
4. Pulsa **Generar y probar** o Ctrl + Enter. El laboratorio procesa una tarea a la vez, en segundo plano. En **Plano del mapa** verás la salida y las balizas desde arriba. Los rectángulos de color indican el espacio ocupado por los objetos del escenario. La línea punteada indica el orden de un recorrido. En **Pruebas y archivos** consulta los resultados de la simulación y selecciona los archivos que quieras leer.
5. Abre **Vista web** para consultar el tablero local. **Abrir lugar** pide al sistema abrir `game.rbxlx` con la aplicación asociada. Si no hay una asociación disponible, usa el menú de apertura de archivos de Studio en Windows o macOS. **Abrir ZIP** abre el paquete con la aplicación que tengas configurada.

| Ajuste | Efecto |
| --- | --- |
| Modalidad | Recorrido en orden, recolección individual libre o progreso cooperativo. |
| Distribución | Sendero, anillo o plaza. |
| Estilo | Expedición, órbita, deporte, suspenso, arcade o clásico. |
| Objetivos | De 3 a 16. En automático puedes escribir la cantidad con cifras, como «8 balizas». |
| Jugadores simulados | De 1 a 16 para pruebas locales. En Auto toma la receta o la cantidad de la idea, con 4 por defecto. No abre clientes de Roblox. |
| Semilla | Entero de 0 a 999999 o Auto para conservar la receta o usar 42 por defecto. |

## Diseñar un escenario

1. En **Partida**, escribe el identificador y una idea o elige la modalidad. Para reutilizar un prototipo, abre **Archivos JSON** y pulsa **Elegir…** junto a **Receta**. Puedes seleccionar el archivo `recipe.json` de una ejecución anterior.
2. Pulsa **Editar escenario**. El escritorio genera el editor, verifica sus archivos y solicita al sistema que abra la página local. No necesita un servidor web.
3. Mueve la salida y las placas. Añade bloques, esferas o cilindros. Deja libre el paso entre las metas. Puedes deshacer los cambios antes de guardar.
4. Pulsa **Guardar JSON**. Guarda el archivo con un nombre nuevo dentro de la carpeta del proyecto, por ejemplo `mapas/plaza.json`. Si el navegador lo deja en Descargas, muévelo al proyecto.
5. Vuelve al escritorio y abre **Archivos JSON**. Elige el mapa guardado en **Escena**. Para repetir los ajustes exactos, carga la receta base que indicó el escritorio al abrir el editor. Si ya usas una receta, conserva sus valores con **Auto**.
6. Pulsa **Generar y probar**. Comprueba el mapa y los resultados. La prueba de paso del mapa es aproximada. Recorre también el lugar en Studio.

## Combinar archivos

Los tres selectores admiten archivos JSON locales dentro del proyecto, sin enlaces simbólicos. **Quitar** elimina la selección y conserva el archivo en disco.

- **Receta** sustituye la idea y el plan mientras esté seleccionada. Ajusta el estilo, título, jugadores o semilla si quieres una variante. Al quitar la receta se recuperan el texto y la selección del plan.
- **Mecánicas** permite definir objetivos con requisitos, costes y premios. Usa el [ejemplo del molino](lab-custom-runtime.md). Deja **Modalidad** y **Objetivos** en automático para que coincidan con tus reglas.
- **Escena** fija las posiciones y desactiva **Distribución**. El número de placas debe coincidir con el de las metas. Si cambias la cantidad en un archivo, actualiza los demás antes de generar.

Para probar en equipo el molino con una plaza propia, empieza con el archivo de mecánicas, abre **Editar escenario**, distribuye las cuatro placas y guarda el mapa. Añádelo en **Escena** y pulsa **Generar y probar**. En **Pruebas y archivos** revisa el saldo final y los puntos simulados.

## Historial y límites

El selector muestra las 60 ejecuciones locales más recientes en `build/lab/<id>/run-*/`. Al seleccionar una, el escritorio comprueba sus archivos. **Verificar** vuelve a ejecutar las pruebas locales. El árbol permite leer la receta, el escenario, el proyecto de Rojo, las fuentes Luau y el informe sin editarlos. Arrastra el divisor para dar más espacio al lector. Antes de cada lectura se vuelve a reconstruir una copia temporal desde las plantillas para comprobar los archivos. Necesitas las herramientas locales instaladas. El lector muestra los primeros 64 000 caracteres.

El laboratorio comprueba los archivos antes de abrir el editor, la vista web, el lugar o el ZIP. El árbol no ejecuta los scripts. Las pruebas locales no certifican el funcionamiento en Studio, la legibilidad del HUD en distintos dispositivos ni el juego en línea. Comprueba esos puntos antes de publicar. El escritorio no publica, inicia servidores ni realiza compras.

## Sin pantalla o sin Tk

La misma operación se puede realizar en la terminal. Reemplaza la ruta del último comando por el valor de `report` que devolvió el segundo.

```sh
python3 harness.py doctor
python3 harness.py lab build faro --prompt "En equipo, activen 8 balizas en una plaza espacial" --players 4 --seed 42
python3 harness.py lab check build/lab/faro/run-EJEMPLO/report.json
```

También puedes crear el editor con `python3 harness.py lab editor molino --mechanics mision.json`. Abre la ruta indicada por `editor` en el navegador. Tras guardar la escena, usa `python3 harness.py lab build molino --mechanics mision.json --scene mapas/plaza.json`.

En Windows sustituye `python3 harness.py` por `.\Roblox.cmd`.
