---
name: rbx-ui
description: Adapta HUD, menús y controles a móvil, teclado y mando.
---
Ajusta el panel con escala relativa, márgenes y límites de tamaño. Comprueba las zonas seguras, los controles táctiles y la frase más larga con el saldo máximo. Para botones usa `Activated` y verifica navegación y foco con mando.

Mantén una sola instancia de la interfaz por jugador. Define su ciclo de vida con `ResetOnSpawn`. Renderiza el estado inicial y escucha cambios de atributos sin duplicar conexiones. Reaparece dos veces y prueba una pantalla pequeña en ambas orientaciones. Conserva visibles el objetivo y el aviso de interacción.
