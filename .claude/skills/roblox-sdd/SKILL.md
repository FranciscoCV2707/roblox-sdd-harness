---
name: roblox-sdd
description: Desarrollar y probar una mecánica de Roblox con Luau, Rojo, Lune y evidencia de Studio.
---
Identifica la tarea por su external_id y localiza su name en feature_list.json. Usa AGENTS.md para la sesión y docs/specs.md para el cambio de estado. Extrae el dominio determinista e inyecta reloj y configuración. Prueba entradas inválidas y doble interacción. Usa el servidor para las transiciones y el cliente para presentar los cambios. Corre python harness.py test y después verify. Revisa efectos visuales, colisiones y replicación en Studio cuando se requieran. Registra qué se observó, en qué dispositivo y sobre qué archivo.
