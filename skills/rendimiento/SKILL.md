---
name: rbx-rendimiento
description: Mide fotogramas, memoria y coste de escenas repetidas.
---
Fija dispositivo, recorrido, cámara y número de parcelas. Tras el calentamiento registra el tiempo de fotograma habitual y los picos con MicroProfiler. Separa trabajo de cliente, servidor y renderizado antes de optimizar.

Prueba un solo cambio por medición. Sustituye sondeos por eventos cuando sea posible y desconecta listeners al retirar objetos. Repite entradas, salidas y reapariciones para detectar crecimiento de memoria e instancias. Si usas streaming, comprueba qué ocurre al alejarse y volver. Compara fluidez y exactitud de la partida con la referencia.
