# Arquitectura del proyecto
El árbol de instancias vive en default.project.json. Edita los archivos en disco y usa Rojo para montar o compilar. Conserva las modificaciones de Studio en una copia antes de sincronizar.

| Directorio | Servicio | Responsabilidad |
| --- | --- | --- |
| src/server | ServerScriptService | Sesiones, estado, validación de interacción y construcción del mundo |
| src/shared | ReplicatedStorage | Constantes públicas y reglas que puede conocer cualquier cliente |
| src/client | StarterPlayerScripts | Controles y presentación de atributos replicados |
| tests/luau | Fuera del lugar | Pruebas deterministas de módulos puros |
| tools | Fuera del lugar | Instalación, calidad, generación y recursos |
| build | Local | Lugar, informe TAP y evidencia por compilación |

En el ejemplo, el servidor recibe un aviso de proximidad, verifica posición y salud, lee su reloj y llama a Orders.apply sin esperas. Solo replica resultados aceptados. Del lado del cliente, la interfaz observa esos atributos. No depende de oscilaciones visuales para calcular importes. La demo usa un estado en memoria por jugador, sin prometer tolerancia a cierres o reintentos distribuidos.

El arnés se divide en harness.py y tools/rbx para desarrollar en Windows o Linux, y scripts/harness para el ciclo SDD completo. Comparten feature_list.json, las pruebas y el código. El coordinador de Git y Herdr llama a la misma CLI mediante init.config.sh. El informe de Studio siempre se registra por separado.
