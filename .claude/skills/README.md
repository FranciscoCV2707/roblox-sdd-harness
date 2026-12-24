# Capacidades incluidas
Usa roblox-sdd para mecánicas y Studio, harness-agent-team para Herdr, harness-cambio-minimo para acotar un cambio y harness-code-format para formato. Comprueba el registro mediante `bash scripts/skills-lock verify`. Para otros clientes, `bash scripts/skills-lock sync-clients` crea copias locales en .agents/skills.

Las guías especializadas se mantienen fuera de esta carpeta para que los clientes no precarguen 13 descripciones más. `python harness.py skills --audit` verifica su integridad. Los encargos de `brief` y Herdr ya incorporan la selección sin sincronización manual. Consulta [uso y límites](../../docs/skills.md).
