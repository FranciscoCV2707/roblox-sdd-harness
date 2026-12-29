Para un disparo instantáneo usa una consulta de línea. Para un proyectil con viaje barre cada tramo. El servidor comprueba identidad, munición, dirección, origen, cadencia y cobertura antes de aplicar daño. El cliente puede anticipar retroceso visual.

Compara alcance y tiempo mínimo por objetivo con (ceil(vida / daño) - 1) * intervalo cuando el daño sea constante y positivo. Incluye recargas por separado. Prueba una pared fina, ráfaga duplicada, latencia y cambio de arma a mitad del disparo.
