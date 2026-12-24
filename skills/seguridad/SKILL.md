---
name: rbx-seguridad
description: Revisa la autoridad del servidor y la validación de acciones.
---
Enumera las entradas controladas por el jugador, incluidos avisos de proximidad. Antes de procesar, limita frecuencia por jugador, longitud de cadenas y tamaño de tablas. Verifica tipos, números finitos, rangos e identificadores conocidos.

Revalida en el servidor la parcela, el propietario, el estado, la salud y la distancia justo antes de cambiar datos. Tras cualquier espera vuelve a comprobar las condiciones. Ensaya solicitudes fuera de orden y repetidas en una sesión de desarrollo. Comprueba que el rechazo deja intactos saldo, inventario y recibos.
