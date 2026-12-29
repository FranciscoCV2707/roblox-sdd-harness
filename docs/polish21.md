# Pulido de escenarios y controles

Empieza por una copia de la zona donde juega el usuario. Repite el mismo recorrido después de cada cambio. Todos los comandos operan en disco, sin credenciales ni conexión a servicios. El XML se lee como datos y los scripts incluidos permanecen sin ejecutar.

## Detectar y ajustar

```bash
python harness.py scene create Sala --layout arcade --stations 2 --out build/sala
python harness.py polish audit build/sala --target mobile
python harness.py polish refine build/sala --target mobile --out build/pulido
python harness.py polish audit build/pulido/candidate.rbxmx --target mobile
```

Se admite una [carpeta de escena](scene.md) verificada, un modelo `.rbxmx` o un lugar `.rbxlx` de hasta 32 MiB. En lugares con Workspace solo se cuenta el mundo presente allí. Las secuencias de fotogramas se leen en todo el archivo. Un lugar generado al arrancar por Luau puede dar `no_geometry`. Exporta un modelo local de las piezas creadas para revisar sus uniones.

En el ejemplo de dos estaciones se desactivan 16 sombras pequeñas. Quedan dos pasos estrechos junto a la entrada. Comprueba la escala con un avatar y decide si son accesos o remates de la pared. El informe conserva un máximo de cinco ejemplos por problema. Cada índice empieza en cero y sigue el orden de los Item en el XML.

- **Superficies y escala.** El barrido compara cajas rectangulares alineadas a los ejes, incluso con giros de 90°. Busca sólidos que se interpenetran, caras superpuestas con una distancia de hasta 0.002 studs, juntas abiertas de hasta 0.25 studs y pasos de menos de 2.5 studs entre muros altos. Una coincidencia puede ser intencional o quedar oculta a la cámara. Las mallas, giros libres y piezas incompletas dejan la revisión geométrica pendiente. A las 200 000 parejas, divide la escena si aparece `pair_budget`.
- **Colisiones y luz.** Revisa barreras invisibles, paredes móviles, sombras en adornos, luces de gran alcance y exposición extrema. Los límites de [rendimiento](performance.md) se complementan con presupuestos de trabajo del harness. Las piezas con `CastShadow` cuentan como candidatas a sombra, independientemente de la configuración gráfica efectiva.
- **Animación y efectos.** Una secuencia de menos de dos fotogramas o con tiempos repetidos merece revisión. Para los emisores activos se estima la carga sostenida sumando `Rate × Lifetime.Max`. Las ráfagas mediante `Emit` y las condiciones de visibilidad requieren una prueba en juego.

| Perfil | Piezas con sombra | Luces con sombra | Luces | Piezas móviles | Partículas estimadas | Rate por emisor |
|---|---:|---:|---:|---:|---:|---:|
| low | 80 | 1 | 12 | 40 | 500 | 25 |
| mobile | 240 | 3 | 30 | 120 | 1500 | 60 |
| desktop | 800 | 8 | 80 | 320 | 5000 | 180 |

`refine` requiere una carpeta nueva. Guarda `candidate.rbxmx` o `candidate.rbxlx` y `report.json`. Los grupos intentan apagar sombras en adornos anclados y pequeños sin contacto ni colisión, mantener las luces con mayor brillo por alcance y reducir emisión sin bajar de una partícula por segundo. Usa `--passes 1` para probar solo el primer grupo aplicable. Hay hasta cinco pasadas. Dos requieren activación explícita.

- `--seal-gaps` extiende un muro anclado hacia el muro contiguo de la misma sección y el mismo padre. La pieza ajustada debe carecer de hijos.
- `--separate-faces` mueve una placa anclada de hasta 0.25 studs de grosor y sin colisión, contacto ni hijos al exterior de su soporte. Requiere una cara coincidente y un soporte inequívoco.

Cada propuesta se vuelve a analizar. Se descarta el grupo si sube algún contador de carga, aparece una categoría de problemas, aumenta su frecuencia o el total de hallazgos no baja. Se verifican las propiedades modificadas y la jerarquía antes de guardar. Consulta `before`, `steps` y `after` y revisa la copia en una escena local de confianza. El ajuste puede conservar antiguos defectos o trasladarlos entre objetos. Los cambios aceptados deben integrarse en la fuente de la escena para sobrevivir a otra generación. Las aprobaciones siguen pendientes.

## Medir en una copia local de Studio

```bash
python harness.py polish probe build/game.rbxlx --out build/sonda
```

En una copia privada y revisada de ese lugar, pega `build/sonda/Polish.client.luau` en un LocalScript de StarterPlayerScripts. Usa Play local con PlaceId y GameId en cero. La sonda se detiene fuera de Studio. Espera dos segundos, luego empieza a caminar desde reposo, detente y repite. Durante 360 fotogramas recoge tiempos de render, cambios de orientación en Motor6D y variación de velocidad del cuerpo. Al terminar cuenta piezas, luces y emisores visibles para el cliente en Workspace. Los datos quedan en Output, sin nombres de jugadores. Copia solo el objeto JSON de la línea `POLISH21` a `build/muestra.json`. Descarta la copia instrumentada.

```bash
python harness.py polish audit build/game.rbxlx --target mobile --trace build/muestra.json
```

La huella rechaza datos de otro archivo base. La medición importada es una declaración editable, identificada como `trace.origin = declared`. El estado `studio_verified` continúa en falso. Para pruebas controladas del proyecto consulta [Studio](studio-test.md).

- La respuesta mide el tiempo desde que Humanoid indica movimiento en reposo hasta superar 1 stud/s horizontal. Una espera continua de medio segundo se cuenta como intento fallido. El percentil 95 por encima de 150 ms sugiere revisar aceleración o bloqueos. Mide aparte la entrada física, las señales del HUD y la confirmación del servidor.
- Investiga saltos de más de 60° por fotograma y cambios de velocidad superiores a 70 studs/s entre fotogramas. Una caída, un impulso diseñado o un corte de animación también pueden producirlos.
- Comprueba el peor fotograma y el percentil 95 con el mismo dispositivo y ajustes. Repite con partículas reducidas, con mando y con controles táctiles. Si falta el avatar, la información de movimiento puede quedar incompleta.

`audit --strict` devuelve error ante hallazgos estáticos o, si se importó una traza, ante alertas o muestras faltantes. Un análisis estático favorable por sí solo deja pendientes la experiencia con jugadores y el rendimiento real.
