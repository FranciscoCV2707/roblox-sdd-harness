# Panel del proyecto

```sh
python harness.py panel --json
python harness.py panel --once
python harness.py panel --seconds 5
```

La salida JSON funciona con Python. La interfaz usa Rust 2021 y su biblioteca estándar. Instala rustc y un enlazador para el panel visual. El harness compila en una carpeta temporal al abrir la interfaz y elimina el ejecutable al salir. No descarga paquetes ni requiere Cargo.

La vista interactiva actualiza cada cinco segundos de forma predeterminada. Escribe **n** y pulsa Enter para avanzar seis tareas, Enter para actualizar y **q** + Enter para salir. Con salida redirigida se muestra una sola lectura. Usa `NO_COLOR=1` para omitir los colores. El intervalo admitido es de dos a sesenta segundos.

* El panel muestra las tareas declaradas, el último estado de Herdr o de los relevos, cuotas conocidas y recibos disponibles. «Asignada» no demuestra que el cliente esté ejecutándose. Una cuota desconocida aparece como «s/d».
* CPU y memoria describen el equipo, no el consumo de cada agente. Se toma una muestra de CPU en Linux y Windows. Otros sistemas pueden ofrecer solo carga media. El disco corresponde a la unidad del proyecto.
* Se señalan registros locales con mensajes de error recientes sin mostrar su contenido. Las alertas se basan en las últimas 32 KiB de cada registro y no sustituyen el resultado del verificador.
* La pantalla lee datos locales sin iniciar agentes ni actualizar servicios remotos. El coordinador mantiene los controles de concurrencia, RAM y disco de `init.config.sh`.
