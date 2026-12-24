# Entrega de un juego

El control local de entrega enlaza criterios, pruebas y evidencia de una revisión concreta. El comando `release-check` sigue verificando la distribución del harness. Para saber si el juego está listo, usa `delivery check`. Ninguna de estas órdenes publica el lugar.

## Flujo

1. Aplica y revisa el [plan](gameplan.md). Usa `python harness.py delivery matrix` para listar las tareas y sus criterios, los ID y los procedimientos de Luau y Studio. Esta consulta funciona incluso antes de completar las tareas.
2. Revisa las aprobaciones de las especificaciones. Cada requisito `- **R1**:` debe tener una fila en `traceability.md`, por ejemplo `| R1 | RBX-001-R1 (luau) | aa1bb22 |`. Sustituye el ID y el commit por los de la implementación. Elimina los marcadores de trabajo propuesto solo al contar con evidencia.
3. Cuando finalices las tareas del tablero, registra los ID de Luau en `rbx.json` y en la salida TAP. Conserva los casos de Studio que generó el plan. Configura los controles adicionales que correspondan antes de verificar.
4. Ejecuta `python harness.py verify`. Si tu juego pide bots, dos clientes, modelos revisados o capturas, prepara también esos resultados como se indica más abajo.
5. Ejecuta `python harness.py delivery sheet`. La orden genera una ficha de Studio nueva en `build` e imprime su ruta. Usa el lugar verificado para comprobar los casos. Completa `tester`, `device`, `observed` y, donde corresponda, `measurements`. Marca `passed` solo después de comprobar cada paso. Conserva el resto de la ficha. Si ya existe, edítala en su ubicación. La orden nunca sobrescribe observaciones.
6. Ejecuta `python harness.py delivery check`. El resultado JSON indica `ready`, `gaps` y el estado de cada criterio. El proceso devuelve 1 cuando la entrega está bloqueada. Consulta las causas antes de intentar corregir nada. Un error de ficha puede dejar pendientes todos los casos manuales.

Las huellas cubren la compilación, el código, el tablero, las aprobaciones, las especificaciones y el TAP. Repite `verify` tras modificarlos. Un cambio en las capturas o en el inventario revisado puede requerir otra ficha. Las observaciones del equipo son declaraciones locales. El control no autentica al firmante, no consulta el historial remoto y no autoriza la publicación.

## Controles adicionales por juego

Añade una sección `delivery` a `rbx.json` solo con los controles necesarios. Este ejemplo pide una simulación, una sesión con dos clientes y una captura para un criterio de Studio.

```json
{
  "delivery": {
    "bots": {"players": 8, "rounds": 2, "seed": 42},
    "multiplayer": {"min_fps": 30, "max_memory_mb": 2000},
    "visual": {
      "islas-movil": {
        "case": "RBX-001-R2",
        "device": "Emulador táctil 1280 por 720",
        "camera": "Salida de la primera isla",
        "tolerance": 8,
        "max_percent": 1
      }
    }
  }
}
```

- **Bots.** Ejecuta `python harness.py bots --players 8 --rounds 2 --seed 42`. Se comprueban el adaptador, los parámetros, el total de rondas, la huella del código y la traza si se incluyó. [Adapta la lógica](bots.md) para probar las reglas del juego. La base solo comprueba la geometría de aparición.
- **Multijugador.** Sigue la [prueba de dos clientes](studio-test.md) después de verificar la compilación. Se cotejan la copia de QA, la sesión y los datos de ambos clientes. Los umbrales se vuelven a evaluar aunque el informe diga que pasó. Una sección `multiplayer` vacía exige la sesión sin umbrales adicionales. Omite la sección si no corresponde. No prepares otra copia de QA después de registrar el resultado.
- **Interfaz y cámara.** Guarda la referencia revisada en `tests/visual/islas-movil.png` y una captura nueva en `build/captures/islas-movil.png`. Usa el mismo dispositivo, resolución, cámara y estado. Se comparan los PNG y sus huellas. La ficha añade un caso para confirmar manualmente que la interfaz es legible y que la cámara coincide. El sistema no identifica el dispositivo a partir del PNG.
- **Modelos de biblioteca.** Registra los identificadores usados en `delivery.models`, por ejemplo `["ph-classic_laptop"]`. Usa [la biblioteca](library.md) para revisar y copiar el modelo, y registra la escena con `assets library track`. También se comprueban automáticamente las copias que tienen `usage.json` en `build/imports`. Un candidato sin revisar no acredita permiso.
- **Archivos de arte propios y CC0.** En `delivery.assets` registra cada ruta del plan que empiece por `assets/`, además de los modelos GLB, glTF, FBX y OBJ locales en esa carpeta. Las referencias del manifiesto de arte se auditan por separado. Para cada ruta incluye `license` con valor `own` o `CC0-1.0`, `author`, `evidence`, `sha256` y `reviewed` con valor verdadero tras la revisión humana. Para CC0, añade `source` e indica direcciones HTTPS en `source` y `evidence`. El control revisa la declaración y la identidad de los bytes. El responsable comprueba los derechos y registra aparte los recursos que existan exclusivamente en Roblox.
