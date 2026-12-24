# Coordinar trabajos Luau con Herdr

Ejecuta los comandos desde la carpeta principal de Git de tu juego. En Windows usa PowerShell con Python en PATH y los ejecutables nativos de Herdr, Codex y Claude. En Linux cambia `python` por `python3`. El adaptador usa la [CLI de Herdr](https://herdr.dev/tui/docs/cli-reference/), sin depender de Bash.

## Ensayo sin llamadas a modelos

```powershell
python harness.py crew doctor
python harness.py blueprint --json
python harness.py crew start
python harness.py crew status
```

El diagnóstico lista programas instalados. La vista previa selecciona hasta dos trabajos aprobados sin solapar rutas u objetos de Roblox. El límite baja según la memoria disponible, los núcleos y el disco. Cambia el límite con `--workers 1`, `2` o `3`. Cada reserva activa o pendiente de recuperación ocupa una plaza. El plan y su lote de contratos requieren aprobación previa. Revisa los protocolos compartidos en el plan antes de autorizarlos.

## Lanzar una ronda con cuota incluida

Comprueba las cuentas de ambos clientes, desactiva recargas y uso adicional y retira las variables de proveedor externo. Si no puedes verificar el costo, mantén la vista previa. Las declaraciones de [cuota](providers.md) caducan y no miden el saldo disponible. Solo el titular debe hacerlas.

```powershell
python harness.py team quota --agent codex --state included --minutes 30
python harness.py team quota --agent claude --state included --minutes 30
```

Abre `herdr --session roblox` en una terminal. En otra, desde la carpeta limpia y con la configuración de Git lista para commits locales, ejecuta lo siguiente.

```powershell
python harness.py crew start --session roblox --workers 2 --execute
python harness.py crew status
```

Sin Herdr puedes ejecutar `python harness.py crew start --direct --workers 1 --execute`. Elige el primer autor con `--first claude`. Cada encargo utiliza una copia Git separada y los clientes sin herramientas reciben por stdin el contrato y el archivo asignado desde un directorio temporal. La solicitud comparte ese contexto con su proveedor. OpenCode y Antigravity conservan el flujo de encargos manuales. Los límites de `--budget` son estimaciones preventivas y topes de continuación según el uso informado. La cuenta determina la facturación efectiva.

## Integrar o recuperar

En estado `proposed` puedes inspeccionar `.agent-team/native/crew/TICKET/proposal.json` y ejecutar `python harness.py crew integrate TICKET --execute`. Se solicita una revisión al otro cliente. Solo se modifican archivos Luau del contrato. El coordinador formatea, verifica en una copia aislada y avanza por Git únicamente si el resultado sigue vigente. Integra una propuesta a la vez. La aceptación del archivo habilita dependencias en el lote. Las pruebas de comportamiento y de Studio siguen sujetas a la matriz de entrega.

`python harness.py crew recover TICKET --stopped` retira una reserva después de comprobar que el panel dejó de trabajar. Nunca vuelve a enviar la solicitud. Se reserva el presupuesto completo cuando se desconoce el consumo. Si hubo un corte al integrar, se reconoce el commit ya aplicado. Una copia con cambios conserva la ruta indicada en `cleanup` para inspección.

Mantén la coordinación en una única herramienta por proyecto. Los paneles abren un proceso Python con un ticket temporal. La sesión de Herdr debe pertenecer al titular. Las copias de Git separan archivos, pero no aíslan permisos del sistema. Usa un entorno de desarrollo sin credenciales de producción para ejecutar pruebas de código nuevo.
