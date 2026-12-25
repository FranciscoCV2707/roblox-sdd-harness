# Medir la experiencia sin contratar un servicio

`analytics` parte de `false`. Actívalo en el diseño si tu experiencia requiere estadísticas. Cada servidor instrumentado conserva contadores en los atributos del módulo Metrics. En Studio nunca envía eventos. En una experiencia publicada, usa [el embudo de Roblox](https://create.roblox.com/docs/production/analytics/funnel-events) y [los eventos de economía](https://create.roblox.com/docs/production/analytics/economy-events). Un error de registro aumenta Failed y deja avanzar la partida.

Se registra el ingreso y hasta nueve hitos, incluido el final. En cooperativo cuentan los miembros presentes en el avance del equipo. Al consumir materiales, el saldo intermedio excluye los que se otorgarán a continuación. La economía atribuye la acción una vez al actor que la termina. Los materiales se reinician al empezar una ronda. No representan Robux ni una cartera persistente.

## Diagnóstico local

Ejecuta `python harness.py production metrics --report examples/metrics/session.json` para ver un **ejemplo ficticio**. Sustituye sus cantidades por tus agregados. El comando no extrae datos de cuentas ni descarga paneles. No incluyas identificadores de jugadores.

- Cuenta jugadores únicos, compradores únicos, sesiones, minutos enteros y Robux ganados durante el mismo periodo. El promedio por activo no predice ingresos futuros.
- Para D1 y D7 usa cohortes que ya tuvieron la oportunidad de regresar. Divide quienes volvieron el día correspondiente entre los elegibles. Sin denominador se devuelve `null`.
- El embudo usa una única cohorte de entrada y conteos descendentes por paso. La mayor caída absoluta sugiere dónde probar otra explicación o dificultad. El análisis no cambia precios.
- Compara materiales otorgados y gastados en un periodo equivalente. El saldo de flujos no incluye los reinicios.
