# Una pista con puntos de control

El plan en [obby.json](../examples/plans/obby.json) describe una ruta por cinco islas. Úsalo desde la raíz del harness.

```sh
python harness.py new ../Islas --plan examples/plans/obby.json
cd ../Islas
python harness.py plan check
python harness.py status
python harness.py brief RBX-001 --agent codex --role spec --offline
```

La primera propuesta define el orden de los faros. La segunda depende de ese registro para recuperar al corredor. La tercera mide las vueltas. Revisa los casos en `specs/ruta-de-islas/tasks.md`. Son pruebas propuestas. El mapa inicial sigue siendo el espacio de pruebas hasta que se implemente la pista.

También puedes partir de un [rompecabezas cooperativo](../examples/plans/cooperativo.json) o un [taller de construcción](../examples/plans/creativo.json).
