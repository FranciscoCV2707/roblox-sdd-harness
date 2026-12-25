# Misiones adicionales por Herdr

En una partida continua de restaurante, centro de datos o terror, escribe los objetivos secundarios en la lista `requirements` del diseño. El plan conserva cada petición desconocida como tarea pendiente. La generación local y las pruebas de las reglas funcionan sin clientes externos.

Por ejemplo, guarda este diseño como `examples/venues/turno.json`.

```json
{
  "id": "turno",
  "venue": "restaurant",
  "title": "Turno de noche",
  "players": 2,
  "requirements": [
    "seat",
    "En la estación 1 recoger dos vasos y después en la estación 2 servir agua",
    "Conducir un vehículo para repartir pedidos"
  ]
}
```

## Revisar antes de enviar

En PowerShell, desde la raíz del juego, prepara la vista previa.

```powershell
.\Roblox.cmd production plan --design examples/venues/turno.json
.\Roblox.cmd produce --design examples/venues/turno.json --team herdr --no-extra-cost
```

La primera orden permite identificar qué requisitos se compartirían. La segunda genera la partida local y mantiene los paneles sin envíos. Si prefieres escribir tus propios pasos, añade `missions` al diseño. Los pasos existentes se conservan.

## Activar la propuesta de misiones

Comprueba la aprobación del plan, los permisos del proyecto y las [sesiones y cuotas de Herdr](crew.md). Desactiva las recargas automáticas y los cargos por consumo adicional en los proveedores. La disponibilidad declarada localmente no mide el saldo. Se requieren Git, Lune y una sesión de Herdr del titular. Con [Eco y Ultra Eco](orchestration15.md) basta una plaza de trabajo. Los demás perfiles requieren dos. No incluyas secretos ni datos personales en el diseño.

La siguiente orden permite que las sesiones de suscripción reciban el modo, el idioma, los identificadores de las misiones existentes, los requisitos pendientes y la propuesta de pasos. También habilita la revisión de métricas de audio de la producción. El contenido de los requisitos se comparte con ambos proveedores. El detector local de datos sensibles tiene límites.

```powershell
.\Roblox.cmd produce --design examples/venues/turno.json --team herdr --session roblox --budget 4000 --execute-team --no-extra-cost
```

Codex propone datos. Claude evalúa cada correspondencia de forma independiente. Para corregir una discrepancia de intención, tiempos o dependencias se admite una segunda propuesta y su revisión. El máximo para misiones es de cuatro intervenciones. La revisión de audio tiene su propio presupuesto. El límite de tokens por intervención sirve para estimar antes de enviar y detener la continuación al comprobar el uso real. El proveedor controla el consumo de la intervención ya iniciada.

## Interpretar la entrega

- `maps` vincula cada identificador de requisito con sus misiones candidatas. Cada paso indica una de cuatro estaciones, su etiqueta, repeticiones, pulsación, espera y dependencias del mismo requisito. Hay hasta cuatro pasos nuevos por requisito y 24 en total.
- `checks` contiene la huella del módulo generado por el compilador local y la cantidad de interacciones comprobadas con Lune. El compilador acepta datos estructurados. Nunca ejecuta texto de los paneles como Luau.
- `blocked` conserva lo que requiere implementación aparte. En este ejemplo la interacción entre dos estaciones se puede representar con pasos. Conducir un vehículo requiere otras físicas y controles.
- `pending_review` requiere comprobar la intención en Studio. Revisa la ubicación de las estaciones, el orden en que se desbloquean, la duración del turno y la coordinación entre los jugadores. Las tareas originales se conservan para que una sugerencia no elimine bloqueos de publicación.
- `cached` indica si se recuperó una propuesta. `used_this_run` solo cuenta el nuevo consumo de misiones. Las reservas privadas están en `build/produce/ID/authors/` y los paneles en `build/authors13/`. Ante un corte o consumo incierto, contrasta la sesión y la cuota antes de recuperar el trabajo. El coordinador evita repetir el mismo envío pendiente.

Las pruebas automatizadas usan respuestas de ejemplo, ejecutan el módulo generado con Lune y comprueban los límites, las reservas y la revisión independiente. Hace falta una prueba aparte con los clientes instalados para confirmar la conexión real.
