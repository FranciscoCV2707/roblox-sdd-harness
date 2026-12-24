# Tienda opcional y pruebas sin Robux

El módulo ofrece un título permanente de Mecenas y cinco estrellas de apoyo por compra repetible. Son elementos cosméticos visibles en la tienda del jugador. El juego base conserva su recorrido gratuito. El instalador queda fuera del flujo automático de generación. Usa un proyecto separado para la primera prueba, en especial si el plan del juego excluye las compras.

```powershell
.\Roblox.cmd shop test
.\Roblox.cmd shop install
.\Roblox.cmd shop test
.\Roblox.cmd shop inspect --json
.\Roblox.cmd verify
```

En Linux y macOS usa `python3 harness.py` en lugar de `.\Roblox.cmd`.

1. El primer `test` ejecuta en Lune las funciones de servidor con un almacén en memoria. No inicia una sesión de Roblox.
2. `install` crea únicamente `src/server/ShopLedger.luau`, `src/server/Shop.server.luau`, `src/shared/ShopCatalog.luau` y `src/client/Shop.client.luau`. Se detiene ante destinos ocupados o conflictos de recibos detectados. El catálogo tiene ventas desactivadas e IDs en cero.
3. El segundo `test` prueba el módulo ya instalado. Los seis casos cubren interrupciones, confirmación del saldo, repetición de recibos, intercalado de actualizaciones de dos servidores, perfiles separados, datos inválidos y consultas del pase. La evidencia de `build/shop-test.json` queda vinculada a las huellas de código y pruebas.
4. Abre `build/game.rbxlx` en Studio y comprueba el panel de prueba con ratón, mando y pantalla táctil. Simula dos paquetes y el pase. Debes ver diez estrellas y el título Mecenas. Repite la sesión y comprueba que se pierdan los datos ficticios. Studio fuerza la simulación de interfaz incluso con un catálogo configurado. El servidor sale antes de abrir DataStore.

## Antes de habilitar ventas

Solo el titular configura manualmente `ShopCatalog.luau` con el identificador del universo, el producto repetible y el pase de su propia experiencia. El ID del universo es distinto del identificador del lugar. Conserva el formato y cambia `Enabled` únicamente cuando la revisión de licencias, controles, precios y recompensas esté completa. La CLI nunca crea productos ni habilita ventas. La interfaz consulta los precios de Roblox para el jugador y mantiene desactivadas las ofertas sin datos válidos.

- Usa una única asignación de `MarketplaceService.ProcessReceipt`. La confirmación de la ventana del cliente no concede productos. El servidor valida el ID y guarda recibo y saldo con una operación `UpdateAsync` en `SupportStars_v1`. Si la persistencia falla devuelve `NotProcessedYet`. Los reintentos usan `PurchaseId`. El título depende de una consulta de propiedad desde el servidor.
- Esta versión usa un solo producto y un pase. Mantén la relación entre ID y recompensa estable mientras existan recibos pendientes. No compartas el almacén con un sistema que sobrescriba el perfil al salir. Antes de escalar, mide el tamaño del historial por jugador y planifica una migración que conserve los recibos. El historial crece y el límite de DataStore puede impedir concesiones nuevas.
- `shop inspect` valida el contrato de esta plantilla. Una tienda personalizada o varios manejadores requieren adaptar el verificador y las pruebas. Su resultado favorable acredita únicamente las comprobaciones locales. Revisa por separado la propiedad de los IDs, el alcance de la cuenta y el funcionamiento del servicio real.
- Compara el tiempo y el progreso de jugadores sin compra con la configuración opcional mediante [el simulador de economía](economy.md). En esa simulación los precios y el pago son unidades del juego. Evita convertirlos en importes reales o equipararlos a las ventas de esta tienda. El módulo excluye recompensas pagadas de contenido aleatorio.

Consulta [productos de desarrollador](https://create.roblox.com/docs/production/monetization/developer-products), [pases](https://create.roblox.com/docs/production/monetization/passes), [precios regionales](https://create.roblox.com/docs/production/monetization/regional-pricing) y [MarketplaceService](https://create.roblox.com/docs/reference/engine/classes/MarketplaceService). Repite `shop test`, `verify` y la [revisión de derechos](rights.md) tras cada cambio.
