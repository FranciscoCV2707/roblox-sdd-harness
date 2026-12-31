# Incorporar modelos 3D con permiso

El kit lleva modelos estáticos de Studio al proyecto Rojo, con sus medidas, el origen y las pruebas de permiso. Sirve para objetos de escenario y para prototipos clonables. Un esqueleto, un controlador o una animación requieren otro flujo.

## Antes de programar

1. Prepara el lote con la [herramienta de modelos](../.claude/skills/modelos-3d-con-permiso/SKILL.md). Revisa derechos, imágenes, procedencia, estilo y coste geométrico. Conserva los originales, sus comprobantes y la confirmación humana en almacenamiento privado.
2. Prueba primero unos pocos modelos. El [importador de Studio](https://create.roblox.com/docs/studio/importer) permite desactivar **Upload to Roblox** para iterar. Para el kit definitivo necesitas identificadores de Roblox y acceso a los recursos desde el juego. Solo el titular decide qué subir y cuándo.
3. Prepara la carpeta del kit a partir del archivo de Studio. En los ejemplos se llama `kit` y está dentro del proyecto. Mantén el lote y las evidencias fuera de Git. Repite la vista previa al sustituir recursos.

```powershell
.\Roblox.cmd game preview galeria --kit kit
.\Roblox.cmd game preview calle --scene escena.json --kit kit
.\Roblox.cmd game create mi-juego --design idea.md --kit kit --auto-coverage --no-extra-cost
.\Roblox.cmd game revise mi-juego --file plan.json --kit kit
```

`preview` genera una galería local si omites `--scene`. Abre la salida `place` en Studio y pulsa **Play**. Comprueba la escala, el suelo, la orientación, los colores, las texturas, la colisión y la disponibilidad de los recursos. Revisa los créditos con el ratón y con controles táctiles. El archivo compilado por sí solo no acredita estas observaciones.

La vista previa no abre Herdr ni publica contenido. El ejemplo de `create` conserva el diseño sin gastar turnos hasta confirmar la cuota incluida. Sigue el [flujo de aprobación y pruebas](../README.md#usar-las-cuatro-ia). Con `revise` se puede incorporar o sustituir el kit. Revisa los cambios y la nueva huella antes de aprobar.

## Contrato de colocación

Ejemplo de `escena.json` con una farola fija y un coche que solo aparece durante la partida.

```json
{
  "model_profile": "mobile",
  "kitstage": {
    "places": [
      {"id": "Farola1", "model": "Farola", "at": [12, 0, -8], "turn": 90, "scale": 1, "collide": false}
    ],
    "dynamic": ["Coche"]
  }
}
```

Si hay kit, el plan debe declarar `kitstage`. Se acepta `places` vacío cuando hay alias en `dynamic`. Solo los modelos seleccionados llegan al proyecto. Las IA reciben los alias, las medidas en studs, el número de triángulos, una descripción corta y una marca de crédito cuando corresponde. El coordinador mantiene los enlaces, huellas de procedencia, revisores e identificadores de recursos fuera del mensaje.

El servidor crea las colocaciones en `Workspace.GameKit`. `at` indica el suelo debajo del centro. `turn` indica grados alrededor de Y. `scale` es uniforme, de 0.25 a 4. La colisión está desactivada por defecto. Las tareas pueden clonar los alias declarados en `dynamic` desde `ReplicatedStorage.HarnessKit` y deben controlar la escala, posición, cantidad simultánea y limpieza de los clones.

La partida necesita un criterio manual de Studio que mencione los modelos. Si hay atribuciones obligatorias, el criterio debe incluir la revisión de créditos o añadir un criterio manual específico. El harness prepara `CREDITOS.md`, el módulo `ReplicatedStorage.Shared.Credits` y una pantalla adaptable de créditos cuando corresponde. Comprueba que la interfaz del juego deja accesible el botón. Conserva el texto completo de las atribuciones y los enlaces de licencia en los materiales de distribución.

## Comprobaciones y límites

- `kit.json` y `kit.rbxmx` admiten hasta 16 MiB cada uno. El kit admite hasta 64 alias y 4,096 instancias. Se rechazan código y clases ajenas a los modelos estáticos.
- Se comprueban el hash del XML, los identificadores de mallas y texturas, el número de mallas, la caja de cada pieza según su rotación y el tamaño final. El glTF original y el XML de Studio son formatos distintos. Comparar sus medidas y revisar las huellas no demuestra la autoría ni garantiza que representen el mismo objeto. El titular comprueba la importación.
- Se admiten originales propios, CC0, CC BY 3.0 y 4.0, MIT con aviso completo y permisos revisados de contrato o de herramientas de IA. Exige una declaración válida y evidencia coherente. La licencia del catálogo no cubre automáticamente sus modelos. Guarda las autorizaciones específicas para imágenes, marcas y personajes cuando correspondan.
- El límite es de 256 colocaciones y 8,192 piezas estáticas de kit en la escena. El informe distingue el coste de las colocaciones y los triángulos por clon. Los siguientes valores son objetivos internos de advertencia. Se debe medir el rendimiento en el teléfono de destino.

| Perfil | Triángulos colocados | Piezas colocadas |
| --- | ---: | ---: |
| `mobile` | 50,000 | 500 |
| `standard` | 100,000 | 1,000 |
| `full` | 250,000 | 2,000 |

Las piezas construidas por el generador local tienen su propio presupuesto. Evita multiplicar una malla costosa aunque cada instancia por separado esté dentro de los límites. Revisa también el consumo de texturas y las vistas donde se ve la mayor parte del mapa.
