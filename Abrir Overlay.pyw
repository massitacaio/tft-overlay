# Abre o overlay sem a janela preta do terminal.
import os
import runpy

runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tft_overlay.py"),
               run_name="__main__")
