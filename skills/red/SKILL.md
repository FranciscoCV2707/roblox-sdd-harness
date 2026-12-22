---
name: rbx-red
description: Diseña replicación y contratos entre servidor y clientes.
---
Especifica dirección, campos, límite de tamaño y frecuencia de cada mensaje. En `OnServerEvent` toma al jugador del primer argumento que entrega Roblox. Envía solo la intención y responde con el estado autorizado al destinatario correcto.

Para acciones repetibles identifica la operación y descarta duplicados. Prevé que un jugador entre tarde o pierda su interfaz y necesite el estado actual. Prueba dos clientes con acciones simultáneas, retrasos y reconexión. Confirma que cada uno recibe sus propios datos y que las actualizaciones antiguas no revierten la última válida.
