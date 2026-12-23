# Jugadores simulados en Lune

Ejecuta `python harness.py setup` una vez. Desde la raíz usa la misma semilla, reglas y versión del código para reproducir una ronda.

```sh
python harness.py bots --players 16 --rounds 2 --seed 42
python harness.py bots --players 16 --rounds 2 --seed 42 --trace
```

El comando intercala acciones de 1 a 128 perfiles en cada una de 1 a 32 rondas independientes. La semilla entera se admite de 0 a 2147483645. Los módulos se ejecutan en memoria y la prueba corta a los 60 segundos. Evita incluir código de procedencia desconocida en el proyecto.

- **Pico** usa `Orders.new`, `Orders.apply` y las reglas de `Config` con moneda entera. Cada jugador procesa los pedidos necesarios para comprar a Pico y recibir un único cargo. El reloj virtual avanza hasta la mitad del plazo y después hasta su límite exacto. Las estaciones inválidas, las compras sin saldo, los reintentos, los cobros tempranos y duplicados y las acciones tras finalizar deben rechazarse. Se comparan los seis campos de todos los perfiles después de cada acción. El límite por ejecución es de 12 500 pedidos entre todos los jugadores.
- **Base** usa `Spawn.centerY` de la plantilla limpia. Varía alturas y grosores, comprueba el contacto con el piso y exige el rechazo de grosor cero.

Lee el resumen JSON o abre `build/bots.json`. El comando sustituye su informe y retira el anterior al iniciar. `completed` cuenta perfiles que finalizaron una ronda. `rejected` cuenta rechazos previstos por la prueba. Con `--trace`, cada evento incluye su índice, ronda, jugador, tipo, resultado y detalle. Con las reglas originales, 16 perfiles en dos rondas completan 32 recorridos de 27 acciones cada uno. Ante una divergencia la ejecución falla, informa la semilla y muestra el diagnóstico de Lune. Repite el comando con los mismos parámetros para depurar.

El adaptador depende de los casos de `rbx.json`. Al crear otro dominio amplía el registro `MODULES` y `adapter()` en `tools/rbx/bots.py` y añade su contrato en `tools/studio/bots.luau`. Esta prueba no crea avatares conectados ni mide física, red, FPS o entrada táctil. Valida esos comportamientos en la [copia de Studio](studio-test.md).
