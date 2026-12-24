# Paletas y revisión visual

Elige una paleta para todos los bloques de tu mapa, con independencia del género. Puedes definir colores propios o usar las combinaciones incluidas.

```sh
python harness.py scene palettes
python harness.py scene create "Islas" --zones zonas.json --palette marfil --out build/islas
python harness.py scene audit build/islas --zones zonas.json --palette marfil
python harness.py scene style build/islas --palette eclipse --out build/noche
python harness.py scene audit build/noche --palette eclipse
```

El archivo [zonas.json de ejemplo](scene.md) contiene las zonas de una ruta. Omite `--zones zonas.json` para crear una plataforma neutra. `scene style` mantiene intacta la geometría y actualiza los colores del JSON, el modelo de Roblox y la vista previa en otro directorio. La auditoría reconstruye el modelo y la vista previa. Si faltan archivos o hay diferencias, revisa el diseño y vuelve a ejecutar `scene create`.

## Ejemplo opcional de correspondencia con las computadoras

| Paleta | Números del lote de 15 PCs |
| --- | --- |
| marfil | 01, 06, 11 |
| nube | 02, 07, 12 |
| sakura | 03, 08, 13 |
| eclipse | 04, 09, 14 |
| abismo | 05, 10, 15 |

`--pc` compara los cinco colores de la receta seleccionada que corresponden a carcasa, superficie, pantalla, luz y acento. Para verificar las mallas y sus texturas usa también [la auditoría de modelos](assets.md).

## Paleta personalizada

Guarda los ocho roles en un JSON UTF-8 y usa `--colors paleta.json` en lugar de `--palette` al crear, recolorear o comprobar. Un ejemplo compatible es el siguiente.

```json
{
  "floor": "#18243D",
  "wall": "#404D64",
  "frame": "#1E1931",
  "surface": "#F5D7AE",
  "case": "#D6DBE0",
  "screen": "#17162B",
  "signal": "#4DF3B1",
  "accent": "#FF9060"
}
```

El control compara luminancias relativas de los colores sRGB planos. Este proyecto exige un contraste mínimo de 4.5 a 1 entre luz y pantalla, y de 3 a 1 para luz sobre piso y acento sobre bastidor. Estos umbrales son heurísticos. La iluminación, las sombras y el brillo de Neon cambian el resultado en Studio. Inspecciona el lugar en un dispositivo real antes de publicarlo.
