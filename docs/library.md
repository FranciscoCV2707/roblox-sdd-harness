# Reutilizar modelos entre juegos

Después de [preparar un GLB](catalogo.md), revisa autor, condiciones, material, logos y resultado visual. Solo si aceptas el recurso ejecuta en el proyecto de origen lo siguiente.

```sh
python harness.py assets library add ph-classic_laptop --reviewed
python harness.py assets library list
python harness.py assets library audit
```

En un segundo proyecto con el mismo usuario, incluso sin conexión, puedes consultar la copia revisada y llevarla a tu carpeta de trabajo.

```sh
python harness.py assets search laptop --offline
python harness.py assets library use ph-classic_laptop --scene "Ciber nivel 3"
python harness.py assets library track ph-classic_laptop --scene "Sala de pruebas"
python harness.py assets licenses --audit
python harness.py assets duplicates build
```

Los registros de uso quedan dentro de cada proyecto en `build/imports/ID/usage.json`. La biblioteca compartida conserva únicamente el original y su ficha en `~/.roblox-sdd/models/ID`. Si prefieres otro lugar, fija `RBX_ASSET_LIBRARY` a una ruta absoluta privada fuera de la copia del proyecto. La búsqueda coloca primero las fichas locales y fetch prioriza esas copias. Los archivos se validan antes de cada transferencia. No se sobrescriben copias, ni se eliminan duplicados. La comparación detecta igualdad byte a byte de archivos GLB individuales de hasta 48 MiB.

La revisión queda asentada por quien ejecuta el comando. Protege el directorio con los permisos de tu cuenta. Los archivos de origen y las modificaciones de una escena requieren revisiones distintas. Los derivados del optimizador mantienen la huella de entrada en report.json.

Las fichas anteriores a 1.3 carecen de huella del registro. Conserva el archivo original aparte y vuelve a preparar el recurso en una carpeta nueva para incorporar esa comprobación.
