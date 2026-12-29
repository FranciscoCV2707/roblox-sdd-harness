Prueba con perfiles simulados. Distingue un perfil nuevo de una lectura fallida. Si falla, suspende compras y guardado hasta recuperar datos. Versiona la migración y repítela dos veces sobre una copia.

Para DataStore propio usa UpdateAsync con una transformación pura, sin esperas, que compruebe la sesión y descarte al escritor antiguo. Si usas ProfileStore conserva su protocolo. Escalona guardados con reintentos acotados. Prueba salida simultánea con BindToClose y regreso en otro servidor sin duplicar inventario.
