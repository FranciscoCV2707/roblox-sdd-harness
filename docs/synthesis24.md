# Cómo aprovecha el torneo las propuestas externas

Cada plaza local produce un proyecto jugable del mismo diseño, con nueve componentes intercambiables. Una propuesta externa puede influir en la selección incluso si tiene otra jerarquía de Studio. El torneo busca equivalentes entre los módulos propios que ya construyó. Por ejemplo, si observa una cámara de 73 grados en una propuesta, puede elegir el encuadre de C, aunque la propuesta haya llegado por otra plaza.

La síntesis funciona con las herramientas locales. No llama a modelos, no gasta créditos ni publica juegos. Sin propuestas externas conserva la selección normal de `variants merge`. La generación de una propuesta por un servicio externo depende de las capacidades y el cupo de ese servicio.

## Qué compara

Los archivos recibidos permanecen en `.agent-team/tournaments/<id>/objects/`, identificados por su SHA-256. El informe compara cada par, indica si coincide el XML y enumera los servicios con el mismo árbol de instancias. El porcentaje de líneas coincidentes usa una muestra acotada de código. Puede reflejar plantillas comunes y solo sirve para señalar qué revisar. El torneo cuenta una sola vez los árboles con la misma huella.

El análisis estático utiliza rutas inequívocas y valores XML acotados. Omite los controles marcados como invisibles o desactivados. No ejecuta las fuentes de terceros ni traslada sus scripts, modelos, textos o identificadores de recursos al proyecto final.

| Pieza local | Señal que puede observar | Cómo elige entre opciones admitidas |
| --- | --- | --- |
| Mapa | Al menos tres posiciones distintas de aparición o de piezas con un ProximityPrompt directo | Hasta 48 studs de extensión en X y Z prefiere una ruta conectada corta. Con más extensión prefiere una larga. |
| Mecánicas | Objetivo declarativo opcional | Regla local solicitada con activaciones en la simulación. |
| Interfaz | Contraste mínimo de texto sobre fondo opaco de al menos 4.5 a 1, con colores Color3 | Maximiza el contraste mínimo. También puede optimizar el tamaño táctil o la cobertura por encargo. Exige seis tamaños de pantalla, 44 px táctiles y contraste de 4.5 a 1. |
| Cámara | FieldOfView de Camera en Workspace | Compara el encuadre horizontal estimado a partir de 70 grados. El módulo aplica un desplazamiento relativo durante el juego. |
| Iluminación | Contrast de ColorCorrectionEffect en Lighting | Prefiere el ajuste de contraste más cercano. |
| Interacción | FillTransparency de Highlight en Workspace | Prefiere la transparencia de foco más cercana. |
| Botones | Thickness de UIStroke en un botón de StarterGui | Aproxima el grosor del borde de respuesta. |
| Señales | Ancho proporcional de un Frame dentro de SurfaceGui | Aproxima la longitud de la marca de orientación. |
| Audio | HighGain de EqualizerSoundEffect en SoundService | Aproxima el ajuste de agudos en los efectos propios. |

Estas señales describen el archivo guardado. Una interfaz creada exclusivamente por Luau durante la partida puede quedar sin evidencia. Una cámara guardada puede ser la del editor. Los valores son preferencias de diseño provisionales y requieren una prueba en Studio.

## Objetivos opcionales por plaza

Cuando el juego se construye en tiempo de ejecución, el generador puede describir sus preferencias en el propio XML. En `ReplicatedStorage` crea un `Folder` llamado `SDD24Behavior` con uno o más `StringValue` directos. Cada nombre y cada valor deben coincidir con la tabla de abajo. Por ejemplo, una instancia llamada `mecanicas` con `Value` igual a `relay` solicita la regla de relevos. Un elemento inesperado o un valor fuera de catálogo invalida todo el bloque. El informe lo marca con `embedded.valid` en falso. La declaración es una preferencia y requiere verificación durante el juego.

Para afinar la comparación, antes de fusionar puedes añadir `.agent-team/tournaments/<id>/behaviors/b.json` para el donante B. La síntesis funciona sin este archivo. Sustituye la huella del ejemplo por los 64 dígitos hexadecimales del nombre del XML recibido, excluyendo la extensión.

```json
{
  "schema": 1,
  "place_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "targets": {
    "mapa": "compact",
    "mecanicas": "rescue",
    "interfaz": "touch"
  }
}
```

Incluye al menos un objetivo. El documento admite hasta 2048 bytes. Se rechazan campos adicionales o duplicados, instrucciones, código, IDs de recursos, enlaces simbólicos y huellas ajenas al XML.

| Campo | Opciones disponibles |
| --- | --- |
| `mapa` | `compact` busca una ruta corta y `spacious` una larga. |
| `mecanicas` | `streak` A, `rescue` B, `relay` C, `pulse` D, `rhythm` E o `reserve` F. La regla debe existir en el conjunto generado. |
| `interfaz` | `contrast` maximiza la legibilidad estimada, `compact` reduce la ocupación máxima y `touch` amplía el área táctil. |

Para cada pieza se prioriza el JSON local, después la declaración incluida en el XML y por último la preferencia inferida. El informe conserva la lectura original para revisión. Si los donantes discrepan sobre un objetivo categórico, gana el más frecuente. En un empate se mantiene el ganador local. Para los valores numéricos se usa la mediana por plaza y después la mediana entre plazas.

## Segunda ronda y comprobación

La comparación local conserva los bloqueos de la rúbrica, las pruebas de juego y el rendimiento. Solo se propone un cambio si la clasificación de esa pieza depende exclusivamente de comprobaciones técnicas. El perfil debe igualar o superar la puntuación de A y quedar a tres puntos o menos del ganador técnico. Entre candidatos igualmente cercanos se prefiere la mejor puntuación y, en empate, la selección previa.

Se ensaya cada cambio sobre los anteriores que ya pasaron. El harness compone el XML local con Lune, comprueba tipos y reconstruye el árbol con Rojo. Con corrección automática descarta los cambios que fallen y continúa desde la última selección válida. En modo estricto se detiene al fallar una comprobación. La fusión definitiva vuelve a construir el proyecto y audita su reproducibilidad. Para proteger evaluaciones previas, un final con mediciones o regresiones requiere otro experimento.

El informe queda en `.agent-team/tournaments/<id>/synthesis/<sha256>.json`. En `donors` se conservan huellas, observaciones y derechos pendientes. En `comparison.pairs` aparecen las coincidencias y en `second_round.decisions` se puede consultar cada objetivo, lectura, criterio de selección y resultado del ensayo. La selección final está en `selection` y los archivos de entrega en `merge`. Las letras de la selección identifican módulos locales.

Revisa `audit.regressions` y `audit.pending` antes de distribuir el juego. Una auditoría reproducible deja pendientes los permisos, las capturas y las pruebas con jugadores que aún falten. El torneo nunca declara derechos sobre las entregas externas ni aprueba automáticamente la publicación.

Para comprobar el resultado otra vez, sustituye `torneo` por el ID del experimento local.

```bash
python harness.py variants audit torneo
```
