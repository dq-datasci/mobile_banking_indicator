"""Entrypoint de la demo pública en Streamlit Community Cloud.

Streamlit Cloud busca las dependencias primero en la carpeta del entrypoint, así que usa
demo/requirements.txt (liviano) en vez del environment.yml completo del pipeline.
"""

import os
import runpy
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
os.chdir(RAIZ)
runpy.run_path(str(RAIZ / "src" / "presentation" / "dashboard.py"), run_name="__main__")
