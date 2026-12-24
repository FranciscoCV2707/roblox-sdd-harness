---
name: rbx-datos
description: Conserva perfiles con escrituras seguras y recuperación.
---
Versiona el esquema y separa entornos y claves por usuario. Distingue una lectura fallida de un perfil inexistente. Evita sobrescribir con valores iniciales cuando la lectura falla.

Gestiona errores con `pcall` y reintentos limitados con espera creciente fuera de `UpdateAsync`. Su función de transformación puede repetirse y debe operar sin esperas ni efectos externos. Guarda el identificador de entrega junto al cambio de saldo. Usa un almacén simulado para ensayar escrituras concurrentes, migración repetida, desconexión y fallo durante el cierre.
