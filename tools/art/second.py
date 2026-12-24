"""Ejecutar únicamente la copia temporal verificada del inspector."""
from pathlib import Path
import runpy
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atelier

work = Path(sys.argv[-1])
atelier.load(work/"input.glb")
runpy.run_path(str(work/"check_geometry.py"))["run"](out_path=str(work/"audit.json"), verbose=False)
