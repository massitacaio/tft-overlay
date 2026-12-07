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
import tkinter as tk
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
WIDTH = 360

TABS = (("qual", "Qual comp?"), ("comp", "Comp"), ("niveis", "Níveis"),
        ("posicao", "Posição"), ("itens", "Itens"), ("eco", "Eco"))

IS_WIN = sys.platform.startswith("win")
if IS_WIN:
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    user32 = ctypes.windll.user32


def clean(name):
    return re.sub(r"\s*\(.*\)", "", name).strip()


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
        self.sel_comp = None
        self.key_prev = {KEY_TOGGLE: False, KEY_NEXT: False}
        self.error = None
        self._img = {}
        self._icon_pack = None
        self.update_msg = None
        self._update_ready = False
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

    def check_update(self):
        """Baixa os arquivos novos se a versão no GitHub for maior que a local."""
        try:
            with urllib.request.urlopen(UPDATE_URL + "versao.json", timeout=15) as r:
                remote = json.loads(r.read().decode("utf-8"))
            if int(remote.get("versao", 0)) <= self.local_version():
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
            v = remote.get("versao")
            if code_changed:
                self.update_msg = f"Atualizado pra versão {v}! Feche e abra o overlay de novo."
            else:
                self.update_msg = f"Dados atualizados (versão {v})."
            self._update_ready = True
        except Exception:
            pass  # sem internet ou GitHub fora: segue com a versão local

    def _poll_update(self):
        if self._update_ready:
            self._update_ready = False
            self._after_update()
        self.root.after(500, self._poll_update)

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
        sub = {("campeoes", 28): "c28", ("campeoes", 20): "c20", ("itens", 20): "i20"}[(kind, size)]
        f = self.data.get("icones", {}).get(kind, {}).get(clean(name))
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

    def chip(self, parent, text, kind, name, size, width_chars, width_px, **kw):
        img = self.icon(kind, name, size)
        if img:
            return tk.Label(parent, text=text, image=img, compound="left", width=width_px, **kw)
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

    def traits_of(self, name):
        return self.data.get("tracos", {}).get(clean(name), [])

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

        rel = tk.Label(h, text="⟳", bg=BG2, fg=DIM, font=(FONT, 11), padx=3, cursor="hand2")
        rel.pack(side="right")
        rel.bind("<Button-1>", lambda e: (self.reload(), self.render()))

        self.tab_btns = {}
        for key, label in TABS:
            b = tk.Label(h, text=label, bg=BG2, fg=DIM, font=(FONT, 8, "bold"),
                         padx=5, pady=4, cursor="hand2")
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

    def render_traits(self, team):
        for t, n, bps, active in self.active_traits(team):
            if len(bps) == 1 and bps[0] == 1 and n == 1:
                txt = f"✔ {t}  (única)"
            else:
                reached = max([b for b in bps if b <= n], default=0)
                nxt = next((b for b in bps if b > n), None)
                txt = f"{t}  {n}  ({'/'.join(map(str, bps))})"
                if not active:
                    txt += f"  — falta {bps[0] - n}"
                elif nxt:
                    txt += f"  — próximo: {nxt}"
                if active and reached:
                    txt = "✔ " + txt
            self.label(txt, fg=GOLD if active else DIM, size=8)

    def render(self):
        for w in self.body.winfo_children():
            w.destroy()
        for k, b in self.tab_btns.items():
            b.configure(fg=ACC if k == self.tab else DIM)
        if self.update_msg:
            self.label("⬆ " + self.update_msg, fg=GREEN, size=8, bold=True, pady=(0, 4))
        if self.error:
            self.label(self.error, fg=RED)
        else:
            c = self.comp()
            if self.tab in ("comp", "niveis", "posicao") and c:
                self.label(c.get("nome", "Comp"), fg=ACC, size=11, bold=True)
            {"comp": self.render_comp, "niveis": self.render_levels,
             "posicao": self.render_board, "itens": self.render_items,
             "eco": self.render_eco, "qual": self.render_qual}[self.tab]()
            if self.tab in ("comp", "niveis", "posicao"):
                n = len(self.data.get("comps", []))
                self.label(f"F9: próxima comp ({self.comp_idx + 1}/{n})    F8: esconder",
                           fg=DIM, size=7, pady=(8, 0))
        self.root.update_idletasks()
        self.root.geometry(f"{WIDTH}x{self.root.winfo_reqheight()}")

    # ---- aba Comp ----
    def render_comp(self):
        c = self.comp()
        if not c:
            self.label("Nenhuma comp no comps.json.", fg=DIM)
            return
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
                    tk.Label(line, image=im, bg=BG).pack(side="right", padx=1)
            if itens:
                tk.Label(self.body, text=" · ".join(itens), bg=BG, fg=DIM, font=(FONT, 7),
                         anchor="w", justify="left", wraplength=WIDTH - 60).pack(fill="x", padx=(34, 0))
        if top:
            self.section(f"SINERGIAS DO TIME FINAL (nível {top})")
            self.render_traits(niveis[top])
        augs = c.get("augments")
        if augs:
            self.section("APRIMORAMENTOS")
            colors = {"Prata": "#c8ccd6", "Ouro": GOLD, "Prismático": "#e9a8ff"}
            for rarity, names in (augs.items() if isinstance(augs, dict) else [("", augs)]):
                if names:
                    self.label((f"{rarity}:  " if rarity else "") + ", ".join(names),
                               fg=colors.get(rarity, FG), size=8)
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
            self.label(txt_lv, fg=FG, size=8)

        self.section("SINERGIAS ATIVAS")
        self.render_traits(team)

        if plano.get("prioridade"):
            self.section("PRIORIDADE DE ITENS")
            self.label(plano["prioridade"], fg=SOFT, size=8)
        if plano.get("componentes"):
            self.label("Carrossel (ordem): " + "  >  ".join(plano["componentes"]),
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
        r = 25
        w = math.sqrt(3) * r
        cw = int(w * 7 + w / 2 + 6)
        ch_ = int(r * 2 + 1.5 * r * 3 + 6)
        cv = tk.Canvas(self.body, width=cw, height=ch_, bg=BG, highlightthickness=0)
        cv.pack(pady=2)
        occupied = {(p[0], p[1]): p[2] for p in pos}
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
                cv.create_polygon(pts, fill=fill, outline=outline, width=2 if is_carry else 1)
                if name:
                    short = {"Twisted Fate": "TF", "Renata Glasc": "Renata",
                             "Dr. Mundo": "Mundo"}.get(name, self.pt(name))[:7]
                    img = self.icon("campeoes", name, 28)
                    if img:
                        cv.create_image(cx, cy - 5, image=img)
                        cv.create_text(cx, cy + 15, text=short, fill=GOLD if is_carry else FG,
                                       font=(FONT, 6, "bold"))
                    else:
                        cv.create_text(cx, cy, text=short, fill=GOLD if is_carry else FG,
                                       font=(FONT, 7, "bold"))
        self.label("▼ FUNDO          Dourado = carry", fg=DIM, size=7)

        conf = self.data.get("confrontos", {}).get(self.matchup, {})
        if conf.get("contra"):
            self.label("Contra: " + conf["contra"], fg=ACC, size=8, pady=(6, 2))
        for tip in conf.get("dicas", []):
            self.label("•  " + tip, fg=SOFT, size=8)
        if c.get("dica_posicao"):
            self.label("Nessa comp: " + c["dica_posicao"], fg=GOLD, size=8, pady=(4, 0))

    # ---- aba Itens ----
    def render_items(self):
        comps_ = self.data.get("componentes", [])
        receitas = self.data.get("receitas", [])
        grid = tk.Frame(self.body, bg=BG)
        grid.pack(fill="x", pady=(6, 6))
        for i, comp in enumerate(comps_):
            sel = comp == self.sel_comp
            b = self.chip(grid, " " + comp, "itens", comp, 20, 14, 100,
                          bg=ACC if sel else BG2, fg=BG if sel else FG, anchor="w",
                          font=(FONT, 8, "bold"), padx=4, pady=2, cursor="hand2")
            b.grid(row=i // 3, column=i % 3, padx=2, pady=2, sticky="ew")
            b.bind("<Button-1>", lambda e, c=comp: self.pick_component(c))
        if not self.sel_comp:
            self.label("Clique num componente pra ver o que ele forma.", fg=DIM, size=8)
            return
        for a, b, res in receitas:
            if self.sel_comp in (a, b):
                other = b if a == self.sel_comp else a
                line = tk.Frame(self.body, bg=BG)
                line.pack(fill="x", pady=1)
                for txt, nm, fg in (("+", other, SOFT), ("→", res, FG)):
                    tk.Label(line, text=txt, bg=BG, fg=DIM, font=(FONT, 9)).pack(side="left", padx=(0, 3))
                    img = self.icon("itens", nm, 20)
                    if img:
                        tk.Label(line, image=img, bg=BG).pack(side="left", padx=(0, 3))
                    tk.Label(line, text=nm, bg=BG, fg=fg, font=(FONT, 8, "bold" if fg == FG else "normal")
                             ).pack(side="left", padx=(0, 6))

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
                elif comp_name == "Espátula":
                    item_pts += qty
            unit_pts = sum(2 if u in final else 1 for u in self.have_units if u in pool)
            score = item_pts + unit_pts * 3
            buy = sorted([u for u in pool if u not in self.have_units],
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
                "COMO: marque os componentes que você tem (inclusive os que já viraram item) e as "
                "unidades do banco e do tabuleiro, de preferência as 2★ e os pares.",
                "RESULTADO: vá na comp em 1º. Se as duas primeiras estiverem perto, siga a que mais "
                "aparece na sua loja. Se outro jogador estiver pegando as mesmas peças, vá na 2ª.",
                "DEPOIS: clique na comp pra abrir o passo a passo dela na aba Níveis.",
            ):
                self.label("•  " + t, fg=SOFT, size=7)
        else:
            self.label("Marque componentes (botão direito tira) e unidades do banco/tabuleiro.",
                       fg=DIM, size=7)

        self.section("SEUS COMPONENTES")
        grid = tk.Frame(self.body, bg=BG)
        grid.pack(fill="x")
        for i, comp in enumerate(self.data.get("componentes", [])):
            qty = self.have_comps.get(comp, 0)
            b = self.chip(grid, (f" {comp} ×{qty}" if qty else " " + comp), "itens", comp, 20, 15, 100,
                          bg=ACC if qty else BG2, fg=BG if qty else FG, anchor="w",
                          font=(FONT, 7, "bold"), padx=2, pady=1, cursor="hand2")
            b.grid(row=i // 3, column=i % 3, padx=1, pady=1, sticky="ew")
            b.bind("<Button-1>", lambda e, c=comp: self._bump(c, 1))
            b.bind("<Button-3>", lambda e, c=comp: self._bump(c, -1))

        self.section("SUAS UNIDADES")
        units = sorted({clean(n) for c in self.data.get("comps", [])
                        for t in c.get("niveis", {}).values() for n in t}, key=self.pt)
        ug = tk.Frame(self.body, bg=BG)
        ug.pack(fill="x")
        for i, u in enumerate(units):
            on = u in self.have_units
            short = {"Twisted Fate": "TF", "Renata Glasc": "Renata"}.get(u, self.pt(u))
            b = self.chip(ug, short[:8], "campeoes", u, 20, 8, 58, anchor="w",
                          bg=GOLD if on else BG2, fg=BG if on else SOFT,
                          font=(FONT, 7, "bold" if on else "normal"), pady=0, cursor="hand2")
            b.grid(row=i // 5, column=i % 5, padx=1, pady=1, sticky="ew")
            b.bind("<Button-1>", lambda e, x=u: self._toggle_unit(x))

        clr = tk.Label(self.body, text="Limpar tudo", bg=BG2, fg=DIM, font=(FONT, 7),
                       pady=2, cursor="hand2")
        clr.pack(fill="x", pady=(4, 0))
        clr.bind("<Button-1>", lambda e: (self.have_comps.clear(), self.have_units.clear(), self.render()))

        if not self.have_comps and not self.have_units:
            self.label("Marque o que você tem pra ver a sugestão.", fg=DIM, size=8, pady=(6, 0))
            return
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
        plano = c.get("itens_plano", {})
        if plano.get("componentes"):
            self.label("Próximos componentes: " + "  >  ".join(plano["componentes"][:3]),
                       fg=ACC, size=8)
        if len(res) > 1 and res[1][0] >= 0.85 * best[0] and best[0] > 0:
            self.label("As duas primeiras estão perto: siga a que estiver vindo mais na loja.",
                       fg=DIM, size=7, pady=(3, 0))
        self.label("Clique numa comp pra abrir o passo a passo dela.", fg=DIM, size=7, pady=(3, 0))

    def _bump(self, comp, d):
        q = max(0, min(9, self.have_comps.get(comp, 0) + d))
        if q:
            self.have_comps[comp] = q
        else:
            self.have_comps.pop(comp, None)
        self.render()

    def _toggle_unit(self, u):
        self.have_units.symmetric_difference_update({u})
        self.render()

    # ---- aba Economia ----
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
                self.label("•  " + r_, fg=SOFT, size=8)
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
