# Kilo Code y OmniRoute locales para pruebas de diseño

El perfil opcional propone un caso límite por cada criterio de un trabajo aprobado. Guarda las sugerencias fuera de Git y deja la decisión al revisor. No modifica código, cierra tareas, comparte credenciales de suscripción ni decide por sí solo que una respuesta es de calidad. Puedes seguir usando Herdr sin instalar Kilo u OmniRoute.

## Preparación

1. Elige un modelo de texto que quepa en tu equipo y que puedas usar para el proyecto. Revisa la licencia del modelo y sus salidas. Instala previamente [Kilo CLI](https://kilo.ai/docs/code-with-ai/platforms/cli-reference) y el proveedor compatible con OpenAI. Windows requiere un ejecutable nativo fuera del juego.
2. Usa un entorno dedicado, de confianza, con salida a internet bloqueada y solo la interfaz local. Desactiva funciones en la nube, cuentas, claves de pago, descargas, rutas alternativas y recargas. Mantén estos controles durante toda la prueba. El diagnóstico consulta si el sistema tiene ruta de salida IPv4 o IPv6. Es una comprobación adicional, no sustituye el aislamiento externo.
3. Prepara Ollama local en `127.0.0.1:11434` con un modelo descargado y con etiqueta explícita. Para el segundo modo usa una instancia separada de [OmniRoute](https://github.com/cheaper-inference/OmniRoute/blob/main/docs/reference/PROVIDER_REFERENCE.md) en `127.0.0.1:20128` que apunte solo a ese Ollama. La consulta local a `/v1/models` debe devolver exactamente `ollama/NOMBRE:ETIQUETA`. Si tu instalación exige autenticación o solo ofrece múltiples rutas y alias, conserva el modo directo. Mantén tus servidores normales protegidos.
4. Elige un trabajo listo o integrado de `blueprint --json`. Sustituye el ID y el ejemplo de modelo a continuación por los de tu entorno.

## Flujo

La vista previa usa datos del proyecto sin abrir conexiones.

```powershell
python harness.py routes plan RBX-001-01 --model ejemplo:7b --mode direct
python harness.py routes plan RBX-001-01 --model ejemplo:7b --mode omniroute
```

Solo en la máquina aislada, comprueba el modelo y genera propuestas.

```powershell
python harness.py routes audit --model ejemplo:7b --mode omniroute --isolated
python harness.py routes run RBX-001-01 --model ejemplo:7b --isolated --execute
python harness.py routes run RBX-001-01 --model ejemplo:7b --mode omniroute --isolated --execute
python harness.py routes compare
```

El modo directo conecta Kilo con Ollama a través de un puente local de un solo uso. El otro inserta OmniRoute antes de Ollama. El puente autentica una petición desde el cliente temporal y envía solamente el texto aprobado con el modelo fijado. No sigue redirecciones ni propaga herramientas, instrucciones del equipo o el historial del cliente. Kilo recibe una configuración temporal con un único proveedor, telemetría desactivada y herramientas denegadas. El puente compara la salida del modelo con la que Kilo devuelve al harness.

Una ruta externa disponible, proveedor imprevisto, salida incompleta, fallo o tiempo de espera detiene la operación. Si quedó una solicitud incierta, examina su ticket antes de volver a ejecutar el comando. Ante incompatibilidad de versiones mantén el perfil desactivado.

## Evaluación

Los resultados de `.agent-team/native/routes/` incluyen los casos propuestos y mediciones del motor local. Alterna ambos modos al menos tres veces con el mismo trabajo. `routes compare` agrupa por texto y huella del modelo. Muestra medianas de tiempo y tokens para respuestas con todos los criterios, además de las llamadas inciertas. Comprueba manualmente cobertura, precisión y utilidad de cada caso. La ruta intermediada puede aumentar el tiempo o no reducir el consumo. El harness nunca la activa automáticamente.
