# Paletas y revisión visual

Las escenas pueden compartir colores con las variantes de computadora del proyecto. Elige `retro` para conservar el diseño de la versión 1.4 o una paleta del lote de PCs.

```sh
python harness.py scene palettes
python harness.py scene create "Ciber" --palette marfil --out build/ciber
python harness.py scene audit build/ciber --palette marfil --pc assets/pc-beige/model.json
python harness.py scene style build/ciber --palette eclipse --out build/noche
python harness.py scene audit build/noche --palette eclipse
```

`scene style` lee una escena intacta y crea otra con geometría idéntica. Actualiza el JSON, el modelo de Roblox y la vista previa. Conserva la carpeta original para comparar variantes. `scene audit` reconstruye el diseño esperado a partir de los parámetros, comprueba los roles y materiales y compara ambos archivos derivados byte por byte. Si falta un archivo, se alteró el mobiliario o cambió el exportador, revisa los cambios y genera una carpeta nueva con `scene create`.

## Correspondencia con las computadoras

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
