# Estación Bruma

Una brigada de rescate reúne piezas, restablece la energía y envía una señal antes de partir.

```roblox
{
  "id":"bruma", "title":"Estación Bruma", "genre":"aventura cooperativa", "seed":114,
  "players":4, "cooperative":true, "reset_seconds":12, "persistence":true,
  "monetization":"cosmetics", "theme":"harbor", "music":"organic",
  "goals":[
    {"id":"radio","kind":"dialogue","label":"Habla con la vigía","line":"Quedan tres bobinas en el muelle."},
    {"id":"piezas","kind":"collect","label":"Recupera las bobinas","count":3,"grant":3},
    {"id":"generador","kind":"craft","label":"Repara la dinamo","cost":3,"grant":1},
    {"id":"torre","kind":"build","label":"Instala la antena","cost":1},
    {"id":"codigo","kind":"puzzle","label":"Sincroniza la señal","reward":75},
    {"id":"salida","kind":"race","label":"Corre al refugio","reward":100}
  ]
}
```
