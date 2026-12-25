# Montar arte estático en una partida de Roblox

Usa [ArtMount](../tools/studio/ArtMount.luau) para colocar una malla aprobada en una mesa, peana, baldosa o soporte invisible. La plantilla importada se conserva en el servidor. Cada estación recibe una copia propia. La colisión, las zonas de interacción, los indicadores y las reglas siguen en los objetos del juego.

## Preparar una copia local

1. En Studio importa el GLB con el [importador 3D](https://create.roblox.com/docs/studio/importer). Para la primera prueba local desactiva **Upload to Roblox**. Verifica la procedencia, los permisos comerciales y las texturas antes de distribuir el recurso.
2. Agrupa las piezas en un **Model** llamado `Exhibit` bajo `ServerStorage`. Si el mapa se regenera, conserva la plantilla fuera de la jerarquía que se destruye. Orienta su eje vertical hacia +Y y el frente hacia +Z local del modelo. La base de su caja se centra en la cara superior del soporte. Su frente apuntará al +Z del soporte, en sentido opuesto a `LookVector`.
3. En un juego generado con Rojo copia `tools/studio/ArtMount.luau` a `src/server/ArtMount.luau` y sincroniza. También se puede crear un ModuleScript llamado `ArtMount` en Studio y pegar el archivo. Guarda la plantilla importada en la copia local que usas para probar. Un lugar recién compilado desde el código necesita recuperar esa plantilla.
4. Añade el ejemplo como `src/server/Exhibit.server.luau`, o como Script de servidor junto al módulo. Coloca la peana en un punto accesible del mapa. Si el juego ya tiene soportes, reutilízalos y llama a la función al crear cada uno.

```luau
--!strict
local storage = game:GetService("ServerStorage")
local ArtMount = require(script.Parent.ArtMount)

local stand = Instance.new("Part")
stand.Name = "DisplayStand"
stand.Size = Vector3.new(5, 1, 4)
stand.CFrame = CFrame.new(0, 0.5, -8) * CFrame.Angles(0, math.rad(20), 0)
stand.Anchored = true
stand.Parent = workspace

local fallback = Instance.new("Part")
fallback.Name = "Placeholder"
fallback.Anchored = true
fallback.CanCollide = false
fallback.CanTouch = false
fallback.CanQuery = false
fallback.Size = Vector3.new(2, 3, 2)
fallback.CFrame = stand.CFrame * CFrame.new(0, 2, 0)
fallback.Parent = stand

local template = storage:FindFirstChild("Exhibit")
if template and template:IsA("Model") then
    local ok, result = pcall(ArtMount.mount, stand, template, 2)
    if ok then
        fallback.Transparency = 1
    else
        warn("Se conserva el modelo provisional", result)
    end
end
```

Para volver al bloque provisional, ejecuta `ArtMount.unmount(stand)` y restaura `fallback.Transparency = 0` desde el mismo script. Si el juego ya tiene una malla montada, un nuevo montaje fallido la conserva. Cambiar a una versión de fondo requiere otra llamada a `mount` con la plantilla correspondiente. El adaptador no gestiona distancias automáticamente.

## Límites y prueba en Studio

- Utiliza soportes anclados. Si mueves el soporte por separado, vuelve a montar la malla. El ancho solicitado en studs corresponde a la caja completa. El módulo usa [ScaleTo y GetBoundingBox](https://create.roblox.com/docs/reference/engine/classes/Model) y compensa el desplazamiento del pivote.
- Solo se admiten objetos clonables de tipo Model, Folder, Part, MeshPart, SurfaceAppearance, Decal y Texture. El adaptador elimina etiquetas y atributos de la copia y desactiva sus colisiones, contactos y consultas espaciales. Para vehículos móviles, personajes animados y articulaciones usa un adaptador del juego.
- Mantén la lógica fuera del modelo decorativo. El adaptador sustituye únicamente la copia que conserva por identidad en esa sesión del módulo. Los objetos del juego con el mismo nombre permanecen intactos.
- Prueba Play con la plantilla ausente, con el GLB, en dos soportes girados y al regenerar el mapa. Comprueba frontal, escala, sombras y colores, y que todavía puedas activar la interacción desde móvil. Quita la decoración y verifica de nuevo la colisión y el estado de la partida.
- `python -m unittest discover -s tests -p test_mount.py` ejecuta en Lune un doble del árbol con CFrame y Vector3. La prueba se omite sin Lune. Registra aparte la evidencia observada en Studio.

## Integración en production

Añade `"prop":"assets/figura.rbxmx"` a la receta para exponer un modelo estático en la entrada. Exporta XML simple de Roblox con un único Model sin scripts. Registra la huella del archivo y cada URI rbxassetid en compliance/asset-registry.json junto con autoría, permisos, revisión y créditos. Se rechazan clases no admitidas, declaraciones incompletas y referencias no reconocidas. El modelo se monta sin colisiones y los créditos se guardan en el LEEME. Verifica el aspecto y el permiso de cada dependencia en Studio.
