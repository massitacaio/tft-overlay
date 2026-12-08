"""
Overlay leve de TFT (Set 19)

Atalhos (funcionam com o jogo em foco):
  F8 = mostra / esconde o overlay
  F9 = próxima comp

Arraste pela barra de cima para mover.
Os dados ficam em comps.json (mesma pasta). Clique em ⟳ para recarregar.
O TFT precisa estar em modo "Sem bordas" ou "Janela" para o overlay aparecer.
"""
import json
import math
import os
import re
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE, "comps.json")

KEY_TOGGLE, KEY_NEXT = 0x77, 0x78  # F8, F9

# Atualização automática: endereço da pasta com os arquivos no GitHub (termina com /).
# Vazio = não atualiza.
UPDATE_URL = "https://raw.githubusercontent.com/massitacaio/tft-overlay/main/"
VERSION_FILE = os.path.join(BASE, "versao.json")

BG = "#15131d"
BG2 = "#221f2e"
FG = "#ece9f5"
SOFT = "#cfcbe0"
DIM = "#9a95b3"
ACC = "#c9a7ff"
GOLD = "#f2c94c"
GREEN = "#7fd99a"
RED = "#ff8f8f"
FONT = "Segoe UI"
WIDTH = 370

TABS = (("qual", "Qual?"), ("comp", "Comp"), ("niveis", "Níveis"),
        ("posicao", "Posição"), ("itens", "Itens"), ("aprim", "Aprim"), ("eco", "Eco"))

IS_WIN = sys.platform.startswith("win")
if IS_WIN:
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    user32 = ctypes.windll.user32
    # esconde a janela preta do terminal (quando aberto como .py)
    try:
        _console = ctypes.windll.kernel32.GetConsoleWindow()
        if _console:
            user32.ShowWindow(_console, 0)
    except Exception:
        pass


def clean(name):
    # tira anotações como "(opcional)", mas mantém as duas Akalis diferentes
    return re.sub(r"\s*\((?!K/DA\)|True Damage\)).*\)", "", name).strip()


class Overlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("TFT Overlay")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.93)
        self.root.configure(bg=BG)
        self.root.geometry(f"{WIDTH}x10+20+80")

        self.visible = True
        self.tab = "comp"
        self.comp_idx = 0
        self.level = "4"
        self.matchup = "Padrão"
        self.have_comps = {}
        self.have_units = set()
        self.show_help = True
        self.minimized = False
        self.qual_msg = None
        self.open_cost = set()
        self.open_boards = False
        self.open_units = False
        self.open_mycomps = True
        self.open_myunits = False
        self.open_myitems = False
        self.have_items = {}
        self.sel_comp = None
        self.key_prev = {KEY_TOGGLE: False, KEY_NEXT: False}
        self.error = None
        self._img = {}
        self._icon_pack = None
        self.update_msg = None
        self._update_ready = False
        self._checking = False
        self._msg_temp = False
        self.reload()

        self._build_header()
        self.body = tk.Frame(self.root, bg=BG)
        self.body.pack(fill="both", expand=True, padx=10, pady=(4, 10))
        self.render()

        if IS_WIN:
            self.root.after(50, self.poll_keys)
        self.root.after(500, self._poll_update)
        if UPDATE_URL:
            threading.Thread(target=self.check_update, daemon=True).start()

    # ---------- atualização automática ----------
    def local_version(self):
        try:
            with open(VERSION_FILE, encoding="utf-8") as f:
                return int(json.load(f).get("versao", 0))
        except Exception:
            return 0

    def version_name(self):
        try:
            with open(VERSION_FILE, encoding="utf-8") as f:
                d = json.load(f)
            return d.get("nome") or f"1.{int(d.get('versao', 0))}"
        except Exception:
            return "?"

    def manual_update(self):
        """Botão ⟳: procura atualização no GitHub agora."""
        if not UPDATE_URL:
            self.reload()
            self.render()
            return
        if self._checking:
            return
        self._checking = True
        self.update_msg = "Procurando atualização..."
        self.render()
        threading.Thread(target=self.check_update, args=(True,), daemon=True).start()

    def check_update(self, manual=False):
        """Baixa os arquivos novos se a versão no GitHub for maior que a local."""
        try:
            # evita receber uma cópia antiga guardada em cache
            url = UPDATE_URL + "versao.json" + ("?t=%d" % int(time.time()) if manual else "")
            with urllib.request.urlopen(url, timeout=15) as r:
                remote = json.loads(r.read().decode("utf-8"))
            local = self.local_version()
            if int(remote.get("versao", 0)) <= local:
                if manual:
                    self.update_msg = f"Você já está na versão mais nova (versão {self.version_name()})."
                    self._msg_temp = True
                    self._update_ready = True
                return
            code_changed = False
            for rel in remote.get("arquivos", []):
                if ".." in rel or rel.startswith(("/", "\\")):
                    continue
                with urllib.request.urlopen(UPDATE_URL + urllib.request.quote(rel), timeout=30) as r:
                    data = r.read()
                dest = os.path.join(BASE, *rel.split("/"))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                old = None
                if os.path.exists(dest):
                    with open(dest, "rb") as f:
                        old = f.read()
                if old != data:
                    with open(dest + ".novo", "wb") as f:
                        f.write(data)
                    os.replace(dest + ".novo", dest)
                    if rel == "tft_overlay.py":
                        code_changed = True
            with open(VERSION_FILE, "w", encoding="utf-8") as f:
                json.dump(remote, f, ensure_ascii=False, indent=1)
            v = remote.get("nome") or f"1.{remote.get('versao')}"
            if code_changed:
                self.update_msg = f"Atualizado pra versão {v}! Feche e abra o overlay de novo."
            else:
                self.update_msg = f"Dados atualizados (versão {v})."
            self._msg_temp = not code_changed
            self._update_ready = True
        except Exception:
            # sem internet ou GitHub fora: segue com a versão local
            if manual:
                self.update_msg = "Não consegui verificar agora. Confira a internet e tente de novo."
                self._msg_temp = True
                self._update_ready = True
        finally:
            self._checking = False

    def _poll_update(self):
        if self._update_ready:
            self._update_ready = False
            self._after_update()
            if self._msg_temp:
                msg = self.update_msg
                self.root.after(6000, lambda: self._clear_msg(msg))
        self.root.after(500, self._poll_update)

    def _clear_msg(self, msg):
        if self.update_msg == msg:
            self.update_msg = None
            self.render()

    def _after_update(self):
        self._img.clear()
        self._icon_pack = None
        self.reload()
        self.render()

    # ---------- dados ----------
    def reload(self):
        try:
            with open(DATA_FILE, encoding="utf-8") as f:
                self.data = json.load(f)
            self.error = None
        except Exception as e:
            self.data = {"comps": []}
            self.error = f"Erro no comps.json: {e}"
        comps = self.data.get("comps", [])
        if comps:
            self.comp_idx %= len(comps)

    def comp(self):
        comps = self.data.get("comps", [])
        return comps[self.comp_idx] if comps else None

    def pt(self, name):
        return self.data.get("nomes_pt", {}).get(name, name)

    def icon(self, kind, name, size):
        """Ícone pequeno do campeão/item (pasta icones/). None se não existir."""
        sub = {("campeoes", 28): "c28", ("campeoes", 20): "c20", ("campeoes_r", 44): "c44r", ("itens", 20): "i20", ("aprim", 20): "a20",
               ("sinergia", 16): "t16", ("sinergia_k", 16): "t16k"}[(kind, size)]
        if kind == "aprim":
            f = self.data.get("aprimoramentos", {}).get("icones", {}).get(name)
        elif kind in ("sinergia", "sinergia_k"):
            f = self.data.get("sinergias", {}).get("icones", {}).get(name)
        elif kind == "campeoes_r":
            cmap = self.data.get("icones", {}).get("campeoes", {})
            f = cmap.get(name) or cmap.get(clean(name))
        else:
            kmap = self.data.get("icones", {}).get(kind, {})
            f = kmap.get(name) or kmap.get(clean(name))
        if not f:
            return None
        key = (sub, f)
        if key not in self._img:
            try:
                if self._icon_pack is None:
                    with open(os.path.join(BASE, "icones.json"), encoding="utf-8") as fh:
                        self._icon_pack = json.load(fh)
                self._img[key] = tk.PhotoImage(data=self._icon_pack[sub][f])
            except Exception:
                self._img[key] = None
        return self._img[key]

    def chip(self, parent, text, kind, name, size, width_chars, width_px, compound_side="left", **kw):
        img = self.icon(kind, name, size)
        if img:
            return tk.Label(parent, text=text, image=img, compound=compound_side, width=width_px, **kw)
        return tk.Label(parent, text=text, width=width_chars, **kw)

    def item_row(self, items, parent=None, indent=18):
        """Linha com ícone + nome de cada item."""
        row = tk.Frame(parent or self.body, bg=BG)
        row.pack(fill="x", padx=(indent, 0))
        for it in items:
            img = self.icon("itens", it, 20)
            cell = tk.Frame(row, bg=BG)
            cell.pack(fill="x")
            if img:
                tk.Label(cell, image=img, bg=BG).pack(side="left", padx=(0, 4))
            tk.Label(cell, text=it, bg=BG, fg=SOFT, font=(FONT, 8), anchor="w").pack(side="left")
        return row

    # ---------- balão com a descrição do item ----------
    def tip(self, widget, item):
        if not self.data.get("descricoes", {}).get(item):
            return
        widget.bind("<Enter>", lambda e: self._tip_schedule(e, item), add="+")
        widget.bind("<Leave>", lambda e: self._tip_hide(), add="+")

    def _tip_schedule(self, e, item):
        self._tip_hide()
        self._tip_job = self.root.after(250, lambda: self._tip_show(e.x_root, e.y_root, item))

    def _tip_show(self, x, y, item):
        info = self.data.get("descricoes", {}).get(item, {})
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=GOLD)
        inner = tk.Frame(win, bg="#0f0d16", padx=8, pady=6)
        inner.pack(padx=1, pady=1)
        head = tk.Frame(inner, bg="#0f0d16")
        head.pack(fill="x")
        img = self.icon("itens", item, 20)
        if img:
            tk.Label(head, image=img, bg="#0f0d16").pack(side="left", padx=(0, 5))
        tk.Label(head, text=item, bg="#0f0d16", fg=GOLD, font=(FONT, 9, "bold")).pack(side="left")
        if info.get("atributos"):
            tk.Label(inner, text=info["atributos"], bg="#0f0d16", fg=ACC, font=(FONT, 8),
                     justify="left", anchor="w", wraplength=260).pack(fill="x", pady=(4, 0))
        if info.get("efeito"):
            tk.Label(inner, text=info["efeito"], bg="#0f0d16", fg=FG, font=(FONT, 8),
                     justify="left", anchor="w", wraplength=260).pack(fill="x", pady=(4, 0))
        recipe = self.recipe_of(item)
        rec = tk.Frame(inner, bg="#0f0d16")
        rec.pack(fill="x", pady=(6, 0))
        if recipe:
            tk.Label(rec, text="Receita:", bg="#0f0d16", fg=DIM, font=(FONT, 8, "bold")).pack(side="left", padx=(0, 4))
            for i, comp in enumerate(recipe):
                if i:
                    tk.Label(rec, text="+", bg="#0f0d16", fg=DIM, font=(FONT, 8)).pack(side="left", padx=3)
                im = self.icon("itens", comp, 20)
                if im:
                    tk.Label(rec, image=im, bg="#0f0d16").pack(side="left", padx=(0, 2))
                tk.Label(rec, text=comp, bg="#0f0d16", fg=SOFT, font=(FONT, 8)).pack(side="left")
        elif item in self.data.get("componentes", []):
            tk.Label(rec, text="Componente básico (vem de rodadas, baús e carrossel).",
                     bg="#0f0d16", fg=DIM, font=(FONT, 7)).pack(side="left")
        win.update_idletasks()
        sw = self.root.winfo_screenwidth()
        px = x + 14 if x + 14 + win.winfo_reqwidth() < sw else x - win.winfo_reqwidth() - 10
        win.geometry(f"+{px}+{y + 12}")
        self._tip_win = win

    def tip_text(self, widget, title, text, kind=None, color=None):
        if not text:
            return
        widget.bind("<Enter>", lambda e: self._tip_text_schedule(e, title, text, kind, color), add="+")
        widget.bind("<Leave>", lambda e: self._tip_hide(), add="+")

    def _tip_text_schedule(self, e, title, text, kind, color=None):
        self._tip_hide()
        self._tip_job = self.root.after(250, lambda: self._tip_text_show(e.x_root, e.y_root, title, text, kind, color))

    def _tip_text_show(self, x, y, title, text, kind, color=None):
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=GOLD)
        inner = tk.Frame(win, bg="#0f0d16", padx=8, pady=6)
        inner.pack(padx=1, pady=1)
        head = tk.Frame(inner, bg="#0f0d16")
        head.pack(fill="x")
        if kind == "sinergia":
            img = self.icon("sinergia_k" if color else "sinergia", title, 16)
            cv = tk.Canvas(head, width=18, height=18, bg="#0f0d16", highlightthickness=0, bd=0)
            circ = self.circle_img(color)
            if circ:
                cv.create_image(9, 9, image=circ)
            if img:
                cv.create_image(9, 9, image=img)
            cv.pack(side="left", padx=(0, 6))
        else:
            img = self.icon(kind, title, 20) if kind else None
            if img:
                tk.Label(head, image=img, bg="#0f0d16").pack(side="left", padx=(0, 5))
        tk.Label(head, text=title, bg="#0f0d16", fg=GOLD, font=(FONT, 9, "bold")).pack(side="left")
        tk.Label(inner, text=text, bg="#0f0d16", fg=FG, font=(FONT, 8),
                 justify="left", anchor="w", wraplength=260).pack(fill="x", pady=(4, 0))
        win.update_idletasks()
        sw = self.root.winfo_screenwidth()
        px = x + 14 if x + 14 + win.winfo_reqwidth() < sw else x - win.winfo_reqwidth() - 10
        win.geometry(f"+{px}+{y + 12}")
        self._tip_win = win

    def _tip_champ_schedule(self, e, name):
        self._tip_hide()
        self._tip_job = self.root.after(200, lambda: self._tip_champ_show(e.x_root, e.y_root, name))

    def _tip_champ_show(self, x, y, name):
        c = self.comp() or {}
        info = self.data.get("campeoes_info", {}).get(name, {})
        cost = self.data.get("custos", {}).get(name)
        traits = self.data.get("tracos", {}).get(name, [])
        comp_items = next((ch.get("itens", []) for ch in c.get("campeoes", [])
                           if ch.get("nome") == name and ch.get("itens")), [])
        is_carry = any(ch.get("nome") == name and ch.get("carry") for ch in c.get("campeoes", []))
        bg = "#0f0d16"
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=GOLD)
        inner = tk.Frame(win, bg=bg, padx=8, pady=6)
        inner.pack(padx=1, pady=1)
        head = tk.Frame(inner, bg=bg)
        head.pack(fill="x")
        img = self.icon("campeoes_r", name, 44)
        if img:
            tk.Label(head, image=img, bg=bg).pack(side="left", padx=(0, 6))
        tx = tk.Frame(head, bg=bg)
        tx.pack(side="left", fill="x")
        tk.Label(tx, text=self.pt(name) + ("  ★ carry" if is_carry else ""), bg=bg, fg=GOLD,
                 font=(FONT, 9, "bold"), anchor="w").pack(fill="x")
        st = (c.get("estrelas") or {}).get(name)
        sub = (f"Custo {cost}" if cost else "") + ("  ·  " + ", ".join(traits) if traits else "")
        if st:
            sub += f"\nMeta no time final: {'★' * st} ({st} estrela{'s' if st > 1 else ''})"
        if sub:
            tk.Label(tx, text=sub, bg=bg, fg=DIM, font=(FONT, 7), anchor="w", justify="left").pack(fill="x")

        def item_rows(title, items, color):
            tk.Label(inner, text=title, bg=bg, fg=color, font=(FONT, 8, "bold"), anchor="w").pack(fill="x", pady=(6, 1))
            for it in items:
                row = tk.Frame(inner, bg=bg)
                row.pack(fill="x")
                im = self.icon("itens", it, 20)
                if im:
                    tk.Label(row, image=im, bg=bg).pack(side="left", padx=(0, 4))
                tk.Label(row, text=it, bg=bg, fg=FG, font=(FONT, 8), anchor="w").pack(side="left")

        if comp_items:
            item_rows("Itens nessa comp:", comp_items, GREEN)
        gen = [i for i in info.get("itens", []) if i not in comp_items]
        if info.get("itens") and (not comp_items or gen):
            item_rows("Mais usados no patch:" if comp_items else "Itens recomendados:",
                      info["itens"] if not comp_items else gen, ACC)
        if info.get("desbloqueio"):
            tk.Label(inner, text="🔒 Precisa desbloquear:", bg=bg, fg="#ff9f43", font=(FONT, 8, "bold"),
                     anchor="w").pack(fill="x", pady=(6, 1))
            tk.Label(inner, text=info["desbloqueio"], bg=bg, fg=FG, font=(FONT, 8), justify="left",
                     anchor="w", wraplength=240).pack(fill="x")
        win.update_idletasks()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        px = x + 14 if x + 14 + win.winfo_reqwidth() < sw else x - win.winfo_reqwidth() - 10
        py = y + 12 if y + 12 + win.winfo_reqheight() < sh else max(0, y - win.winfo_reqheight() - 10)
        win.geometry(f"+{px}+{py}")
        self._tip_win = win

    def _tip_hide(self):
        if getattr(self, "_tip_job", None):
            self.root.after_cancel(self._tip_job)
            self._tip_job = None
        if getattr(self, "_tip_win", None) is not None:
            try:
                self._tip_win.destroy()
            except tk.TclError:
                pass
            self._tip_win = None

    def recipe_of(self, item):
        if not hasattr(self, "_recipes") or self._recipes_src is not self.data:
            self._recipes = {r[2]: (r[0], r[1]) for r in self.data.get("receitas", [])}
            self._recipes_src = self.data
        return self._recipes.get(item)

    ITEM_ALIASES = {"Placa": "Placa Gargolítica", "Semblante": "Semblante Espiritual",
                    "Warmog": "Armadura de Warmog", "Guinsoo": "Lâmina da Fúria de Guinsoo",
                    "Cráquem": "Fúria do Cráquem", "Capuz de Rabadon": "Capuz da Morte de Rabadon",
                    "Gume": "Gume do Infinito", "Lança": "Lança de Shojin", "Manopla": "Manopla Adornada",
                    "Lágrima da Deusa": "Lágrima", "Bastão Desnecessariamente Grande": "Bastão",
                    "Cinto do Gigante": "Cinto", "Luvas do Pugilista": "Luvas"}

    def rich(self, text, fg=SOFT, size=8, pady=0, indent=0, bold=False):
        """Texto com os nomes de itens destacados; passar o mouse mostra o balão."""
        t = tk.Text(self.body, bg=BG, fg=fg, font=(FONT, size, "bold" if bold else "normal"),
                    wrap="word", relief="flat", bd=0, highlightthickness=0, height=1, width=1,
                    cursor="arrow", padx=0, pady=0, takefocus=0)
        t.insert("1.0", text)
        desc = self.data.get("descricoes", {})
        names = [(n, n) for n in desc] + [(a, n) for a, n in self.ITEM_ALIASES.items() if n in desc]
        names.sort(key=lambda x: -len(x[0]))
        taken = []
        k = 0
        for shown, real in names:
            start = 0
            while True:
                i = text.find(shown, start)
                if i < 0:
                    break
                j = i + len(shown)
                start = j
                before = text[i - 1] if i > 0 else " "
                after = text[j] if j < len(text) else " "
                if before.isalnum() or after.isalnum():
                    continue
                if any(i < b and j > a for a, b in taken):
                    continue
                taken.append((i, j))
                tag = f"it{k}"
                k += 1
                t.tag_add(tag, f"1.0+{i}c", f"1.0+{j}c")
                t.tag_configure(tag, foreground=GOLD, underline=True)
                t.tag_bind(tag, "<Enter>", lambda e, it=real: self._tip_schedule(e, it))
                t.tag_bind(tag, "<Leave>", lambda e: self._tip_hide())
        t.configure(state="disabled")
        # altura calculada medindo as palavras (não depende da janela já estar desenhada)
        f = tkfont.Font(font=t.cget("font"))
        avail = WIDTH - 24 - indent
        lines = 0
        for para in text.split("\n"):
            lines += 1
            cur = 0
            for word in para.split(" "):
                w = f.measure(word + " ")
                if cur and cur + w > avail:
                    lines += 1
                    cur = w
                else:
                    cur += w
        t.configure(height=max(1, lines))
        t.pack(fill="x", padx=(indent, 0), pady=pady)
        return t

    def traits_of(self, name):
        tr = self.data.get("tracos", {})
        return tr.get(name) or tr.get(clean(name), [])

    def active_traits(self, team):
        """Retorna [(traço, qtd, limiares, ativo)] ordenado: ativos primeiro."""
        counts = {}
        for name in {clean(n) for n in team}:
            for t in self.traits_of(name):
                counts[t] = counts.get(t, 0) + 1
        lim = self.data.get("limiares", {})
        out = []
        for t, n in counts.items():
            bps = lim.get(t, [1])
            out.append((t, n, bps, n >= bps[0]))
        out.sort(key=lambda x: (not x[3], -x[1], x[0]))
        return out

    # ---------- interface ----------
    def _build_header(self):
        h = tk.Frame(self.root, bg=BG2)
        h.pack(fill="x")
        h.bind("<ButtonPress-1>", self._start_drag)
        h.bind("<B1-Motion>", self._drag)

        close = tk.Label(h, text="×", bg=BG2, fg=DIM, font=(FONT, 12), padx=6, cursor="hand2")
        close.pack(side="right")
        close.bind("<Button-1>", lambda e: self.root.destroy())

        self.min_btn = tk.Label(h, text="—", bg=BG2, fg=DIM, font=(FONT, 10, "bold"), padx=4, cursor="hand2")
        self.min_btn.bind("<Button-1>", lambda e: self.toggle_min())
        rel = tk.Label(h, text="⟳", bg=BG2, fg=DIM, font=(FONT, 11), padx=3, cursor="hand2")
        rel.pack(side="right")
        rel.bind("<Button-1>", lambda e: self.manual_update())
        self.min_btn.pack(side="right")

        grip = tk.Label(h, text="⠿", bg=BG2, fg=ACC, font=(FONT, 11, "bold"), padx=3, cursor="fleur")
        grip.pack(side="left")
        grip.bind("<ButtonPress-1>", self._start_drag)
        grip.bind("<B1-Motion>", self._drag)
        grip.bind("<Enter>", lambda e: grip.configure(fg=GOLD))
        grip.bind("<Leave>", lambda e: grip.configure(fg=ACC))

        self.tab_btns = {}
        for key, label in TABS:
            b = tk.Label(h, text=label, bg=BG2, fg=DIM, font=(FONT, 8, "bold"),
                         padx=3, pady=4, cursor="hand2")
            b.pack(side="left")
            b.bind("<Button-1>", lambda e, k=key: self.set_tab(k))
            self.tab_btns[key] = b

    def _start_drag(self, e):
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()

    def _drag(self, e):
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def set_tab(self, key):
        self.tab = key
        self.render()

    def label(self, text, fg=FG, size=9, bold=False, pady=0, parent=None):
        l = tk.Label(parent or self.body, text=text, bg=BG, fg=fg, justify="left", anchor="w",
                     font=(FONT, size, "bold" if bold else "normal"), wraplength=WIDTH - 24)
        l.pack(fill="x", pady=pady)
        return l

    def section(self, text):
        self.label(text, fg=GOLD, size=8, bold=True, pady=(8, 2))

    def copy_button(self, code, text, missing=None):
        btn = tk.Label(self.body, text="📋  " + text, bg="#3a2f5c", fg=FG,
                       font=(FONT, 8, "bold"), pady=4, cursor="hand2")
        btn.pack(fill="x", pady=(6, 0))
        btn.bind("<Button-1>", lambda e: self.copy_code(btn, code, text))
        if missing:
            self.label("Sem " + ", ".join(missing) + " no código (adicione na mão no Planejador).",
                       fg=DIM, size=7)

    def copy_code(self, btn, code, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(code)
        self.root.update()
        btn.configure(text="✔  Copiado! Cole no Planejador de Time do jogo", bg="#2f5c3a")
        self.root.after(2500, lambda: btn.winfo_exists() and btn.configure(
            text="📋  " + text, bg="#3a2f5c"))

    TRAIT_COLORS = {"bronze": "#c27a4a", "prata": "#b8c4d0", "ouro": "#f0c34a", "prisma": "#d68cff"}

    def trait_color(self, n, bps):
        """Cor do ícone pelo nível alcançado, como no jogo: bronze, prata, ouro, prismático."""
        reached = [b for b in bps if b <= n]
        if not reached:
            return None
        if len(bps) == 1:
            return self.TRAIT_COLORS["ouro"]
        pos = (len(reached) - 1) / (len(bps) - 1)
        if pos >= 1:
            return self.TRAIT_COLORS["prisma" if len(bps) >= 4 else "ouro"]
        if pos >= 0.67:
            return self.TRAIT_COLORS["ouro"]
        if pos >= 0.34:
            return self.TRAIT_COLORS["prata"]
        return self.TRAIT_COLORS["bronze"]

    def circle_img(self, color):
        name = next((k for k, v in self.TRAIT_COLORS.items() if v == color), "off")
        key = ("circ", name)
        if key not in self._img:
            try:
                if self._icon_pack is None:
                    with open(os.path.join(BASE, "icones.json"), encoding="utf-8") as fh:
                        self._icon_pack = json.load(fh)
                self._img[key] = tk.PhotoImage(data=self._icon_pack["circ"][name])
            except Exception:
                self._img[key] = None
        return self._img[key]

    def render_traits(self, team):
        box = tk.Frame(self.body, bg=BG)
        box.pack(fill="x")
        descs = self.data.get("sinergias", {}).get("desc", {})
        for t, n, bps, active in self.active_traits(team):
            if len(bps) == 1 and bps[0] == 1 and n == 1:
                txt = f"{t}  (única)"
            else:
                nxt = next((b for b in bps if b > n), None)
                txt = f"{t}  {n}  ({'/'.join(map(str, bps))})"
                if not active:
                    txt += f"  — falta {bps[0] - n}"
                elif nxt:
                    txt += f"  — próximo: {nxt}"
            row = tk.Frame(box, bg=BG, cursor="question_arrow")
            row.pack(fill="x", pady=0)
            color = self.trait_color(n, bps) if active else None
            img = self.icon("sinergia_k" if color else "sinergia", t, 16)
            ic = tk.Canvas(row, width=18, height=18, bg=BG, highlightthickness=0, bd=0)
            circ = self.circle_img(color)
            if circ:
                ic.create_image(9, 9, image=circ)
            else:
                ic.create_oval(1, 1, 17, 17, fill=color or "#2a2838", outline="#0d0b12" if color else "#4a4658")
            if img:
                ic.create_image(9, 9, image=img)
            ic.pack(side="left", padx=(0, 5), pady=0)
            lb = tk.Label(row, text=txt, bg=BG, fg=GOLD if active else DIM, font=(FONT, 8), anchor="w", pady=0, bd=0)
            lb.pack(side="left", fill="x")
            d = descs.get(t, "")
            info = d + ("\n\nNíveis: " + " / ".join(map(str, bps)) if bps and bps != [1] else "")
            for w in (row, ic, lb):
                self.tip_text(w, t, info, "sinergia", color)

    def toggle_min(self):
        self.minimized = not self.minimized
        if self.minimized:
            self.body.pack_forget()
        else:
            self.body.pack(fill="both", expand=True, padx=10, pady=(4, 10))
        self.render()

    def comp_bar(self):
        """Botões das comps logo abaixo da barra principal."""
        comps = self.data.get("comps", [])
        if not comps:
            return
        per_row = 8 if len(comps) <= 8 else (len(comps) + 1) // 2
        for i, c in enumerate(comps):
            if i % per_row == 0:
                bar = tk.Frame(self.body, bg=BG)
                bar.pack(fill="x", pady=(0, 2 if i + per_row < len(comps) else 4))
            sel = i == self.comp_idx
            carry = next((ch["nome"] for ch in c.get("campeoes", []) if ch.get("carry")), "")
            short = c.get("curto") or c.get("nome", "").split(" ")[0]
            m = re.search(r"\[([^\]/]+)", c.get("nome", ""))
            tier = m.group(1).strip() if m else ""
            if tier.lower().startswith("exp"):
                tier = "exp"
            if tier:
                short = f"{short} ({tier})"
            wpx = max(38, (WIDTH - 30) // per_row - 4)
            b = self.chip(bar, short, "campeoes", carry, 20, 6, wpx,
                          bg=ACC if sel else BG2, fg=BG if sel else SOFT,
                          font=(FONT, 7, "bold"), compound_side="top", pady=2, cursor="hand2")
            b.pack(side="left", padx=1, expand=True, fill="x")
            b.bind("<Button-1>", lambda e, idx=i: (setattr(self, "comp_idx", idx), self.render()))

    def render(self):
        self._tip_hide()
        for w in self.body.winfo_children():
            w.destroy()
        for k, b in self.tab_btns.items():
            b.configure(fg=ACC if k == self.tab else DIM)
        self.min_btn.configure(text="▢" if self.minimized else "—")
        if self.minimized:
            self.root.update_idletasks()
            hdr = self.root.winfo_children()[0]
            self.root.geometry(f"{WIDTH}x{hdr.winfo_reqheight()}")
            return
        if self.update_msg:
            self.label("⬆ " + self.update_msg, fg=GREEN, size=8, bold=True, pady=(0, 4))
        if self.error:
            self.label(self.error, fg=RED)
        else:
            c = self.comp()
            if self.tab in ("comp", "niveis", "posicao") and c:
                self.comp_bar()
                self.label(c.get("nome", "Comp"), fg=ACC, size=11, bold=True)
            {"comp": self.render_comp, "niveis": self.render_levels,
             "posicao": self.render_board, "itens": self.render_items,
             "eco": self.render_eco, "qual": self.render_qual, "aprim": self.render_aprim}[self.tab]()
            if self.tab in ("comp", "niveis", "posicao"):
                n = len(self.data.get("comps", []))
                self.label(f"Clique numa comp acima ou F9 pra trocar ({self.comp_idx + 1}/{n})    F8: esconder"
                           f"    v{self.version_name()}", fg=DIM, size=7, pady=(8, 0))
        self.root.update_idletasks()
        self.root.geometry(f"{WIDTH}x{self.root.winfo_reqheight()}")

    # ---- aba Comp ----
    def render_comp(self):
        c = self.comp()
        if not c:
            self.label("Nenhuma comp no comps.json.", fg=DIM)
            return
        if c.get("experimental"):
            box = tk.Frame(self.body, bg="#2b2140", padx=6, pady=4)
            box.pack(fill="x", pady=(2, 4))
            tk.Label(box, text="🧪 EXPERIMENTAL: comp criada pela análise da IA", bg="#2b2140", fg=ACC,
                     font=(FONT, 8, "bold"), anchor="w").pack(fill="x")
            tk.Label(box, text=c.get("analise", ""), bg="#2b2140", fg=SOFT, font=(FONT, 7),
                     anchor="w", justify="left", wraplength=WIDTH - 40).pack(fill="x", pady=(2, 0))
            if c.get("ganhar_lobby"):
                tk.Label(box, text="🏆 " + c["ganhar_lobby"], bg="#2b2140", fg=GOLD, font=(FONT, 7, "bold"),
                         anchor="w", justify="left", wraplength=WIDTH - 40).pack(fill="x", pady=(3, 0))
        if c.get("fonte"):
            tk.Label(self.body, text="📊 Tier nos sites: " + c["fonte"], bg=BG, fg=DIM, font=(FONT, 7),
                     anchor="w", justify="left", wraplength=WIDTH - 30).pack(fill="x", pady=(0, 3))
        if c.get("plano"):
            self.label(c["plano"], fg=DIM, size=8)
        niveis = c.get("niveis", {})
        top = max(niveis, key=int) if niveis else None
        if c.get("codigo"):
            miss = c.get("codigos", {}).get(top, {}).get("faltando")
            self.copy_button(c["codigo"], f"Copiar código do time final (nível {top})", miss)
        self.section("CAMPEÕES E ITENS")
        for ch in c.get("campeoes", []):
            itens = ch.get("itens", [])
            if not itens and not ch.get("carry"):
                continue
            line = tk.Frame(self.body, bg=BG)
            line.pack(fill="x", pady=(3, 0))
            img = self.icon("campeoes", ch.get("nome", ""), 28)
            if img:
                tk.Label(line, image=img, bg=BG).pack(side="left", padx=(0, 6))
            tk.Label(line, text=("★ " if ch.get("carry") else "") + self.pt(ch.get("nome", "?")),
                     bg=BG, fg=GOLD if ch.get("carry") else FG,
                     font=(FONT, 9, "bold")).pack(side="left")
            for it in reversed(itens):
                im = self.icon("itens", it, 20)
                if im:
                    il = tk.Label(line, image=im, bg=BG)
                    il.pack(side="right", padx=1)
                    self.tip(il, it)
            if itens:
                self.rich(" · ".join(itens), fg=DIM, size=7, indent=34)
        if top:
            self.section(f"SINERGIAS DO TIME FINAL (nível {top})")
            self.render_traits(niveis[top])
        augs = c.get("augments")
        if augs:
            if not hasattr(self, "open_comp_aug"):
                self.open_comp_aug = False
            h = tk.Label(self.body, text=("▼ " if self.open_comp_aug else "▶ ") + "APRIMORAMENTOS"
                         + ("" if self.open_comp_aug else "  (clique pra abrir)"),
                         bg="#2f3d5c", fg=GOLD, font=(FONT, 8, "bold"), anchor="w", padx=6, pady=3, cursor="hand2")
            h.pack(fill="x", pady=(8, 2))
            h.bind("<Button-1>", lambda e: self._toggle_comp_aug())
            if self.open_comp_aug:
                self.render_aug_list(augs.values() if isinstance(augs, dict) else [augs])
        if c.get("dicas"):
            self.section("DICAS")
            self.label(c["dicas"], fg=SOFT, size=8)

    # ---- aba Níveis ----
    def render_levels(self):
        c = self.comp()
        niveis = (c or {}).get("niveis", {})
        if not niveis:
            self.label("Sem times por nível pra essa comp.", fg=DIM)
            return
        levels = sorted(niveis, key=int)
        if self.level not in niveis:
            self.level = levels[0]
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", pady=(6, 2))
        tk.Label(row, text="Nível:", bg=BG, fg=DIM, font=(FONT, 8)).pack(side="left")
        for lv in levels:
            sel = lv == self.level
            b = tk.Label(row, text=f" {lv} ", bg=ACC if sel else BG2, fg=BG if sel else FG,
                         font=(FONT, 9, "bold"), padx=4, pady=1, cursor="hand2")
            b.pack(side="left", padx=2)
            b.bind("<Button-1>", lambda e, v=lv: (setattr(self, "level", v), self.render()))

        team = niveis[self.level]
        info = c.get("codigos", {}).get(self.level)
        if info:
            self.copy_button(info["codigo"], f"Copiar código do time do nível {self.level}",
                             info.get("faltando"))

        # o que muda em relação ao nível anterior
        idx = levels.index(self.level)
        if idx > 0:
            prev = niveis[levels[idx - 1]]
            prev_c, cur_c = [clean(n) for n in prev], [clean(n) for n in team]
            sai = [self.pt(n) for n in prev_c if n not in cur_c]
            entra = [self.pt(n) for n in cur_c if n not in prev_c]
            self.section(f"MUDANÇAS DO NÍVEL {levels[idx - 1]} PRO {self.level}")
            self.label("Sai:  " + (", ".join(sai) if sai else "ninguém"), fg=RED if sai else DIM, size=8)
            self.label("Entra:  " + (", ".join(entra) if entra else "ninguém"),
                       fg=GREEN if entra else DIM, size=8)
        else:
            self.section("COMEÇO")
            self.label("Primeiro time da comp. Pegue essas unidades no início.", fg=DIM, size=8)

        carries = {ch["nome"] for ch in c.get("campeoes", []) if ch.get("carry")}
        prev_set = {clean(n) for n in niveis[levels[idx - 1]]} if idx > 0 else set()
        self.section(f"TIME NO NÍVEL {self.level}  ({len(team)} unidades)")
        for name in team:
            n = clean(name)
            traits = ", ".join(self.traits_of(n))
            is_new = idx > 0 and n not in prev_set
            mark = "★ " if n in carries else "•  "
            fg = GOLD if n in carries else (GREEN if is_new else SOFT)
            line = tk.Frame(self.body, bg=BG)
            line.pack(fill="x", pady=1)
            img = self.icon("campeoes", n, 20)
            if img:
                tk.Label(line, image=img, bg=BG).pack(side="left", padx=(0, 4))
                mark = "★ " if n in carries else ""
            tk.Label(line, text=mark + self.pt(name), bg=BG, fg=fg, anchor="w",
                     font=(FONT, 9, "bold" if n in carries else "normal")).pack(side="left")
            tk.Label(line, text=traits, bg=BG, fg=DIM, anchor="e",
                     font=(FONT, 7)).pack(side="right")

        plano = c.get("itens_plano", {})
        txt_lv = plano.get("niveis", {}).get(self.level)
        if txt_lv:
            self.section(f"ITENS NO NÍVEL {self.level}")
            self.rich(txt_lv, fg=FG, size=8)

        self.section("SINERGIAS ATIVAS")
        self.render_traits(team)

        if plano.get("prioridade"):
            self.section("PRIORIDADE DE ITENS")
            self.rich(plano["prioridade"], fg=SOFT, size=8)
        if plano.get("componentes"):
            self.rich("Carrossel (ordem): " + "  >  ".join(plano["componentes"]),
                      fg=ACC, size=8, pady=(3, 0))

        if c.get("economia"):
            self.section("ECONOMIA / QUANDO SUBIR")
            self.label(c["economia"], fg=SOFT, size=8)

    # ---- aba Posição ----
    def render_board(self):
        c = self.comp()
        layouts = (c or {}).get("posicoes") or ({"Padrão": c["posicao"]} if c and c.get("posicao") else {})
        if not layouts:
            self.label("Sem posicionamento pra essa comp.", fg=DIM)
            return
        if self.matchup not in layouts:
            self.matchup = next(iter(layouts))
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", pady=(6, 2))
        for name in layouts:
            sel = name == self.matchup
            b = tk.Label(row, text=name, bg=ACC if sel else BG2, fg=BG if sel else FG,
                         font=(FONT, 8, "bold"), padx=5, pady=2, cursor="hand2")
            b.pack(side="left", padx=(0, 3))
            b.bind("<Button-1>", lambda e, v=name: (setattr(self, "matchup", v), self.render()))

        pos = layouts[self.matchup]
        carries = {ch["nome"] for ch in c.get("campeoes", []) if ch.get("carry")}
        self.label("▲ FRENTE (lado do inimigo)", fg=DIM, size=7, pady=(4, 0))
        r = 26
        w = math.sqrt(3) * r
        cw = int(w * 7 + w / 2 + 6)
        ch_ = int(r * 2 + 1.5 * r * 3 + 6)
        cv = tk.Canvas(self.body, width=cw, height=ch_, bg=BG, highlightthickness=0)
        cv.pack(pady=2)
        occupied = {(p[0], p[1]): p[2] for p in pos}
        overlays = []
        for rr in range(4):
            for col in range(7):
                cx = 3 + w / 2 + col * w + (w / 2 if rr % 2 else 0)
                cy = 3 + r + rr * 1.5 * r
                pts = []
                for k in range(6):
                    ang = math.radians(60 * k - 30)
                    pts += [cx + (r - 1) * math.cos(ang), cy + (r - 1) * math.sin(ang)]
                name = occupied.get((rr, col))
                is_carry = name in carries
                fill = "#4a3b1a" if is_carry else ("#2e2a40" if name else "#1c1a26")
                outline = GOLD if is_carry else ("#5d5680" if name else "#2a2738")
                tag = f"u{rr}_{col}"
                cv.create_polygon(pts, fill=fill, outline=outline, width=2 if is_carry else 1,
                                  tags=(tag,) if name else ())
                if not name:
                    continue
                short = {"Twisted Fate": "TF", "Renata Glasc": "Renata", "Dr. Mundo": "Mundo",
                         "Baron Nashor": "Barão", "Nunu & Willump": "Nunu",
                         "Akali (K/DA)": "Akali", "Akali (True Damage)": "Akali"}.get(name, self.pt(name))[:8]
                img = self.icon("campeoes_r", name, 44) or self.icon("campeoes", name, 28)
                stars = (c.get("estrelas") or {}).get(name)
                txtcol = GOLD if is_carry else FG
                if img:
                    cv.create_image(cx, cy, image=img, tags=(tag,))
                else:
                    cv.create_text(cx, cy, text=short, fill=txtcol, font=(FONT, 7, "bold"), tags=(tag,))
                overlays.append((cx, cy, tag, stars, short if img else None, txtcol, is_carry))
                cv.tag_bind(tag, "<Enter>", lambda e, n=name: self._tip_champ_schedule(e, n))
                cv.tag_bind(tag, "<Leave>", lambda e: self._tip_hide())
                cv.tag_bind(tag, "<Motion>", lambda e: None)
        for cx, cy, tag, stars, short, txtcol, is_carry in overlays:
            if stars:
                sc = {1: "#c9d1e0", 2: GOLD, 3: "#e08cff"}.get(stars, GOLD)
                sid = cv.create_text(cx, cy - 15, text="★" * stars, fill=sc, font=(FONT, 7, "bold"), tags=(tag,))
                x1, y1, x2, y2 = cv.bbox(sid)
                bid = cv.create_rectangle(x1 - 2, y1 + 1, x2 + 2, y2 - 1, fill="#15131d", outline="", tags=(tag,))
                cv.tag_raise(sid, bid)
            if short:
                tid = cv.create_text(cx, cy + 14, text=short, fill=txtcol, font=(FONT, 6, "bold"), tags=(tag,))
                x1, y1, x2, y2 = cv.bbox(tid)
                rid = cv.create_rectangle(x1 - 2, y1, x2 + 2, y2, fill="#15131d",
                                          outline=GOLD if is_carry else "#3d3852", tags=(tag,))
                cv.tag_raise(tid, rid)
        self.label("▼ FUNDO      moldura dourada = carry  ·  ★ = estrelas pro time final", fg=DIM, size=7)
        self.label("Passe o mouse no campeão: itens recomendados e como desbloquear.", fg=DIM, size=7)

        conf = self.data.get("confrontos", {}).get(self.matchup, {})
        if conf.get("contra"):
            self.label("Contra: " + conf["contra"], fg=ACC, size=8, pady=(6, 2))
        for tip in conf.get("dicas", []):
            self.rich("•  " + tip, fg=SOFT, size=8)
        if c.get("dica_posicao"):
            self.label("Nessa comp: " + c["dica_posicao"], fg=GOLD, size=8, pady=(4, 0))

    # ---- aba Itens ----
    def render_items(self):
        comps_ = list(self.data.get("componentes", []))
        receitas = self.data.get("receitas", [])
        arts = self.data.get("artefatos", [])
        desc = self.data.get("descricao_itens", {})
        grid = tk.Frame(self.body, bg=BG)
        grid.pack(fill="x", pady=(6, 6))
        chips = comps_ + (["Artefatos"] if arts else [])
        for i, comp in enumerate(chips):
            sel = comp == self.sel_comp
            if comp == "Artefatos":
                b = tk.Label(grid, text="✦ Artefatos", width=14, bg=ACC if sel else "#3a2f5c",
                             fg=BG if sel else FG, anchor="w", font=(FONT, 8, "bold"),
                             padx=4, pady=4, cursor="hand2")
            else:
                b = self.chip(grid, " " + comp, "itens", comp, 20, 14, 100,
                              bg=ACC if sel else BG2, fg=BG if sel else FG, anchor="w",
                              font=(FONT, 8, "bold"), padx=4, pady=2, cursor="hand2")
            b.grid(row=i // 3, column=i % 3, padx=2, pady=2, sticky="ew")
            b.bind("<Button-1>", lambda e, c=comp: self.pick_component(c))
            self.tip(b, comp)
        if not self.sel_comp:
            self.label("Clique num componente pra ver o que ele forma. "
                       "Passe o mouse num item pra ver o que ele dá.", fg=DIM, size=8)
            return

        if self.sel_comp == "Artefatos":
            self.label(desc.get("artefatos", ""), fg=DIM, size=7, pady=(0, 4))
            ag = tk.Frame(self.body, bg=BG)
            ag.pack(fill="x")
            ag.columnconfigure(0, weight=1, uniform="art")
            ag.columnconfigure(1, weight=1, uniform="art")
            infos = self.data.get("descricoes", {})
            for i, n in enumerate(arts):
                cell = tk.Frame(ag, bg=BG2, cursor="question_arrow")
                cell.grid(row=i // 2, column=i % 2, sticky="nwe", padx=1, pady=1)
                img = self.icon("itens", n, 20)
                parts = [cell]
                if img:
                    il = tk.Label(cell, image=img, bg=BG2)
                    il.pack(side="left", padx=(3, 3), pady=2)
                    parts.append(il)
                txt = tk.Frame(cell, bg=BG2)
                txt.pack(side="left", fill="x", expand=True, pady=1)
                parts.append(txt)
                lb = tk.Label(txt, text=n, bg=BG2, fg=FG, font=(FONT, 7, "bold"), anchor="w",
                              justify="left", wraplength=140)
                lb.pack(fill="x")
                parts.append(lb)
                for w in parts:
                    self.tip(w, n)
            self.label("Passe o mouse no artefato pra ver o que ele dá.", fg=DIM, size=7, pady=(4, 0))
            return

        has_emblem = has_tact = False
        for a, b, res in receitas:
            if self.sel_comp in (a, b):
                other = b if a == self.sel_comp else a
                has_emblem |= res.startswith("Emblema")
                has_tact |= "Estrategista" in res
                line = tk.Frame(self.body, bg=BG)
                line.pack(fill="x", pady=1)
                for txt, nm, fg in (("+", other, SOFT), ("→", res, FG)):
                    tk.Label(line, text=txt, bg=BG, fg=DIM, font=(FONT, 9)).pack(side="left", padx=(0, 3))
                    img = self.icon("itens", nm, 20)
                    if img:
                        il = tk.Label(line, image=img, bg=BG)
                        il.pack(side="left", padx=(0, 3))
                        self.tip(il, nm)
                    nl = tk.Label(line, text=nm, bg=BG, fg=fg, font=(FONT, 8, "bold" if fg == FG else "normal"))
                    nl.pack(side="left", padx=(0, 6))
                    self.tip(nl, nm)
        if has_emblem and desc.get("emblema"):
            self.label(desc["emblema"], fg=DIM, size=7, pady=(4, 0))
        if has_tact and desc.get("estrategista"):
            self.label(desc["estrategista"], fg=DIM, size=7)

    def pick_component(self, c):
        self.sel_comp = None if self.sel_comp == c else c
        self.render()

    # ---- aba Qual comp? ----
    def score_comps(self):
        results = []
        for i, c in enumerate(self.data.get("comps", [])):
            niveis = c.get("niveis", {})
            pool = {}
            for lv in sorted(niveis, key=int):
                for n in niveis[lv]:
                    pool.setdefault(clean(n), int(lv))
            top = max(niveis, key=int) if niveis else None
            final = {clean(n) for n in niveis.get(top, [])}
            comps_pri = c.get("itens_plano", {}).get("componentes", [])
            item_pts = 0
            for comp_name, qty in self.have_comps.items():
                if comp_name in comps_pri:
                    item_pts += qty * (len(comps_pri) - comps_pri.index(comp_name))
                elif comp_name in ("Espátula", "Frigideira"):
                    item_pts += qty
            comp_items = {it for ch in c.get("campeoes", []) for it in ch.get("itens", [])}
            for it, qty in self.have_items.items():
                if it in comp_items:
                    item_pts += 8 * qty          # item que a comp usa
                else:
                    rec = self.recipe_of(it)     # senão, vale pelos componentes
                    if rec:
                        for comp_name in rec:
                            if comp_name in comps_pri:
                                item_pts += qty * (len(comps_pri) - comps_pri.index(comp_name)) * 0.5
            have = {clean(u) for u in self.have_units}
            unit_pts = sum(2 if u in final else 1 for u in have if u in pool)
            score = item_pts + unit_pts * 3
            buy = sorted([u for u in pool if u not in have],
                         key=lambda u: (u not in final, pool[u]))
            results.append((score, i, c, buy, unit_pts, item_pts))
        results.sort(key=lambda x: -x[0])
        return results

    def render_qual(self):
        self.label("Qual comp ir?", fg=ACC, size=11, bold=True)
        info = tk.Label(self.body, text=("▼ " if self.show_help else "▶ ") + "Quando e como usar esta aba",
                        bg=BG, fg=GOLD, font=(FONT, 8, "bold"), anchor="w", cursor="hand2")
        info.pack(fill="x", pady=(2, 0))
        info.bind("<Button-1>", lambda e: (setattr(self, "show_help", not self.show_help), self.render()))
        if self.show_help:
            for t in (
                "QUANDO: no estágio 3-2 ou 4-1, que é quando se decide a comp. Também vale depois "
                "do carrossel ou quando você não sabe pra onde ir.",
                "ANTES DISSO (2-1 a 3-1): não use. Jogue o time mais forte que tiver e monte itens cedo.",
                "COMO: marque os componentes soltos, os itens já montados e as peças do banco e do "
                "tabuleiro, de preferência as 2★ e os pares.",
                "RESULTADO: vá na comp em 1º. Se as duas primeiras estiverem perto, siga a que mais "
                "aparece na sua loja. Se outro jogador estiver pegando as mesmas peças, vá na 2ª.",
                "DEPOIS: clique na comp pra abrir o passo a passo dela na aba Níveis.",
            ):
                self.label("•  " + t, fg=SOFT, size=7)
        else:
            self.label("Marque componentes, itens (botão direito tira) e as peças do banco/tabuleiro.",
                       fg=DIM, size=7)

        self.render_early_boards()
        self.render_early_units()

        if self.qual_msg:
            self.label("✔ " + self.qual_msg, fg=GREEN, size=8, bold=True, pady=(8, 0))
            self.qual_msg = None

        # ---- seus componentes (recolhível) ----
        n_comp = sum(self.have_comps.values())
        h1 = tk.Label(self.body, text=("▼ " if self.open_mycomps else "▶ ") + "Seus componentes"
                      + (f"  ({n_comp} marcados)" if n_comp else ""),
                      bg="#2f3d5c", fg=FG, font=(FONT, 8, "bold"), anchor="w", padx=6, pady=3, cursor="hand2")
        h1.pack(fill="x", pady=(8, 0))
        h1.bind("<Button-1>", lambda e: self._toggle_pick("comps"))
        if self.open_mycomps:
            grid = tk.Frame(self.body, bg=BG)
            grid.pack(fill="x", pady=(2, 0))
            for i, comp in enumerate(self.data.get("componentes", [])):
                qty = self.have_comps.get(comp, 0)
                b = self.chip(grid, (f" {comp} ×{qty}" if qty else " " + comp), "itens", comp, 20, 15, 100,
                              bg=ACC if qty else BG2, fg=BG if qty else FG, anchor="w",
                              font=(FONT, 7, "bold"), padx=2, pady=1, cursor="hand2")
                b.grid(row=i // 3, column=i % 3, padx=1, pady=1, sticky="ew")
                b.bind("<Button-1>", lambda e, c=comp: self._bump(c, 1))
                b.bind("<Button-3>", lambda e, c=comp: self._bump(c, -1))
                self.tip(b, comp)

        # ---- seus itens prontos (recolhível) ----
        n_it = sum(self.have_items.values())
        h3 = tk.Label(self.body, text=("▼ " if self.open_myitems else "▶ ") + "Seus itens prontos"
                      + (f"  ({n_it} marcados)" if n_it else ""),
                      bg="#2f3d5c", fg=FG, font=(FONT, 8, "bold"), anchor="w", padx=6, pady=3, cursor="hand2")
        h3.pack(fill="x", pady=(3, 0))
        h3.bind("<Button-1>", lambda e: self._toggle_pick("items"))
        if self.open_myitems:
            self.label("Clique no item (de novo soma; botão direito tira). Passe o mouse pra ver o nome.",
                       fg=DIM, size=7)
            items = [r[2] for r in self.data.get("receitas", [])
                     if not r[2].startswith("Emblema") and "Estrategista" not in r[2]]
            arts = list(self.data.get("artefatos", []))
            for title, lst in (("Itens", items), ("Artefatos", arts)):
                if not lst:
                    continue
                tk.Label(self.body, text=title, bg=BG, fg=GOLD if title == "Itens" else "#ff9f43",
                         font=(FONT, 7, "bold"), anchor="w").pack(fill="x", pady=(3, 0))
                ig = tk.Frame(self.body, bg=BG)
                ig.pack(fill="x", pady=(1, 0))
                for i, it in enumerate(lst):
                    qty = self.have_items.get(it, 0)
                    img = self.icon("itens", it, 20)
                    cell = tk.Label(ig, image=img, text=(f"{qty}" if qty else ""), compound="top" if not qty else "left",
                                    bg=GOLD if qty else BG2, fg=BG, font=(FONT, 7, "bold"),
                                    width=34, height=24, cursor="hand2") if img else \
                           tk.Label(ig, text=it[:4], bg=GOLD if qty else BG2, fg=FG, width=4, cursor="hand2")
                    cell.grid(row=i // 9, column=i % 9, padx=1, pady=1)
                    cell.bind("<Button-1>", lambda e, x=it: self._bump_item(x, 1))
                    cell.bind("<Button-3>", lambda e, x=it: self._bump_item(x, -1))
                    self.tip(cell, it)
        elif self.have_items:
            self.rich("Marcados: " + ", ".join(f"{k}" + (f" ×{v}" if v > 1 else "") for k, v in self.have_items.items()),
                      fg=SOFT, size=7, indent=6)

        # ---- suas peças (recolhível) ----
        h2 = tk.Label(self.body, text=("▼ " if self.open_myunits else "▶ ") + "Suas peças"
                      + (f"  ({len(self.have_units)} marcadas)" if self.have_units else ""),
                      bg="#2f3d5c", fg=FG, font=(FONT, 8, "bold"), anchor="w", padx=6, pady=3, cursor="hand2")
        h2.pack(fill="x", pady=(3, 0))
        h2.bind("<Button-1>", lambda e: self._toggle_pick("units"))
        if self.open_myunits:
            custos = self.data.get("custos", {})
            units = set(custos)
            # garante que peças das comps também apareçam, mesmo sem custo na lista
            units |= {clean(n) for c in self.data.get("comps", [])
                      for t in c.get("niveis", {}).values() for n in t
                      if clean(n) not in {clean(x) for x in custos}}
            # custo 7 (Barão, Rakan, Smeech, Sona) só aparece no late: fora da lista do early
            units = {u for u in units if custos.get(u, 0) < 6}
            cost_colors = {1: "#8f9bb3", 2: "#3fbf7f", 3: "#3fa0ff", 4: "#c77dff", 5: "#f2c94c"}
            for cost in sorted({custos.get(u, 0) for u in units}):
                group = sorted([u for u in units if custos.get(u, 0) == cost], key=self.pt)
                tk.Label(self.body, text=(f"Custo {cost}" if cost else "Outras"), bg=BG,
                         fg=cost_colors.get(cost, DIM), font=(FONT, 7, "bold"), anchor="w").pack(fill="x", pady=(3, 0))
                ug = tk.Frame(self.body, bg=BG)
                ug.pack(fill="x")
                for i, u in enumerate(group):
                    on = u in self.have_units
                    short = {"Twisted Fate": "TF", "Renata Glasc": "Renata", "Akali (K/DA)": "Akali KD",
                             "Akali (True Damage)": "Akali TD", "Nunu & Willump": "Nunu",
                             "Baron Nashor": "Barão", "Miss Fortune": "M.Fortune",
                             "Dr. Mundo": "Mundo"}.get(u, self.pt(u))
                    b = self.chip(ug, short[:8], "campeoes", u, 20, 8, 60, anchor="w",
                                  bg=GOLD if on else BG2, fg=BG if on else SOFT,
                                  font=(FONT, 7, "bold" if on else "normal"), pady=0, cursor="hand2")
                    b.grid(row=i // 5, column=i % 5, padx=1, pady=1, sticky="ew")
                    b.bind("<Button-1>", lambda e, x=u: self._toggle_unit(x))

        if not self.have_comps and not self.have_units and not self.have_items:
            self.label("Marque o que você tem pra ver a sugestão.", fg=DIM, size=8, pady=(6, 0))
            return
        clr = tk.Label(self.body, text="Limpar tudo", bg=BG2, fg=DIM, font=(FONT, 7),
                       pady=2, cursor="hand2")
        clr.pack(fill="x", pady=(4, 0))
        clr.bind("<Button-1>", lambda e: (self.have_comps.clear(), self.have_units.clear(),
                                          self.have_items.clear(), self.render()))
        res = self.score_comps()
        best = res[0]
        total = sum(max(r[0], 0) for r in res) or 1
        self.section("RECOMENDAÇÃO")
        for rank, (score, i, c, buy, up, ip) in enumerate(res[:3]):
            pct = round(100 * score / total)
            txt = f"{rank + 1}º  {c['nome'].split('  [')[0]}   {pct}%"
            l = self.label(txt, fg=GOLD if rank == 0 else SOFT, size=9 if rank == 0 else 8,
                           bold=rank == 0)
            l.configure(cursor="hand2")
            l.bind("<Button-1>", lambda e, idx=i: (setattr(self, "comp_idx", idx), self.set_tab("niveis")))
        score, i, c, buy, up, ip = best
        if buy:
            self.label("Compre / procure: " + ", ".join(self.pt(u) for u in buy[:6]),
                       fg=GREEN, size=8, pady=(4, 0))
        fit = [it for it in self.have_items
               if it in {x for ch in c.get("campeoes", []) for x in ch.get("itens", [])}]
        if fit:
            self.rich("Seus itens que encaixam: " + ", ".join(fit), fg=GOLD, size=8)
        plano = c.get("itens_plano", {})
        if plano.get("componentes"):
            self.rich("Próximos componentes: " + "  >  ".join(plano["componentes"][:3]),
                      fg=ACC, size=8)
        if len(res) > 1 and res[1][0] >= 0.85 * best[0] and best[0] > 0:
            self.label("As duas primeiras estão perto: siga a que estiver vindo mais na loja.",
                       fg=DIM, size=7, pady=(3, 0))
        self.label("Clique numa comp pra abrir o passo a passo dela.", fg=DIM, size=7, pady=(3, 0))

    def render_early_boards(self):
        boards = self.data.get("times_early", [])
        if not boards:
            return
        head = tk.Label(self.body, text=("▼ " if self.open_boards else "▶ ") + "Times mais fortes no early",
                        bg="#3a2f5c", fg=FG, font=(FONT, 8, "bold"), anchor="w", padx=6, pady=3,
                        cursor="hand2")
        head.pack(fill="x", pady=(8, 0))
        head.bind("<Button-1>", lambda e: self._toggle_boards())
        if not self.open_boards:
            return
        for b in boards:
            top = tk.Frame(self.body, bg=BG)
            top.pack(fill="x", pady=(5, 0))
            tk.Label(top, text=b["nome"], bg=BG, fg=GOLD, font=(FONT, 8, "bold")).pack(side="left")
            use = tk.Label(top, text="Usar ▸", bg=ACC, fg=BG, font=(FONT, 7, "bold"), padx=6,
                           cursor="hand2")
            use.pack(side="right")
            use.bind("<Button-1>", lambda e, bb=b: self.use_board(bb))
            if b.get("leva_pra"):
                tk.Label(top, text="→ " + b["leva_pra"], bg=BG, fg=DIM, font=(FONT, 7)).pack(side="right", padx=(0, 6))
            row = tk.Frame(self.body, bg=BG)
            row.pack(fill="x")
            for u in b["unidades"]:
                cell = tk.Frame(row, bg=BG, width=62, height=44)
                cell.pack(side="left")
                cell.pack_propagate(False)
                img = self.icon("campeoes", u, 28)
                if img:
                    tk.Label(cell, image=img, bg=BG).pack()
                short = {"Renata Glasc": "Renata"}.get(u, self.pt(u))
                tk.Label(cell, text=short, bg=BG, fg=SOFT, font=(FONT, 7)).pack()
        if self.data.get("times_early_info"):
            self.label(self.data["times_early_info"], fg=DIM, size=7, pady=(3, 0))

    def use_board(self, b):
        """Marca as peças do time em 'Suas peças' e abre os componentes."""
        self.have_units = set(b["unidades"])
        self.open_boards = False
        self.open_units = False
        self.open_cost = set()
        self.show_help = False
        self.open_mycomps = True
        self.open_myunits = False
        self.open_myitems = False
        self.qual_msg = f"Time {b['nome']} marcado! Agora marque seus componentes."
        self.render()

    def _toggle_boards(self):
        self.open_boards = not self.open_boards
        if self.open_boards:
            self.show_help = False
            self.open_units = False
            self.open_cost = set()
            self.open_mycomps = self.open_myunits = self.open_myitems = False
        self.render()

    def _toggle_pick(self, which):
        was = {"comps": self.open_mycomps, "items": self.open_myitems, "units": self.open_myunits}[which]
        self.open_mycomps = self.open_myitems = self.open_myunits = False
        if not was:
            setattr(self, {"comps": "open_mycomps", "items": "open_myitems", "units": "open_myunits"}[which], True)
        if self.open_mycomps or self.open_myunits or self.open_myitems:
            self.open_boards = False
            self.open_units = False
            self.open_cost = set()
        self.render()

    def _toggle_units(self):
        self.open_units = not self.open_units
        self.open_cost = set()
        if self.open_units:
            self.show_help = False
            self.open_boards = False
            self.open_mycomps = self.open_myunits = self.open_myitems = False
        self.render()

    def render_early_units(self):
        early = self.data.get("early_unidades", {})
        if not early:
            return
        head = tk.Label(self.body, text=("▼ " if self.open_units else "▶ ") + "Melhores peças pro early game",
                        bg="#3a2f5c", fg=FG, font=(FONT, 8, "bold"), anchor="w", padx=6, pady=3,
                        cursor="hand2")
        head.pack(fill="x", pady=(4, 0))
        head.bind("<Button-1>", lambda e: self._toggle_units())
        if not self.open_units:
            return
        tier_colors = {"S": "#ff7b7b", "A": "#f2a94c", "B": GOLD, "C": "#9fd3ff", "D": DIM}
        comps_of = {}
        for c in self.data.get("comps", []):
            short = c["nome"].split(" ")[0]
            for t in c.get("niveis", {}).values():
                for n in t:
                    comps_of.setdefault(clean(n), [])
                    if short not in comps_of[clean(n)]:
                        comps_of[clean(n)].append(short)
        for cost in sorted(early, key=int):
            opened = cost in self.open_cost
            head = tk.Label(self.body, text=("▼ " if opened else "▶ ") + f"Custo {cost}  ({len(early[cost])} unidades)",
                            bg=BG2, fg=FG if opened else SOFT, font=(FONT, 8, "bold"), anchor="w",
                            padx=6, pady=2, cursor="hand2")
            head.pack(fill="x", pady=(2, 0))
            head.bind("<Button-1>", lambda e, c=cost: self._toggle_cost(c))
            if not opened:
                continue
            for u in early[cost]:
                row = tk.Frame(self.body, bg=BG)
                row.pack(fill="x", pady=(2, 0))
                img = self.icon("campeoes", u["nome"], 20)
                if img:
                    tk.Label(row, image=img, bg=BG).pack(side="left", padx=(4, 4))
                tk.Label(row, text=u.get("tier", "?"), bg=tier_colors.get(u.get("tier"), DIM), fg=BG,
                         font=(FONT, 7, "bold"), width=2).pack(side="left", padx=(0, 4))
                tk.Label(row, text=self.pt(u["nome"]), bg=BG, fg=FG, font=(FONT, 8, "bold")).pack(side="left")
                tk.Label(row, text=f"média {u['media']:.2f} · top 4 {u['top4']:.0f}%", bg=BG, fg=DIM,
                         font=(FONT, 7)).pack(side="right")
                traits = ", ".join(self.traits_of(u["nome"]))
                extra = traits
                if comps_of.get(u["nome"]):
                    extra += "   →  " + ", ".join(comps_of[u["nome"]])
                tk.Label(self.body, text=extra, bg=BG, fg=SOFT, font=(FONT, 7), anchor="w",
                         justify="left", wraplength=WIDTH - 60).pack(fill="x", padx=(32, 0))
                if u.get("nota"):
                    tk.Label(self.body, text=u["nota"], bg=BG, fg=ACC, font=(FONT, 7), anchor="w",
                             justify="left", wraplength=WIDTH - 60).pack(fill="x", padx=(32, 0))
            if self.data.get("early_info"):
                self.label(self.data["early_info"], fg=DIM, size=7, pady=(3, 0))

    def _toggle_cost(self, c):
        if c in self.open_cost:
            self.open_cost = set()
        else:
            self.open_cost = {c}
            self.show_help = False  # fecha o resto pra janela não ficar alta demais
            self.open_boards = False
        self.render()

    def _bump(self, comp, d):
        self.show_help = False
        q = max(0, min(9, self.have_comps.get(comp, 0) + d))
        if q:
            self.have_comps[comp] = q
        else:
            self.have_comps.pop(comp, None)
        self.render()

    def _bump_item(self, it, d):
        self.show_help = False
        q = max(0, min(9, self.have_items.get(it, 0) + d))
        if q:
            self.have_items[it] = q
        else:
            self.have_items.pop(it, None)
        self.render()

    def _toggle_unit(self, u):
        self.show_help = False
        self.have_units.symmetric_difference_update({u})
        self.render()

    # ---- aba Economia ----
    # ---- aba Aprimoramentos ----
    def render_aprim(self):
        ap = self.data.get("aprimoramentos", {})
        tiers = ap.get("tiers", {})
        if not tiers:
            self.label("Sem dados de aprimoramentos.", fg=DIM)
            return
        if not hasattr(self, "aug_rar"):
            self.aug_rar = "Ouro"
            self.aug_open = {"S"}
        self.label("Aprimoramentos: do melhor pro pior", fg=ACC, size=11, bold=True)
        self.label("Escolha a raridade. Passe o mouse no aprimoramento pra ver o que ele faz.", fg=DIM, size=7)
        rcol = {"Prata": "#c9d1e0", "Ouro": GOLD, "Prismático": "#e08cff"}
        bar = tk.Frame(self.body, bg=BG)
        bar.pack(fill="x", pady=(4, 4))
        for r in ("Prata", "Ouro", "Prismático"):
            sel = r == self.aug_rar
            b = tk.Label(bar, text=r, bg=rcol[r] if sel else BG2, fg=BG if sel else rcol[r],
                         font=(FONT, 8, "bold"), padx=6, pady=3, cursor="hand2")
            b.pack(side="left", expand=True, fill="x", padx=1)
            b.bind("<Button-1>", lambda e, x=r: self._set_aug_rar(x))
        rec = set()
        c = self.comp()
        if c:
            for v in (c.get("augments") or {}).values():
                rec |= set(v)
        if rec:
            short = c.get("curto") or c.get("nome", "").split(" ")[0]
            self.label(f"★ = recomendado pra comp {short} (troque a comp na aba Comp)", fg=GREEN, size=7)
        tcol = {"S": "#ff6b6b", "A": "#ffa94d", "B": "#ffd43b", "C": "#8ce99a", "D": "#868e96", "?": "#5c6370"}
        tdesc = {"S": "pegue quase sempre", "A": "muito bom", "B": "ok / situacional",
                 "C": "fraco, só se encaixar", "D": "evite", "?": "sem nota nos sites ainda"}
        desc = ap.get("desc", {})
        for t in ("S", "A", "B", "C", "D", "?"):
            lst = tiers.get(self.aug_rar, {}).get(t, [])
            if not lst:
                continue
            opened = t in self.aug_open
            h = tk.Frame(self.body, bg=BG2, cursor="hand2")
            h.pack(fill="x", pady=(4, 0))
            l1 = tk.Label(h, text=f" {t} ", bg=tcol[t], fg=BG, font=(FONT, 9, "bold"))
            l1.pack(side="left")
            l2 = tk.Label(h, text=("▼ " if opened else "▶ ") + f"{tdesc[t]}  ({len(lst)})", bg=BG2, fg=FG,
                          font=(FONT, 8, "bold"), anchor="w", padx=6)
            l2.pack(side="left", fill="x", expand=True)
            for w in (h, l1, l2):
                w.bind("<Button-1>", lambda e, x=t: self._toggle_aug_tier(x))
            if not opened:
                continue
            outer = tk.Frame(self.body, bg=BG)
            outer.pack(fill="x", pady=(2, 0))
            cv = tk.Canvas(outer, bg=BG, highlightthickness=0, width=WIDTH - 34)
            g = tk.Frame(cv, bg=BG)
            cv.create_window((0, 0), window=g, anchor="nw", width=WIDTH - 34)
            g.columnconfigure(0, weight=1, uniform="a")
            g.columnconfigure(1, weight=1, uniform="a")
            for i, name in enumerate(sorted(lst, key=lambda n: (n not in rec, n.lower()))):
                star = name in rec
                img = self.icon("aprim", name, 20)
                txt = ("★ " if star else "") + name
                w = tk.Label(g, text=txt, image=img, compound="left", bg=BG2,
                             fg=GREEN if star else FG, font=(FONT, 7, "bold" if star else "normal"),
                             anchor="w", padx=3, wraplength=140, justify="left") if img else \
                    tk.Label(g, text=txt, bg=BG2, fg=GREEN if star else FG, font=(FONT, 7), anchor="w",
                             padx=3, pady=3, wraplength=160, justify="left")
                w.grid(row=i // 2, column=i % 2, sticky="we", padx=1, pady=1)
                self.aug_tip(w, name)
            g.update_idletasks()
            full = g.winfo_reqheight()
            maxh = 420
            cv.configure(height=min(full, maxh), scrollregion=(0, 0, WIDTH - 34, full))
            cv.pack(side="left", fill="x", expand=True)
            if full > maxh:
                sb = tk.Scrollbar(outer, orient="vertical", command=cv.yview, width=10)
                sb.pack(side="right", fill="y")
                cv.configure(yscrollcommand=sb.set)
                def wheel(e, c=cv):
                    c.yview_scroll(-1 if (getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4) else 1, "units")
                for wdg in [cv, g] + list(g.winfo_children()):
                    wdg.bind("<MouseWheel>", wheel, add="+")
                    wdg.bind("<Button-4>", wheel, add="+")
                    wdg.bind("<Button-5>", wheel, add="+")
        self.label(ap.get("fonte", ""), fg=DIM, size=7, pady=(6, 0))

    AUG_RCOL = {"Prata": "#c9d1e0", "Ouro": GOLD, "Prismático": "#e08cff"}
    AUG_TCOL = {"S": "#ff6b6b", "A": "#ffa94d", "B": "#ffd43b", "C": "#8ce99a", "D": "#868e96", "?": "#5c6370"}

    def aug_info(self, name):
        """(raridade, tier) do aprimoramento pelo ranking; (None, None) se não achar."""
        for r, ts in self.data.get("aprimoramentos", {}).get("tiers", {}).items():
            for t, lst in ts.items():
                if name in lst:
                    return r, t
        return None, None

    def aug_tip(self, widget, name):
        r, t = self.aug_info(name)
        desc = self.data.get("aprimoramentos", {}).get("desc", {}).get(name, "")
        extra = f"{r} · tier {t}" if r else ""
        self.tip_text(widget, name, (desc + ("\n\n" + extra if extra else "")).strip() or extra, "aprim")

    def render_aug_list(self, groups):
        """Aprimoramentos da comp separados por raridade (cor) e ordenados por tier, com descrição no mouse."""
        names = []
        for g in groups:
            for n in g:
                if n not in names:
                    names.append(n)
        order = {"S": 0, "A": 1, "B": 2, "C": 3, "D": 4, "?": 5, None: 6}
        by_r = {}
        for n in names:
            r, t = self.aug_info(n)
            by_r.setdefault(r or "Outros", []).append((order[t], n, t))
        leg = tk.Frame(self.body, bg=BG)
        leg.pack(fill="x")
        for r in ("Prata", "Ouro", "Prismático"):
            if by_r.get(r):
                tk.Label(leg, text="■ " + r, bg=BG, fg=self.AUG_RCOL[r], font=(FONT, 7, "bold")).pack(side="left", padx=(0, 8))
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", pady=(2, 0))
        i = 0
        for r in ("Prata", "Ouro", "Prismático", "Outros"):
            for _, n, t in sorted(by_r.get(r, [])):
                cell = tk.Frame(row, bg=BG2, cursor="question_arrow")
                cell.grid(row=i // 2, column=i % 2, sticky="we", padx=1, pady=1)
                i += 1
                parts = []
                if t:
                    parts.append(tk.Label(cell, text=f" {t} ", bg=self.AUG_TCOL[t], fg=BG, font=(FONT, 7, "bold")))
                img = self.icon("aprim", n, 20)
                parts.append(tk.Label(cell, text=n, image=img, compound="left", bg=BG2,
                                      fg=self.AUG_RCOL.get(r, FG), font=(FONT, 7, "bold"), anchor="w",
                                      padx=3, wraplength=125, justify="left") if img else
                             tk.Label(cell, text=n, bg=BG2, fg=self.AUG_RCOL.get(r, FG), font=(FONT, 7, "bold"),
                                      anchor="w", padx=3, pady=3, wraplength=145, justify="left"))
                for w in parts:
                    w.pack(side="left", fill="y")
                for w in [cell] + parts:
                    self.aug_tip(w, n)
        row.columnconfigure(0, weight=1, uniform="ag")
        row.columnconfigure(1, weight=1, uniform="ag")
        self.label("Passe o mouse pra ver o que cada um faz. Letra = tier (S melhor).", fg=DIM, size=7, pady=(2, 0))

    def _toggle_comp_aug(self):
        self.open_comp_aug = not self.open_comp_aug
        self.render()

    def _set_aug_rar(self, r):
        self.aug_rar = r
        self.render()

    def _toggle_aug_tier(self, t):
        self.aug_open = set() if t in self.aug_open else {t}
        self.render()

    def render_eco(self):
        self.label("Economia", fg=ACC, size=11, bold=True)
        c = self.comp()
        if c and c.get("economia"):
            self.section(f"PLANO DA COMP ATUAL ({c.get('nome', '').split('  [')[0]})")
            self.label(c["economia"], fg=SOFT, size=8)
        dicas = self.data.get("dicas_itens_gerais", [])
        if dicas:
            self.section("ITENS PRA FICAR NO TOP 4")
            for r_ in dicas:
                self.rich("•  " + r_, fg=SOFT, size=8)
        regras = self.data.get("economia_geral", [])
        if regras:
            self.section("REGRAS GERAIS")
            for r_ in regras:
                self.label("•  " + r_, fg=SOFT, size=8)
        if self.data.get("atualizado"):
            self.label(self.data["atualizado"], fg=DIM, size=7, pady=(8, 0))

    # ---------- teclas globais ----------
    def poll_keys(self):
        for vk in self.key_prev:
            down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
            if down and not self.key_prev[vk]:
                self.on_key(vk)
            self.key_prev[vk] = down
        self.root.after(50, self.poll_keys)

    def on_key(self, vk):
        if vk == KEY_TOGGLE:
            if self.visible:
                self.root.withdraw()
            else:
                self.root.deiconify()
                self.root.attributes("-topmost", True)
                self.root.lift()
            self.visible = not self.visible
        elif vk == KEY_NEXT and self.data.get("comps"):
            self.comp_idx = (self.comp_idx + 1) % len(self.data["comps"])
            self.render()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    Overlay().run()
