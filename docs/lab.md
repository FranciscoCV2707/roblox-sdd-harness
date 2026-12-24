# Laboratorio de prototipos jugables · 8.0.0

Genera una misión original, comprueba su lógica y edita el escenario. Puedes incluir objetivos de cualquier género que se puedan expresar como acciones únicas por ronda, con requisitos y recursos. Los recorridos, la recolección y el juego compartido tienen plantillas básicas. Los controles y las acciones propias de tu juego se conectan en el servidor.

## Una entrega reproducible

```sh
python harness.py lab deliver puerto --title "La señal del puerto" --mechanics examples/mechanics/relay.json --scene examples/lab/harbor.json
```

Extrae el archivo `delivery.zip` que indica `archive`. Encontrarás el lugar y el ensayo de navegador en `juego`, el editor offline en `editor` y los modelos importables en `modulos`. El manifiesto registra huellas de cada archivo. El comando usa la misma entrada que `lab build` y añade verificación por reconstrucción, exportación de los módulos y preparación de la prueba de Studio. Trabaja sin conectar cuentas ni instalar servicios por defecto.

Para repetir otra entrega usa `--recipe` con la ruta a la receta. Los informes de una versión anterior requieren volver a compilar. Si ya existe la carpeta `editor` del ZIP en otro proyecto, elige otra ruta libre y ajusta el comando de la vista web.

## Corrección en Studio

- Para una ronda generada, sigue [el procedimiento de corrección MCP](lab-repair.md). El comando sin `--execute` solo prepara la revisión. Para inspeccionar una ventana de Studio sin modificarla usa `--execute --inspect-only`. La ejecución normal con `--execute` restaura solo propiedades conocidas y prueba la victoria y el reinicio. Si la prueba falla, intenta restituir los valores anteriores cuando la copia sigue siendo la misma.
- Para trabajar sobre piezas de un juego propio sin la estructura del laboratorio, compila [Guard](lab-guard.md) con `python harness.py lab guard`. Instalar este plugin local es opcional. Permite registrar una referencia explícita, revisar las diferencias y restaurarlas. No corrige lógica arbitraria ni edita scripts.

## Primera ronda

Desde la raíz del proyecto, usa Python 3.10 o posterior. Para generar o verificar paquetes necesitas Rojo y Lune en las versiones del harness. Usa `python harness.py doctor` para revisar el entorno y `python harness.py setup` para descargar las herramientas si faltan. En Windows puedes sustituir `python harness.py` por `.\Roblox.cmd` y en Linux por `python3 harness.py`.

Abre [el escritorio](lab-desktop.md) con `python harness.py lab desktop` o ejecuta estos pasos desde la terminal.

```sh
python harness.py lab plan cumbre --prompt "Carrera de 6 balizas por un sendero"
python harness.py lab build cumbre --prompt "Carrera de 6 balizas por un sendero"
python harness.py lab build jardin --prompt "Recoge 7 balizas en una plaza del bosque" --title "Jardín de lluvia"
python harness.py lab build orbita --prompt "Activen en equipo 8 balizas en un circuito espacial" --players 4
```

El primer comando muestra la receta y las coordenadas sin generar archivos. Cada `build` crea su propia carpeta en `build/lab/ID/run-…/`. El JSON de salida indica las rutas. Si repites el nombre conservas las versiones anteriores. Ningún comando de generación modifica el plan, las tareas, el juego base o la aprobación de entrega.

| Salida | Uso |
| --- | --- |
| `index.html` | Ábrelo en el navegador para ensayar el orden, alternar participantes y reiniciar. El mapa usa las coordenadas reales. |
| `game.rbxlx` | Abre el lugar local en Roblox Studio. Pulsa Play y recorre las placas. |
| `recipe.json` y `world.json` | Conserva los parámetros y las coordenadas del mapa. |
| `default.project.json` y fuentes Luau | Abre una copia de trabajo para personalizar las reglas y el HUD. El servidor decide el progreso. |
| `simulation.json` | Revisa recorrido, jugadores simulados, acciones aceptadas y rechazadas y reinicio. |
| `game.zip` | Extrae la carpeta completa para conservar juntos el lugar, fuentes, tablero e instrucciones. |
| `report.json` | Informe local externo al ZIP. Sirve para reconstruir y verificar esta ejecución. |

## Dirigir el diseño

Usa `--from-plan` para tomar el nombre y las pistas de género, visión, ciclo y arte de `game.plan.json`. El plan puede estar en borrador. El comando interpreta palabras clave en español e inglés. Si no reconoce una mecánica propone una ruta. Revisa primero `lab plan`. Las siguientes opciones tienen prioridad sobre el texto.

| Opción | Valores |
| --- | --- |
| `--mode` | `route` en orden, `collect` individual libre o `team` compartido |
| `--layout` | `trail` sendero en zigzag, `court` plaza o `ring` anillo |
| `--family` | `journal` bosque, `orbit` estación espacial, `sport` pista, `shadow` faroles, `arcade` píxeles o `classic` faros |
| `--count` | De 3 a 16 placas |
| `--players` | De 1 a 16 participantes del simulador. La capacidad del servidor se configura aparte en Roblox. |
| `--seed` | Entero de 0 a 999999 para repetir la distribución, los detalles y el ensayo |
| `--title` | Texto visible de hasta 48 caracteres. Evita datos personales, secretos y nombres de terceros. |

Para crear una variante extrae la receta o usa la ruta original. Sustituye `run-XXXX` por la carpeta devuelta. La nueva ejecución solo toma datos de la receta. Las modificaciones que hayas hecho a mano en los scripts se quedan en tu copia.

```sh
python harness.py lab build ascenso --recipe build/lab/cumbre/run-XXXX/recipe.json --layout ring --seed 73
python harness.py lab check build/lab/cumbre/run-XXXX/report.json
python harness.py lab serve build/lab/cumbre/run-XXXX/report.json
```

`check` recompila a partir de las plantillas locales de esta versión y repite la simulación en una carpeta temporal. Compara los archivos originales, incluidos HTML, ZIP y código. Ante cambios vuelve a generar desde una receta revisada. Las huellas permiten detectar cambios, no certifican la autoría. `serve` inicia Rojo en la máquina local. Conecta su plugin solo a un lugar de prueba vacío y detén el servidor con Ctrl+C. Para abrir el archivo compilado basta con Studio.

## Usar un agente opcional

El generador básico y el escritorio funcionan sin IA. Para que un agente proponga la receta, revisa el encargo antes de enviarlo.

```sh
python harness.py lab build neblina --prompt "Cooperativo de misterio en una plaza" --agent manual
python harness.py lab build neblina --prompt "Cooperativo de misterio en una plaza" --agent codex
python harness.py lab build neblina --prompt "Cooperativo de misterio en una plaza" --agent ollama --model modelo:etiqueta
```

- Con `manual` sin `--design`, copia el campo `prompt` a tu agente, guarda únicamente su respuesta JSON en `propuesta.json` dentro del proyecto y ejecuta `python harness.py lab build neblina --recipe propuesta.json`.
- Con `codex` o `claude`, añadir `--execute` solicita una propuesta mediante el cliente nativo configurado. Se aplican los controles existentes de plan, sesión y cuota incluida. Confirma que el proveedor tenga desactivado el consumo extra. Una solicitud puede consumir parte de tu cuota.
- Con `ollama`, sustituye `modelo:etiqueta` por una copia ya instalada. Con `--execute` se consulta el servicio de loopback y se rechazan modelos identificados como remotos. No se descargan pesos. Revisa el origen y los términos del modelo que elijas.

El encargo incluye el texto introducido y la receta, que puede incluir el nombre del plan. No adjunta el repositorio. Se valida una sola respuesta con campos cerrados. Si introduce scripts, cambia una opción fijada o devuelve datos inválidos, el proceso se detiene sin reintentos ni cambio de proveedor. El laboratorio no instala aplicaciones ni reutiliza código de los proyectos de referencia.

## Qué falta comprobar en Studio

Consulta [las reglas y pruebas con dos clientes](lab-game.md) y [la guía del recorrido MCP](lab-studio.md). El modo previo de `lab playtest` funciona sin abrir Studio. La ejecución explícita necesita una ventana local compatible y comprueba una partida individual. El tablero HTML y Lune tampoco prueban la física, la latencia de red ni la legibilidad en tu teléfono.

Las maquetas usan piezas nativas, sin paquetes importados, compras, guardado o publicación. Para integrar una idea registra sus requisitos y pruebas en el proyecto, valida activos y licencias y revisa el juego en dispositivos reales. La aprobación de producto y las decisiones comerciales siguen en manos del responsable del juego.

## Incorporar la ronda a otro juego

1. Define acciones con [reglas de objetivos](lab-mechanics.md) y elige un [plano](lab-scene.md).
2. Personaliza la distribución en el [editor de escenarios](lab-editor.md). Desde el [escritorio](lab-desktop.md) también puedes seleccionar los archivos JSON de la ronda.
3. Compila la partida con `lab build` y usa [el recorrido](lab-studio.md) o la [corrección limitada](lab-repair.md) en una copia local.
4. Usa `lab kit` con el informe para exportar [los módulos de servidor y el escenario por separado](lab-kit.md). El servidor de tu juego decide qué evento acredita cada objetivo.
