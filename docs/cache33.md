# Reutilizar medios durante las correcciones

Desde la versión 33, `game create` y `game preview` pueden recuperar recursos de compilaciones anteriores del mismo ID. Si cambias una regla en Luau, el harness comprueba los archivos aprobados, reutiliza los derivados compatibles y vuelve a analizar y compilar el candidato modificado. Todo ocurre en el equipo local y sin turnos de Herdr.

## Consultar el resultado

En un proyecto de la versión 33 con medios generados, consulta `game status`. En una galería, compara dos versiones de la escena con el mismo ID.

```powershell
.\Roblox.cmd game status mi-juego
.\Roblox.cmd game preview patio --scene escena.json
```

El campo `media_cache` corresponde a la preparación de esa compilación. Reabrir una compilación idéntica conserva su informe.

| Campo | Contenido |
|---|---|
| `reused` | Derivados recuperados tras comprobar sus archivos y su informe |
| `generated` | Derivados producidos para esa compilación |
| `rechecked` | Entorno y kit que vuelven a pasar por sus validaciones locales |

Por ejemplo, si cambias la forma de una farola, se regenera `models/Farola` y también la superficie `art/Metal` vinculada a ella. Otra farola con receta intacta puede seguir utilizando sus archivos existentes.

## Condiciones de reutilización

- Cada modelo original y cada superficie tiene su propia huella. Intervienen la receta, el perfil de modelos, el generador, el entorno de ejecución y, cuando se usa, el ejecutable de Blender y sus scripts.
- Las previsualizaciones de audio comparten una semilla y se regeneran juntas. Se validan las muestras locales y los permisos de los alias utilizados, incluso ante un posible acierto.
- Los controladores del entorno se forman desde los datos vigentes. El XML autorizado del kit y su selección se vuelven a comprobar. Las licencias y los créditos se calculan para los modelos que realmente se incluyen.
- Los derivados se copian únicamente desde rutas previstas del mismo proyecto. Se evita importar archivos desconocidos o enlazados. Una discrepancia en una copia anterior obliga a generar de nuevo el componente afectado. Si se detecta un cambio en el candidato activo, se mantiene el bloqueo de integridad.
- Las capturas, las observaciones de Studio, los resultados de juego y las aprobaciones humanas permanecen ligados a su propia compilación. Nunca se copian con los medios.

Los recibos utilizan los directorios de salida existentes. Las vistas previas buscan también entre los ocho índices recientes del mismo ID. No borres los candidatos vinculados a tu proyecto. Los proyectos abiertos con esquemas anteriores conservan su contrato original.

## Comprobar una regeneración

Para omitir las coincidencias de medios temporalmente, establece `RBX_FRESH_MEDIA=1` en la terminal antes de generar el candidato. Para una comprobación en una carpeta limpia elige otro ID de vista previa. Este ejemplo restaura el valor previo en PowerShell.

```powershell
$previo = $env:RBX_FRESH_MEDIA
try {
    $env:RBX_FRESH_MEDIA = "1"
    .\Roblox.cmd game preview patio-revision --scene escena.json
} finally {
    $env:RBX_FRESH_MEDIA = $previo
}
```

`HARNESS_FRESH=1` también desactiva la reutilización de derivados. Las comprobaciones completas siguen siendo necesarias antes de entregar el juego.
