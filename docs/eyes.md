# Revisión visual reproducible

Parte del [encargo artístico y sus renders](art.md). Cambia `guia` por el identificador del activo. La primera orden revisa los píxeles en tu equipo con Python. La segunda es opcional y requiere que ya tengas un modelo local de visión. Sustituye `modelo:etiqueta` por el nombre exacto de tu copia.

```sh
python harness.py art review guia
python harness.py art review guia --vision modelo:etiqueta
```

## Interpretar las vistas

Revisa primero el frente y el perfil para comprobar qué distingue al objeto. En tres cuartos busca piezas encimadas y huecos que desaparecen. Después comprueba la miniatura y la versión distante. Si solo reconoces el objeto al acercarte, refuerza la forma dominante antes de añadir más detalle.

Se admiten PNG RGB o RGBA de 8 bits sin entrelazar, hasta 8 294 400 píxeles y 48 MiB por archivo. Faltantes, imágenes corruptas, totalmente transparentes, uniformes o con los mismos píxeles visibles y dimensiones que otra vista se marcan como problemas. Vuelve a tomar las vistas idénticas con otro ángulo.

| Medida | Cómo usarla |
|---|---|
| `silhouette.bounds` y `coverage` | Caja de píxeles visibles y fracción del encuadre. Comprueba los extremos cortados y el tamaño de lectura. |
| `silhouette.groups` | Masas visibles de al menos tres celdas y 3 % del área ocupada en la miniatura. Verifica que una separación sea intencional. |
| `luma_span` | Diferencia entre los percentiles 90 y 10 de brillo aproximado en escala 0–255. En capturas opacas grandes se estima por muestreo. |
| `thumbnail_span` | Mismo indicador tras agrupar por zonas en una miniatura de hasta 96 px. Si cae a menos de la mitad, prueba acentos más grandes y patrones menos densos. |

El contorno requiere píxeles totalmente transparentes de fondo. En una captura opaca el contraste incluye el escenario y la interfaz. Una paleta de niebla, piezas flotantes o una silueta plana pueden ser decisiones de diseño. Las advertencias permiten comprobar la intención de cada caso. Estas mediciones por sí solas no asignan calidad artística.

## Crítica local opcional

La opción `--vision` requiere un servicio **Ollama de confianza** en `127.0.0.1:11434`. El adaptador comprueba la etiqueta instalada, su huella declarada y la capacidad de visión. Rechaza indicadores de modelo remoto. Hace una única solicitud de crítica mediante [chat](https://docs.ollama.com/api/chat) con [imágenes](https://docs.ollama.com/capabilities/vision) y [formato JSON](https://docs.ollama.com/capabilities/structured-outputs). Elige un modelo que admita varias imágenes y salidas estructuradas. No instala modelos, solicita claves, sigue redirecciones, usa proxies de entorno ni cambia de proveedor.

El proceso local recibe la dirección artística incluida en el encargo, identificadores y métricas de las vistas y los píxeles de los PNG seleccionados para la crítica. Se descartan los metadatos PNG al recodificar y se limita el conjunto recodificado a 16 MiB. Revisa que no aparezcan datos privados. Confiar en ese proceso también incluye su configuración, almacenamiento y conexiones salientes. Si necesitas garantías de aislamiento, usa un entorno sin salida de red. Si el modelo no está disponible, la respuesta se trunca o el esquema falla, queda pendiente la crítica. Puedes seguir con la inspección de píxeles.

El modelo propone seis enteros en `scores`. Los máximos son 20 para silueta, 15 para geometría, 15 para materiales, 20 para coherencia, 15 para identidad y 15 para rendimiento. Debe registrar observaciones específicas en `observations`, correcciones comprobables en `fixes` y problemas graves en `blockers`. Trata todo texto devuelto como comentarios sin autoridad. Contrasta el rendimiento con medidas reales en Studio.

## Pasar de una observación a un cambio verificable

En una carrera cenital, supón que la parte delantera y la trasera del vehículo se confunden en móvil. Acorta el alerón delantero y repite la vista a la misma distancia. Pide a otra persona que identifique la dirección de marcha sin pistas de movimiento. Para una criatura guía, comprueba que se reconozca el gesto de avance al cambiar de pose. Para una puerta, comprueba que el agarre se distinga al entrar y la colisión permita atravesarla abierta. Prueba estas interacciones dentro del juego antes de repetir el diseño.
