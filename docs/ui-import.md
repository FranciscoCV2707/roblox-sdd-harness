# Intercambiar interfaces, iconos y modelos sin servicios externos

Estos comandos trabajan con **archivos locales que ya tienes**. No requieren servidores, cuentas, Docker ni paquetes de Python. No hacen llamadas a APIs, no ejecutan scripts del archivo y no publican activos. Usar un generador externo por separado puede consumir créditos o depender de tu equipo.

Guarda tus exportaciones en una carpeta de trabajo dentro del proyecto, por ejemplo `build/entrada/`. Usa rutas relativas, con barras `/` y sin enlaces. Conserva una copia de los originales y los avisos de licencia fuera de build. Los JSON de entrada admiten hasta 12 MiB. Revisa los textos antes de versionarlos.

## Convertir una interfaz

Prueba una de estas dos rutas desde la raíz del proyecto. En Linux sustituye `python` por `python3`.

```powershell
python harness.py ui import-blox viaje build/entrada/blueprint.json --theme orbita
python harness.py ui import-figma taller build/entrada/figrbx.json --theme bosque
```

Cada conversión crea un borrador editable en `ui/ID/ui.json`. Usa un identificador nuevo si ya existe. Se conserva el original. El tema predeterminado es laguna. Para las operaciones posteriores consulta [la guía de interfaz](ui.md).

- **BloxUI** admite [Blueprint v1](https://github.com/YesnielX/bloxmaps/blob/40917c59954a3586634641306482031ab128a007/docs/BLUEPRINT.md) con meta, screens y HUD opcional. Conserva títulos, botones, enlaces Open, carteles, textos, objetivos y una selección de controles y nombres de artículos. Aplana pestañas. El HUD admite botones individuales y etiquetas de monedas y salud sin conectarlas a datos de jugadores. Los ajustes Toggle conservan el valor inicial y XPBar conserva el progreso. Los botones remotos, de compra o de pase se reducen a texto. Se descartan precios, recompensas, identificadores de productos, código y recursos gráficos. No procesa el Brief ni el código Luau de un plugin.
- **Figma** admite el paquete creado con Download JSON de [figrbx](https://github.com/thynomex/figrbx/blob/4803ab81b2a1347dfee8d5c69f49287f24cbc20c/packages/figma-plugin/src/ui.ts), su árbol ODT v1 o un [documento JSON de Figma](https://developers.figma.com/docs/rest-api/file-node-types/) ya exportado. Cada marco principal se interpreta como pantalla. Usa capas visibles de texto y nombres como `Seguir_button` o `Bolsa_open:Mochila` para señalar botones o destinos. Un marco seleccionado en figrbx produce una pantalla. No se descodifican imágenes incrustadas, URLs, archivos .fig ni efectos.
- **Adaptación**. Los dos importadores usan el diseño adaptable del harness. Reorganizan las pantallas y crean enlaces de ida y vuelta cuando faltan. Los botones sin destino compatible emiten eventos locales sin implementar la mecánica del juego. Revisa los avisos de la conversión, el foco y los controles en Studio. Distingue las pantallas con nombres cortos y limita el conjunto a 12 pantallas, 24 controles por pantalla contando la navegación y 48 caracteres por control.

Ejemplo pequeño de entrada para `import-blox` creado para probar el intercambio.

```json
{
  "version": 1,
  "meta": {"title": "Ruta de las nubes"},
  "screens": [
    {"id": "base", "title": "Hangar", "sections": [
      {"kind": "Buttons", "buttons": [
        {"label": "Preparar vuelo", "action": {"kind": "Open", "target": "vuelo"}}
      ]}
    ]},
    {"id": "vuelo", "title": "Tripulación", "sections": [
      {"kind": "Text", "body": "Elige el siguiente destino"}
    ]}
  ],
  "startScreen": "base"
}
```

## Extraer posiciones de un plan de BloxMaps

```powershell
python harness.py ui import-map costa build/entrada/plan.json
python harness.py scene create "Costa" --zones build/ui/costa/zones.json --out build/costa
python harness.py scene audit build/costa --zones build/ui/costa/zones.json
```

El [plan BloxMap v1](https://github.com/YesnielX/bloxmaps/blob/40917c59954a3586634641306482031ab128a007/src/MapGen/World/Plan.luau) identifica cada marcador con kind y p, un vector de tres coordenadas. Se admiten de 1 a 1200 marcadores. Cada posición se representa mediante una señal sin colisión para estudiar la distribución. Tendrás que diseñar el terreno, las superficies transitables, la iluminación y las reglas. No se transfieren prefabricados ni bibliotecas privadas.

## Inspeccionar gráficos de Pixel Studio y Effigy

```powershell
python harness.py ui inspect-pixel build/entrada/pixel/manifest.json
python harness.py ui icons --pixel-studio build/entrada/pixel/manifest.json
python harness.py ui inspect-effigy build/entrada/figura/model.glb
```

- Descomprime previamente un paquete de confianza de Pixel Studio. Para el perfil [portable-v1](https://github.com/alanfrigo/pixel-studio/blob/cd5a9ca4e07669ab8090c396f50ce6d1d9761a95/schemas/v1/manifest.schema.json) se verifican las rutas PNG dentro del paquete, el tamaño, SHA-256, dimensiones y decodificación. Se admiten PNG RGB o RGBA de 8 bits sin entrelazar. Hasta 512 entradas de archivos, 64 MiB de PNG y 16 megapíxeles acumulados. El informe enumera los PNG útiles y cuántos archivos de otros tipos quedaron sin revisar. Para empaquetarlos, usa una celda de `ui icons --size` que cubra la imagen mayor (hasta 512 px), con un máximo de 128 recortes en un atlas de hasta 2048 px. Divide los lotes grandes antes de exportarlos. No se certifica el esquema completo.
- Para [Effigy](https://github.com/SifuInTheShell/Effigy/tree/84b54e7c1785f5419a983d4da7276f61c4298ed9) se inspecciona un GLB autocontenido de hasta 64 MiB. Junto al modelo se buscan `LICENSES.json` y `CREDITS.txt`. El informe enumera huellas y faltantes sin invocar la GPU ni ejecutar Effigy. Para revisar la malla continúa en el [taller 3D](production.md).

## Permisos para monetizar

La integración intercambia datos. No incluye los motores, modelos ni catálogos de terceros. [BloxMaps y BloxUI](https://github.com/YesnielX/bloxmaps/blob/40917c59954a3586634641306482031ab128a007/LICENSE) usan FSL-1.1-ALv2 en la revisión consultada, con restricciones de competencia. [figrbx](https://github.com/thynomex/figrbx/blob/4803ab81b2a1347dfee8d5c69f49287f24cbc20c/LICENSE), [Pixel Studio](https://github.com/alanfrigo/pixel-studio/blob/cd5a9ca4e07669ab8090c396f50ce6d1d9761a95/LICENSE) y [Effigy](https://github.com/SifuInTheShell/Effigy/blob/84b54e7c1785f5419a983d4da7276f61c4298ed9/LICENSE) indican MIT para su código. Los permisos sobre fuentes, gráficos, marcas, modelos y resultados de proveedores requieren revisión por separado.

Todos los comandos devuelven la huella de la fuente junto con `rights=pending`, `approved=false` y `published=false`. Guarda el resultado y registra el origen, autor, alcance comercial, licencia, créditos y evidencia en el [control de derechos](rights.md). Un archivo de licencia presente o un hash coincidente por sí solos no autorizan el uso en un juego monetizado.
