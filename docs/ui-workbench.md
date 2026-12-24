# Editor de interfaces sin conexión

Abre el archivo indicado en `board` después de compilar un diseño de formato 2 con `ui build`. Contiene los datos, las máscaras de iconos y los controles del editor. No necesita un servidor. El formato 1 conserva la vista previa anterior.

## Comparar composiciones

1. Selecciona una pantalla de la izquierda. En **Distribución** prueba dos formas de resolver la misma tarea. Para una mochila compara la lista con detalle y el selector radial. Mueve el puntero o el foco sobre los objetos para cambiar la ficha.
2. Activa **Grises**. Si el objetivo desaparece al quitar el color, cambia la jerarquía antes de retocar la paleta.
3. Selecciona una **Familia**. Esto sustituye el estilo y la paleta de todas las pantallas por los valores iniciales de la familia. Después puedes personalizar tipografía, colores predefinidos, espaciado, radio, contorno, densidad y duración en milisegundos. La distribución y los textos de cabecera se editan por pantalla.
4. Prueba las seis dimensiones, especialmente móvil horizontal y teléfono compacto. Comprueba también el área segura, el texto ampliado, la reducción de movimiento y las tres condiciones de iluminación. Los selectores anchos pueden pasar a listas o cuadrículas cuando falta espacio.
5. Usa Tab, flechas y Enter para comprobar la navegación. Al volver a una pantalla el editor intenta recuperar el foco en el último control utilizado. Los interruptores cambian localmente. Las acciones de juego se ven en el registro inferior y nunca invocan compras, recompensas ni conexiones.

## Conservar una variante

Elige **Guardar JSON** y coloca la descarga en el proyecto, por ejemplo en `build/alternativa.json`. Importa el diseño con un identificador libre. En Windows, desde la raíz, ejecuta lo siguiente.

```powershell
.\Roblox.cmd ui init alternativa --design build/alternativa.json
.\Roblox.cmd ui check alternativa
.\Roblox.cmd ui build alternativa --studio
```

El archivo solo guarda el diseño. Las preferencias de prueba, el foco, los interruptores activados y la iluminación se descartan. **Restaurar** recupera el diseño incrustado. Cerrar el navegador sin descargar pierde la edición.

El diagnóstico en el HTML corresponde a la compilación original. Las fuentes del sistema, los materiales, la luz, el tamaño del texto y el encuadre son aproximaciones. Verifica en [Studio](ui-studio.md) los controles, las áreas seguras reales, los modelos 3D y los recorridos sobre la escena definitiva. El editor no otorga permisos sobre los recursos ni sustituye la evaluación de jugadores.
