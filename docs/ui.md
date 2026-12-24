# Interfaces editables para Roblox

Para comparar distribuciones y preparar una entrega local desde el plan usa [ui production](ui-7.md). El flujo de esta página conserva compatibilidad con los diseños iniciales.

Crea una interfaz local utilizando una descripción breve o un diseño JSON. El harness genera componentes de Roblox en Luau, una vista previa interactiva sin conexión y una auditoría. No requiere otra suscripción, Docker, Fusion, claves de API ni un servidor de generación. Los iconos incluidos se dibujan con componentes nativos y no necesitan ningún ID de imagen.

### Primera prueba

Desde la raíz de tu proyecto, en PowerShell o en el símbolo del sistema de Windows, ejecuta estas dos órdenes. La primera solo necesita Python 3.10 o posterior. La segunda también usa la versión de Rojo del harness. En Linux y macOS sustituye `.\Roblox.cmd` por `python3 harness.py`.

```powershell
.\Roblox.cmd ui demo
.\Roblox.cmd ui demo --all --theme orbita --studio
```

Abre el archivo de `board` para probar la navegación, las paletas y los tamaños de pantalla. Usa el botón para guardar una copia del diseño en JSON. El paisaje es ilustrativo y el contraste indicado corresponde al diseño inicial. Los controles de juego muestran el nombre de la acción local. Con `--studio`, abre el archivo de `place` en Roblox Studio y pulsa Jugar. Alternativamente puedes insertar el archivo de `model` en StarterPlayerScripts de una copia de prueba. No uses ambos métodos en la misma partida.

### Personalizar un juego

```powershell
.\Roblox.cmd ui init viaje --title "Islas del Alba" --prompt "Menú, HUD, inventario, tienda, misiones y ajustes. Colores de bosque"
.\Roblox.cmd ui check viaje
.\Roblox.cmd ui build viaje --studio
```

`ui init` reconoce palabras clave en español e inglés mediante reglas locales. No envía ni conserva el texto de la petición. Si quieres controlar la selección exacta, usa `--screens menu hud inventory shop settings` y `--theme bosque`. Dispones de ocho temas y doce plantillas. Si hay varias pantallas, se incluye un menú que las conecta. Un menú por sí solo incluye el HUD y los ajustes. Para editar libremente modifica `ui/viaje/ui.json`, que se mantiene separado de la salida en `build/ui/`. Cada compilación crea una carpeta nueva.

| Campo | Valores permitidos |
| --- | --- |
| Pantallas | menu, hud, inventory, shop, settings, rewards, pass, pets, quests, map, results, pause |
| Temas | laguna, orbita, bosque, tinta, bruma, arena, arcade, noche |
| Dispositivos simulados | Teléfono compacto, móvil vertical, móvil horizontal, tableta, monitor y TV |
| Componentes | button, label, meter, toggle |

Para probar un JSON propio o uno guardado desde la vista previa, coloca el archivo dentro del proyecto y crea una variante con `ui init alternativa --design build/entrada.json`.

### Contrato de diseño

Usa el diseño creado por init como plantilla. Se exige schema 1, id, title, theme, start y screens. Los identificadores empiezan con una letra minúscula y permiten letras ASCII minúsculas, números y guiones, hasta 40 caracteres. El tema tiene seis colores hexadecimales, bg, panel, text, muted, accent y onAccent. Cada pantalla tiene id, title, subtitle, layout (panel o hud) y de 1 a 24 filas en items. Todas deben ser alcanzables desde start.

Cada fila incluye id, text y kind. Puede usar un icono de `ui icons --list`. Un button tiene un destino to o una acción action, y puede llevar primary. Un toggle incluye una acción y un value booleano. Un meter tiene un value de 0 a 1. Una etiqueta label solo muestra texto. Los títulos admiten hasta 40 caracteres, subtítulos hasta 100 y textos de filas hasta 48. En HUD se oculta la cabecera grande para conservar espacio de juego.

### Trabajar con IA

Genera un encargo de diseño para una sola pantalla y compártelo únicamente con un cliente que ya tengas configurado y con cuota incluida. El segundo comando comprueba su respuesta y crea una alternativa. El tercero prepara preguntas para un revisor independiente. Ninguno contacta automáticamente a tus proveedores.

```powershell
.\Roblox.cmd ui brief viaje --screen inventory
.\Roblox.cmd ui variant viaje --screen inventory --proposal build/respuesta.json
.\Roblox.cmd ui brief viaje --screen inventory --role critic
```

Envíale el campo prompt. Para el diseñador guarda solo la respuesta JSON con screens, id, title, subtitle e items con id y text. El agente puede reordenar filas y modificar los textos. El harness conserva las acciones, destinos y valores. Revisa que cada etiqueta siga describiendo correctamente la acción. El campo proposal indica qué diseño puedes reutilizar con `ui init otro --design RUTA`. Una crítica textual no es una propuesta ejecutable.

Si ya tienes Ollama y un modelo de texto instalado, puedes probar `ui variant viaje --screen inventory --model modelo:etiqueta --direction "Usa etiquetas breves de exploración"`. Sustituye la etiqueta por una copia local real. Se hace una única consulta a la máquina local, sin instalaciones ni reenvíos a la nube. Elige otra paleta con `--theme`. El modo sin modelos sigue disponible. En servicios externos las recargas y los límites dependen de tu cuenta.

### Qué comprueba el taller

- Valida los enlaces, controles y colores, señala etiquetas genéricas y comprueba que el contraste del texto llegue a 4.5 a 1. Es un umbral de diseño del proyecto.
- Simula el área disponible y un texto 35 % más largo. Los campos overflow indican desplazamiento vertical previsto. Confirma en Studio el tamaño real de los glifos, el foco, el teclado y el área segura.
- [Mide las filas en Studio](ui-studio.md) para detectar controles fuera del lienzo, superposiciones, texto recortado y objetivos táctiles menores de 44 px. Con el mando revisa el foco en cada botón. En teclado usa F6 o Tab, Mayús para invertir, flechas, Enter y F7 para liberar el foco.
- `ui review viaje --capture movil=build/movil.png --capture pc=build/pc.png` revisa PNG locales distintos. Con `--vision modelo:etiqueta` se solicita una crítica a un modelo de visión local instalado en Ollama. La rúbrica cubre legibilidad, jerarquía, controles, coherencia, identidad y visibilidad. No atribuye la obra a una persona o una IA.

### Conectar las mecánicas

Revisa las salidas y la huella digest de `ui build`. Para añadir el cliente en un proyecto con el plan correspondiente aprobado usa `ui install viaje --digest HUELLA`. Se regenera el LocalScript desde el diseño validado. No se sobrescribe un cliente diferente. Si ya lo habías integrado, compara el nuevo archivo de client con tu versión en Git. Ejecuta `verify` y prueba la partida real tras integrar los cambios.

El contenedor PlayerGui se llama `HarnessUI_viaje` para este ejemplo. Desde otro LocalScript del juego puedes actualizar una barra, cambiar la pantalla o escuchar acciones. Los controles que apuntan a otras pantallas resuelven su navegación internamente.

```luau
local player = game:GetService("Players").LocalPlayer
local root = player:WaitForChild("PlayerGui"):WaitForChild("HarnessUI_viaje")
local update = root:WaitForChild("Update") :: BindableEvent
local navigate = root:WaitForChild("Navigate") :: BindableEvent
local action = root:WaitForChild("Action") :: BindableEvent

action.Event:Connect(function(screenId, itemId, actionId, value)
    print(screenId, itemId, actionId, value)
end)
update:Fire("hud", "health", "Salud · 70 / 100", 0.7)
navigate:Fire("hud")
```

Los datos iniciales son ejemplos. Actualiza los indicadores con datos verificados por el servidor. Update acepta texto UTF-8 de hasta 512 bytes. Usa nil para conservar el texto o el valor. Las opciones locales duran la sesión y el menú de pausa no detiene el servidor. No se conceden artículos, se cobran Robux ni se prometen premios desde una interfaz. Diseña y prueba por separado [la lógica de compras](shop.md). Antes de monetizar, revisa [los permisos de todos los recursos](rights.md).

### Intercambio con herramientas externas

Consulta [los formatos y límites de importación](ui-import.md) para BloxUI, BloxMaps, Figma, figrbx, Pixel Studio y Effigy. El [generador de iconos y atlas](ui-icons.md) también trabaja con recursos propios. La interfaz generada utiliza instancias nativas y eventos de Luau. Si un juego ya emplea Fusion u otra biblioteca, conserva su controlador y adapta el contrato de datos. No se incluyen paquetes de pago, modelos de IA, servidores externos ni archivos de terceros.
