# TFT Overlay.exe - abre o overlay sem precisar instalar o Python.
# Fica na mesma pasta dos arquivos do overlay. Se a pasta estiver vazia,
# baixa tudo do GitHub na primeira vez. As atualizações continuam automáticas,
# porque o código (tft_overlay.py) fica fora do .exe e é ele que se atualiza.
import json, os, runpy, sys, urllib.request
# módulos que o tft_overlay.py usa (o PyInstaller precisa vê-los aqui)
import math, re, threading, time, tkinter, tkinter.font, tkinter.messagebox, ctypes, base64, zipfile, io, shutil, hashlib, random, collections, itertools, functools, datetime, traceback, urllib.error, urllib.parse, ssl  # noqa

URL = "https://raw.githubusercontent.com/massitacaio/tft-overlay/main/"
BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
MAIN = os.path.join(BASE, "tft_overlay.py")

def baixar_tudo():
    import tkinter as tk
    root = tk.Tk(); root.title("TFT Overlay"); root.configure(bg="#1a1625"); root.geometry("320x90")
    msg = tk.Label(root, text="Baixando o overlay pela primeira vez...", bg="#1a1625", fg="#e8e0ff", font=("Segoe UI", 10))
    msg.pack(expand=True); root.update()
    try:
        t = str(int(time.time()))
        v = json.loads(urllib.request.urlopen(URL + "versao.json?t=" + t, timeout=20).read().decode("utf-8"))
        for rel in v["arquivos"] + ["versao.json"]:
            msg.config(text="Baixando " + rel + "..."); root.update()
            data = urllib.request.urlopen(URL + rel.replace(" ", "%20") + "?t=" + t, timeout=60).read()
            dest = os.path.join(BASE, *rel.split("/"))
            with open(dest + ".tmp", "wb") as f: f.write(data)
            os.replace(dest + ".tmp", dest)
        root.destroy(); return True
    except Exception as e:
        msg.config(text="Não deu pra baixar (sem internet?).\n" + str(e)[:80], fg="#ff8080"); root.update()
        root.after(6000, root.destroy); root.mainloop(); return False

if not os.path.exists(MAIN) and not baixar_tudo():
    sys.exit(1)
sys.path.insert(0, BASE)
runpy.run_path(MAIN, run_name="__main__")
