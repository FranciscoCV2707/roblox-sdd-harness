# Mezclador de música adaptativa

El proyecto Rojo es una plantilla. Se compila en la carpeta de exportación con el módulo `AudioConfig.luau` generado para el juego. Usa únicamente IDs de audio autorizados para esa experiencia. El archivo `Config.fixture.luau` contiene identificadores ficticios para pruebas locales.

Inserta una sola carpeta `AdaptiveAudio` del modelo exportado bajo `StarterPlayer → StarterPlayerScripts`. Prueba en Play desde otro LocalScript. Sustituye los nombres del ejemplo por estados y efectos del plan.

```luau
local player = game:GetService("Players").LocalPlayer
local audio = player:WaitForChild("PlayerScripts"):WaitForChild("AdaptiveAudio")
audio:SetAttribute("Music", 0.7)
audio:SetAttribute("SFX", 0.8)
audio:SetAttribute("State", "action")
local effect = audio:WaitForChild("Effect", 15)
if effect and effect:IsA("BindableEvent") then
    effect:Fire("reward")
end
```

- `Master`, `Music` y `SFX` van de 0 a 1. El estado cambia los niveles sin reiniciar las pistas. Un nombre desconocido se ignora. Las ganancias y los efectos son locales. Los premios y las compras se validan en el servidor.
- Para ambientes declarados en `ambient`, usa `effect:Fire("wind", true)` al entrar en una zona y `effect:Fire("wind", false)` al salir. El mismo ID en bucle comparte una voz, con una transición de 125 ms. Una llamada sin el segundo argumento reproduce un efecto una sola vez.
- El mezclador nativo espera hasta 12 segundos por las pistas y descarta las que falten o difieran más de 100 ms. Compara el desfase con la primera capa válida cada 400 ms. Conserva como máximo ocho efectos simultáneos. Prueba en Studio la transición, el silencio, la pérdida de permisos, el reinicio del personaje y el punto de unión de tres ciclos tras la transcodificación.
- Opcionalmente, coloca [AudioEngine](https://github.com/gmoddev/AudioEngine) en `ReplicatedStorage.Modules.AudioEngine` y asigna `Backend` = `AudioEngine` antes de Play. Requiere uso exclusivo del módulo en el cliente. Conserva el aviso MIT de la versión que instales. El [adaptador de capas](https://github.com/gmoddev/AudioEngine/blob/main/Docs/AudioEngine/Adaptive-Music.md) exige `duration` en segundos. Si la inicialización falla se usa el mezclador nativo. Los efectos siguen siendo nativos.
- `lune run tools/audio/check.luau` valida el contrato con sonidos simulados y un doble de AudioEngine. La escucha, la autorización de cada ID y el funcionamiento de la versión externa en Studio requieren una prueba real.

## Alternancia, espacio y diálogo

```luau
-- El emisor debe ser una BasePart de Workspace, cerca del punto de contacto.
effect:Fire("step", false, emisor, "wood")
audio:SetAttribute("Room", "hall")
audio:SetAttribute("Dialogue", true)
-- Al cerrar el diálogo
audio:SetAttribute("Dialogue", false)
```

- Cada banco elige la variante siguiente al dispararse. Para pasos usa el cuarto argumento, el atributo `Surface` o el material del emisor, en ese orden. Ante un material ausente se usa el banco principal. Si el emisor es el personaje, pasa explícitamente la superficie pisada. Los marcadores de animación permiten sincronizar los pasos.
- Con emisor se aplica caída de volumen entre 6 y 95 studs. `Room` admite `hall`, `room` o un valor vacío para exteriores. Solo al iniciar el sonido se comprueba si hay una barrera entre la cámara y el emisor mediante un rayo como máximo. La reverberación y el filtro quedan fijos durante esa voz. Sin emisor el sonido es global para ese cliente.
- Durante `Dialogue` la música se atenúa suavemente al 28 % y luego recupera el volumen elegido. El mezclador nativo espera al siguiente pulso si las pistas ya están sonando. Usa `BeatSync = false` para cambios inmediatos. El adaptador externo aplica los cambios de estado sin esperar.
