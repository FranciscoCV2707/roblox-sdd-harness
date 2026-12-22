---
status: proposed
mode: existing
ui_library: pending
---
# Herramientas propuestas
Python 3.10 o superior y su biblioteca estándar sostienen la CLI de Roblox. El coordinador original usa Bash, Python 3 y Git. Rojo compila el árbol de instancias, Lune ejecuta reglas puras, StyLua comprueba formato, Selene revisa el código y Luau LSP valida tipos con las definiciones fijadas. Las versiones y fuentes exactas están en tools/rbx/tools.lock.json.

Usamos interfaz nativa de Roblox. El juego base no necesita infraestructura externa. Revisar cada dependencia futura, su versión, licencia y costo antes de introducirla. El instalador no añade bibliotecas de juego.

- [ ] Aprobado por humano (fecha: ____-__-__)

## 5.1. Interfaz

La propuesta inicial mantiene componentes propios de Roblox. Para elegirlos, usa el valor none en ui_library y registra la decisión.

- [ ] Librería elegida por humano (fecha: ____-__-__)
