# Arquitectura del proyecto

Parte del [plan del juego](gameplan.md). Usa `python harness.py plan check` para localizar decisiones pendientes. En un proyecto vacío, `python harness.py plan apply` convierte el plan validado en especificaciones y tareas. Cada mecánica requiere implementación y pruebas propias.

El árbol de instancias vive en `default.project.json`. Edita los archivos en disco y usa Rojo para montar o compilar. Conserva las modificaciones de Studio en una copia antes de sincronizar.

| Directorio | Servicio | Responsabilidad |
| --- | --- | --- |
| src/server | ServerScriptService | Estado autorizado, validación de acciones y construcción del mundo |
| src/shared | ReplicatedStorage | Constantes públicas y reglas que puede conocer cualquier cliente |
| src/client | StarterPlayerScripts | Controles, cámara e interfaz |
| tests/luau | Fuera del lugar | Pruebas deterministas de módulos puros |
| tools | Fuera del lugar | Instalación, calidad, generación y recursos |
| build | Local | Lugar, informe TAP y evidencia por compilación |

La base crea un suelo y un punto de aparición. El cliente configura la cámara. El servidor decide qué acciones acepta y mantiene el estado de cada jugador. Aísla las reglas puras para probarlas con Lune antes de conectarlas al motor.

Registra los casos de prueba y adaptadores en `rbx.json`. Ajusta los [jugadores simulados](bots.md) y las [pruebas en Studio](studio-test.md) a las mecánicas del plan. El modelo de [escenario](scene.md) se genera aparte y se incorpora al lugar de forma explícita.

El arnés se divide en harness.py y tools/rbx para desarrollar en Windows o Linux, y scripts/harness para el ciclo SDD completo. Comparten feature_list.json, las pruebas y el código. El coordinador de Git y Herdr llama a la misma CLI mediante init.config.sh. El informe de Studio siempre se registra por separado.
