# Fusionar nueve componentes de un juego completo

En un experimento local con un solo diseño o idea, usa `--count 3` a `--count 6` o `--count auto` para sumar seis capas a `mapa`, `mecanicas` e `interfaz`. Funciona tanto para partidas continuas como para campañas. Sin `--count`, los proyectos completos conservan sus tres componentes, incluso con `--four`. Las importaciones XML con contrato propio y el modo clásico conservan sus reglas anteriores.

## Ejemplo con las seis variantes

```sh
python3 harness.py variants auto faro --design examples/production/islas.json --count 6 --private --no-extra-cost
python3 harness.py variants merge faro --pick iluminacion=a --pick camara=b --pick interaccion=c --pick botones=d --pick senales=e --pick audio=f
python3 harness.py variants audit faro
```

En Windows reemplaza `python3 harness.py` por `.\Roblox.cmd`. El primer comando genera y compara seis proyectos, compila una primera selección y entrega `Versiones.zip`. El segundo muestra cómo elegir una capa de cada variante. Usa únicamente las letras de tu experimento y omite los `--pick` que prefieras dejar a la comparación. Para revisar las fuentes en la entrega nueva, abre `Final/src/client`. Cada proyecto tiene su propio lugar y sus propias fuentes.

| Componente | Archivo dentro de `src/client` | Qué comprobar en Studio |
| --- | --- | --- |
| `iluminacion` | `Grade23.client.luau` | Comprueba el tinte local, el contraste y la saturación en la zona más oscura. |
| `camara` | `Framing23.client.luau` | Gira el dispositivo y prueba el mapa cenital. Solo ajusta el campo de visión de la cámara Custom en el rango inicial de 60 a 85 grados. Respeta VR y reducción de movimiento. |
| `interaccion` | `Focus23.client.luau` | Acércate a un puesto y aléjate. Solo la última interacción visible recibe un contorno, que se oculta detrás de objetos. |
| `botones` | `Feedback23.client.luau` | Prueba pulsación, puntero y foco de mando en hasta 32 botones del HUD propio. |
| `senales` | `Wayfinding23.client.luau` | Comprueba la marca de color al pie de hasta 32 carteles del escenario. Conserva el texto y la distancia de lectura. |
| `audio` | `Mix23.client.luau` | Compara la ecualización de efectos propios con el mismo volumen de reproducción. |

Los perfiles A a F se llaman Marfil, Terracota, Bruma, Lavanda, Menta y Alba. Cambian el encuadre horizontal y vertical, los acentos, el relleno del contorno, los bordes, el tamaño y la posición de las marcas y la atenuación por bandas. Se pueden combinar libremente dentro del mismo experimento. La capa de cámara usa la preferencia de Roblox y también los atributos `VenueReducedMotion` y `ReducedMotion` del jugador.

## Mezcla opcional de efectos propios

En tu copia de trabajo, asigna los efectos de sonido que tengas derecho a usar a un `SoundGroup` bajo `SoundService`. Etiqueta el grupo con `HarnessOwnedSFX` desde Studio. La capa admite hasta cuatro grupos y omite los que ya tienen un ecualizador. Solo atenúa frecuencias hasta 3 dB. Al retirar la etiqueta se elimina su ecualizador. En un juego sin grupos etiquetados queda inactiva. El código no genera música, importa archivos, inicia reproducción ni descarga recursos.

## Cómo interpretar la comparación

Cada capa debe pasar tres controles estáticos. Tiene que declarar modo estricto, ocupar hasta 4096 bytes y evitar las llamadas prohibidas en la plantilla, entre ellas las de red, carga de recursos y actualización por fotograma. La puntuación técnica indica el porcentaje de estos controles cumplidos. Con las seis propuestas válidas queda un empate y, sin otra evidencia, se conserva A. Registra valoraciones comparables o elige explícitamente las piezas después de probarlas.

El contrato fija una ruta por capa. La fusión comprueba las huellas de los archivos, reconstruye el árbol de Rojo y vuelve a verificar tipos. Una edición importada necesita revisión de código para cada pieza sensible elegida. La simulación de reglas y los controles de tipos no miden legibilidad, comodidad de cámara, mezcla real ni diversión. Prueba cada combinación final en una copia de Studio antes de publicarla.
