# Comparar interfaces sin revelar autores

Usa `ui blind` con uno, dos o tres informes de [recorridos en Studio](ui-tour.md). Cada candidato debe tener el mismo identificador de interfaz, las mismas acciones, botones y destinos, el mismo recorrido, entrada, resolución y luz. Cambia la composición o los estilos. Mantén las carpetas de salida y las imágenes originales intactas.

Para probar dos propuestas de una misma interfaz, abre la demo de la primera y ejecuta `ui tour` con su `--design`. Guarda la ruta del informe y repite el proceso con la segunda copia. Usa las rutas reales en lugar de A y B.

```powershell
.\Roblox.cmd ui blind mochila --tour build/ui/mochila/run-A/tour-A/tour.json --tour build/ui/mochila/run-B/tour-B/tour.json
```

Sin modelo, `passed` solo confirma la integridad de la evidencia. Antes de cualquier consulta se verifican las huellas del diseño, código del cliente, copia local y PNG. Se vuelve a calcular la geometría y se cotejan las activaciones con el recorrido. Se rechazan simulaciones declaradas, imágenes insuficientes, diferencias de condiciones e informes fallidos. Estos controles detectan cambios en archivos locales, pero no certifican quién produjo los datos.

`technical_leader` identifica la propuesta con menos entradas de teclado o ratón. En empate se prefiere la que requiere menos vistas con desplazamiento. Si no hay una ventaja clara se deja vacío. La mediana de los intervalos de fotograma queda como dato de diagnóstico.

## Crítica visual opcional

Con un modelo de visión ya instalado en Ollama, añade `--vision modelo:etiqueta --quality 90` a la orden anterior. Sustituye el nombre por el de tu copia local. El harness consulta al modelo una vez por candidato, con imágenes identificadas por orden y una instrucción común. Omite rutas, autoría y resultados técnicos. Las marcas visibles dentro de la imagen sí pueden identificar la experiencia. No se descargan modelos ni se habilitan proveedores alternativos.

| Criterio | Puntos | Evidencia |
| --- | ---: | --- |
| Identidad visual | 20 | Capturas |
| Jerarquía y composición | 15 | Capturas |
| Coherencia | 10 | Capturas |
| Legibilidad | 10 | Capturas |
| Integración con el fondo | 5 | Solo la escena visible |
| Facilidad de uso | 15 | Pendiente de pruebas con jugadores |
| Adaptación | 10 | Pendiente de contraste entre dispositivos |
| Animación | 5 | Pendiente de revisión en movimiento |
| Accesibilidad | 5 | Pendiente de controles y preferencias |
| Rendimiento | 5 | Pendiente de mediciones en hardware |

`--quality 90` exige al menos 54 de 60 puntos observables y ningún defecto bloqueante. Cuando se usa visión, `passed` indica si al menos una propuesta cumple esa meta parcial. `suggested` indica la mejor de ellas si se resuelve el empate. Los 40 puntos restantes continúan pendientes y el total queda sin calificación. La comparación nunca autoriza la publicación, la monetización o el uso comercial de recursos. Revisa los hallazgos de `review.json` y comprueba la propuesta en el juego.
