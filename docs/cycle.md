# Ciclos de trabajo y corrección

Después de revisar `blueprint`, la [guía de Herdr](crew.md) y las cuotas de ambos clientes, consulta la propuesta local con `python harness.py cycle --workers 2`. El plan y el lote deben estar aprobados para que aparezcan trabajos. Ningún modelo recibe instrucciones en la vista previa.

Una ejecución autorizada podría usar `python harness.py cycle --execute --workers 2 --rounds 3 --session roblox`. Esto permite hasta seis encargos de implementación, con revisión independiente por encargo. Elige `--direct --workers 1` para una sesión sin Herdr. El presupuesto `--budget` se aplica por encargo, incluida su revisión. Una reparación abre otro encargo y ocupa una plaza de la siguiente ronda. Los clientes usan la cuota declarada del titular. Deshabilita recargas y consumo extra antes de declarar la cuota. Si tienes dudas conserva la vista previa.

El ciclo espera a los autores, integra de uno en uno y vuelve a calcular dependencias. Si la revisión rechaza el cambio o la verificación devuelve un diagnóstico Luau atribuible, la siguiente propuesta incluye el cambio rechazado y la observación filtrada. Al segundo fallo en el mismo archivo, el ciclo lo excluye y puede continuar trabajos independientes. El código anterior sigue en la rama principal del juego hasta superar la revisión y las pruebas.

Se detiene ante tiempos agotados, sesión dudosa, cuotas, archivos privados, cambios de alcance o herramientas rotas. Revisa `crew status` y el informe en `.agent-team/native/cycles/` antes de recuperar. El consumo resumido solo cuenta respuestas confirmadas y procesadas. Se mantienen aparte los tickets inconclusos. Una pausa no confirma que la cuenta esté libre de consumo. Para reanudar, concilia esas reservas y ejecuta otro ciclo. Se conservan los archivos aceptados.

Un resultado integrado indica que los archivos pasaron los controles disponibles. Revisa la trazabilidad, las pruebas que faltan y Studio antes de entregar. Los ensayos de interfaz y dispositivos físicos requieren observación aparte.
