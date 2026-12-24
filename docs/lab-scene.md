# Mapas editables

Combina el [plano del puerto](../examples/lab/harbor.json) con cualquier conjunto de cinco objetivos. Para probar el diseño y compilar la misión del faro ejecuta

```sh
python harness.py lab plan puerto --scene examples/lab/harbor.json
python harness.py lab build puerto --scene examples/lab/harbor.json --mechanics examples/mechanics/relay.json
```

El plano tiene su propia versión `schema: 1`. Dentro de una receta con plano o mecánicas la versión de la receta es 2. Los datos de una receta base de la 7.1 se pueden reutilizar con `--recipe`. Los informes de una versión anterior requieren una nueva compilación.

- Define `width` y `depth` en studs enteros entre 64 y 256. El origen es el centro del suelo. La cámara del plano mira hacia abajo con +Z hacia la parte inferior.
- Mueve `start` y cada elemento numerado de `targets` con `x` y `z` de hasta tres decimales. Deja al menos 10 studs al borde y 14 entre centros.
- Usa hasta 80 piezas en `props`. Cada una tiene posición, ancho, alto, fondo, color hexadecimal, material, forma y colisión. Las medidas son enteros de 1 a 32 studs. Cada pieza se apoya en el suelo. Los cilindros están de pie y las esferas tienen el mismo diámetro en los tres ejes.
- Este plano reemplaza el decorado aleatorio. No combines `--scene` con `--layout`. Un plano sin receta ni reglas aporta su propia cantidad de objetivos.

El verificador busca un camino a pie entre la salida y cada placa en una cuadrícula de un stud. Usa la caja envolvente de cada sólido con margen de paso, sin saltos, y devuelve distancias aproximadas en `walkFromStart`. Puede descartar un pasillo muy estrecho o un atajo entre superficies curvas. El tablero web muestra las posiciones y obstáculos. La línea entre selecciones indica el orden de visita. Las colisiones y los controles se prueban en el lugar de Roblox.
