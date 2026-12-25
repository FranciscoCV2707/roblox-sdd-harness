# Apoyo voluntario y pruebas de compras

Para un juego gratuito usa `"monetization": "free"` y omite `store`. Para títulos y estrellas usa `"cosmetics"` o `"support"`. Ambos modos ofrecen la misma mecánica sin ventajas competitivas. Omitir el catálogo en estos modos genera dos productos repetibles y dos pases en simulación.

Ejemplo de campos para la receta del juego

```json
{
  "monetization": "support",
  "store": {
    "universe": 0,
    "products": [
      {"key": "spark", "label": "Destello", "id": 0, "amount": 5, "version": 1}
    ],
    "passes": [
      {"key": "pioneer", "label": "Pionero", "id": 0}
    ]
  }
}
```

Se admite un mínimo de un artículo en total y hasta doce de cada tipo. Usa claves distintas en minúsculas, identifica la versión de la recompensa y define la cantidad de estrellas por compra. En ensayo todos los IDs son cero. Para configurar un catálogo real hacen falta el ID del universo y los IDs positivos y únicos del titular. El generador deja `enabled = false` en `src/shared/Offers.luau` incluso con IDs configurados. Studio simula los botones y descarta los resultados al salir. La CLI nunca activa ventas, cobra ni publica.

## Cómo revisar el resultado

1. Comprueba el informe de seis recorridos de progresión. El simulador recorre los objetivos, consume los materiales y compara puntos por ronda con y sin compras. Cubre las reglas declaradas y omite cálculos de ingresos.
2. Abre la copia de prueba en Studio. Verifica el panel de apoyo, el contador de estrellas, los títulos, los tamaños de pantalla y el juego completo sin pagar. Pulsa el pase para simularlo. El título se muestra sobre el personaje y puedes quitarlo o elegir otro. Revisa también una reaparición.
3. Antes de activar ventas manualmente en una copia controlada, revisa derechos comerciales, recompensas, protección de datos y titularidad de cada ID. Revisa [precios regionales](https://create.roblox.com/docs/production/monetization/regional-pricing) y [MarketplaceService](https://create.roblox.com/docs/reference/engine/classes/MarketplaceService). En el universo configurado el cliente consulta la oferta al cargar y de nuevo al pulsar. Si cambia el precio pide una nueva pulsación. El servidor verifica los pases con `UserOwnsGamePassAsync`.
4. Reserva el despliegue al titular. Comprueba por separado el comportamiento en una experiencia autorizada, la entrega de recibos pendientes, la reconexión y la recuperación ante errores. La prueba local no acredita el funcionamiento de las API en producción.

El servidor actualiza `SupportStars`, `CanSupport` y `HasPass_<key>`. Emite el evento local `ServerScriptService.Server.CommerceGranted` con jugador, tipo (`product` o `pass`), clave y cantidad cuando confirma una concesión nueva con el jugador presente. Una señal puede perderse si se desconecta el jugador. Consulta el registro para conocer su saldo.

## Integridad y migraciones

Conserva un solo `ProcessReceipt` de servidor. El módulo registra el ID de compra, producto, versión, cantidad y token junto al saldo en una sola operación [UpdateAsync](https://create.roblox.com/docs/cloud-services/data-stores). Un reintento recupera la concesión anterior. Un producto desconocido, un error de escritura o una colisión devuelve `NotProcessedYet`. Mantén los IDs anteriores disponibles para recibos pendientes y usa un nuevo ID al cambiar la recompensa.

El esquema 2 admite la forma heredada de `SupportStars_v1` con cinco estrellas por recibo. El historial conserva cada ID. Antes de alcanzar 11 900 compras por usuario prepara y prueba una migración de almacenamiento que mantenga la deduplicación. A partir de ese umbral el panel pausa los productos de ese usuario y reserva cien registros para recibos en tránsito. A los 12 000 registros se interrumpe la entrega de compras nuevas hasta migrar. El módulo no divide automáticamente el historial.

## Compatibilidad de la tienda anterior

Los comandos `shop` y `factory` del proyecto base siguen validando su plantilla de cuatro archivos. No instales esa tienda encima del catálogo generado. Si el plan base declara monetización, una tienda ausente o simulada bloquea la candidatura comercial aunque la simulación técnica pase. Para el modo activo, registra en `compliance/shop.json` el `digest` actual de `shop inspect --json`, `reviewed_on` en formato AAAA-MM-DD, `reviewer`, `observations` y los resultados booleanos de `ownership`, `regional_prices`, `receipts` y `rejoin`. Una revisión incompleta o anterior a un cambio de código invalida la candidatura. El archivo es una declaración del revisor y no sustituye las comprobaciones reales.


## Ensayo de saldos y títulos

`services.simulation.cohort` reúne 2048 jugadores simulados con Lune. Cada pareja recorre los mismos objetivos, algunos hasta una parada predefinida para verificar saldos intermedios. Si hay productos, uno de los dos simula un recibo y un reintento. Se exige la misma puntuación y que el segundo intento conserve la recompensa original. En diseños con parcelas o taller también se aplican sus reglas de producción, fabricación y compraventa en escenarios separados.

Los avisos señalan acumulación de fichas y sobrantes de materiales bajo esas reglas. Son ensayos de contabilidad. No predicen ingresos, abandono ni capacidad del servidor.

Cada pase concede un título equipable. El servidor valida la clave contra el catálogo y el permiso, y limita la frecuencia de cambios. Con `persistence` activado se restaura la preferencia al volver. Una preferencia guardada por sí sola nunca concede un pase. En Studio los ensayos omiten la tienda externa y caducan al cerrar.
