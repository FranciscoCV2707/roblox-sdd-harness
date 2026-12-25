# Comparar dos versiones antes de decidir una actualización

Reúne dos periodos de la misma duración y población comparable. Abre la terminal de Windows en la raíz del proyecto y prueba los datos ficticios de [versions.json](../examples/metrics/versions.json).

```powershell
$panel = .\Roblox.cmd liveops --report examples/metrics/versions.json | ConvertFrom-Json
Invoke-Item $panel.panel
$panel.proposals
$panel.reach
```

En macOS o Linux usa `python3 harness.py liveops --report examples/metrics/versions.json`. El programa escribe un HTML local en `build/liveops/<huella>/index.html`. Se puede abrir sin conexión. El informe de consola también contiene la comparación en JSON. El panel usa datos agregados aportados por el titular. No consulta Roblox ni modifica precios, compras o publicaciones.

## Qué significan los resultados

En el ejemplo, 815 personas completan el tutorial y 430 activan el generador. Ahí se pierden 385. En teléfonos, los FPS del percentil 10 bajan de 32 a 23. Una caída de rendimiento podría contribuir al abandono, aunque el informe agregado no permite saber si se trata de los mismos jugadores.

Prueba una pista junto al generador sin modificar otras variables. Compara el avance de ese paso con la versión anterior en una ventana equivalente. Comprueba retención y finalización antes de decidir si mantener el cambio. Prueba la reducción de partículas por separado para distinguir sus efectos.

Las propuestas son hipótesis pendientes de revisión. La pista propone ganar tres puntos porcentuales en el paso con más pérdidas absolutas. Para dispositivos, el diagnóstico local sugiere investigar un percentil 10 inferior a 30 FPS, una pérdida de al menos 5 FPS o más del 1 % de sesiones con fallos. Esos umbrales sirven como punto de partida. Los datos pequeños o las diferencias de tráfico entre periodos pueden producir cambios por azar.

## Preparar un informe propio

Copia el ejemplo con otro nombre dentro del proyecto. Conserva únicamente agregados y marca `sample` como `false` cuando sustituyas todas las cifras. Evita nombres de personas, identificadores, mensajes, inventarios individuales y credenciales.

- **Periodos.** En `before` y `after`, usa versiones distintas y fechas completas AAAA-MM-DD, ambas incluidas. Compara ventanas ordenadas, sin solapamiento y de uno a 366 días.
- **Tutorial y misiones.** Usa de dos a diez nombres distintos en `steps`, idénticos para ambas versiones. La posición correspondiente en `metrics.funnel` cuenta jugadores únicos que alcanzaron esa etapa en orden. Mantén una misma cohorte para cada embudo. El primer valor puede ser menor que el total de jugadores.
- **Retención e ingresos.** Sigue [las definiciones de métricas](worldmetrics.md). Para D1 y D7 cuenta solo altas del periodo que ya pudieron volver el día correspondiente. Si no hay elegibles, usa cero en ambas cantidades. El informe muestra una raya cuando falta un denominador o una comparación. `earned_robux` es el agregado en Robux, sin conversión a dinero. `payer_pct` divide compradores únicos entre jugadores únicos.
- **Rendimiento.** Cada sesión pertenece como máximo a un grupo de `devices`. Usa `mobile`, `tablet`, `desktop`, `console`, `vr` u `other`. Registra sesiones con fallo en `crashes`, percentil 10 de FPS, percentil 95 de latencia en milisegundos y percentil 95 de memoria en MB. Mantén el mismo método de medición. Omite los grupos sin datos. El panel informa cuántas sesiones faltan por medir.
- **Productos.** Usa claves estables de catálogo con minúsculas, dígitos y guion bajo. `units` cuenta unidades y `earned_robux` los ingresos atribuibles del periodo. Se ordenan por unidades actuales. Para registrar un producto sin ventas introduce ceros. Si falta su fila, la comparación queda pendiente. La suma de ingresos atribuibles no puede exceder los ingresos totales.

Consulta la [documentación de retención](https://create.roblox.com/docs/production/analytics/retention) para interpretar cohortes. Una variación de ingresos no demuestra que una actualización sea la causa.

## Comprobar el alcance antes de publicar

```powershell
.\Roblox.cmd liveops --audience 16+
.\Roblox.cmd liveops --audience all
```

Para incluir tu revisión en el panel elige `audience` en el JSON. Deja `checks` vacío al comenzar. Solo registra valores booleanos para requisitos que realmente comprobaste. Una declaración completa nunca activa pagos ni concede autorización.

| Alcance | Campos de comprobación |
| --- | --- |
| 16+ y amigos de confianza | `good_standing`, `two_days`, `age_check`, `rating` |
| Todas las edades | Los anteriores más `age_method`, `two_factor`, `evaluation`, `rating_all` y al menos uno de `two_months` o `fee_covered` |

Para el primer grupo comprueba que la cuenta esté en buen estado, tenga al menos dos días, haya pasado la comprobación de edad y haya contestado la pregunta de contenido restringido y el resto del cuestionario si corresponde. El contenido puede limitar aún más la audiencia.

Para todas las edades verifica además el método apropiado para el titular, la verificación en dos pasos, la evaluación para Kids y Select y el cuestionario completo con clasificación admitida. `two_months` indica una suscripción activa de Roblox Plus o Premium durante dos meses consecutivos. `fee_covered` indica una tarifa de publicación ya cubierta para este juego. Si faltan ambas declaraciones, `possible_cost` avisa de un posible coste de plataforma. El harness no solicita el pago ni lo efectúa.

La lista refleja los [requisitos oficiales de publicación](https://create.roblox.com/docs/production/publishing/publish-games-and-places) revisados el 25 de diciembre de 2026. Verifícalos de nuevo al cambiar la audiencia o publicar una actualización. El titular conserva la decisión y la [auditoría comercial](productionaudit.md) sigue siendo independiente.
