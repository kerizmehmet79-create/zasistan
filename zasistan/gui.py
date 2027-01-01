# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Zasistan GUI v4 — Cam tasarımı arayüzü (tam sürüm).

- Üst-ortada morphing cam hap; ORB'U BASILI TUT = konuş (bırak = gönder), kısa tık = panel, sürükle = taşı
- Panel: Canvas sohbet balonları, cam butonlar (biraz opak), kayan segment kontrolü, onay kartı (ilerleme çizgisiyle)
- Alt köşelerde duruma tepki veren mavi ışıma; "hareketleri azalt" ve ışıma anahtarları
- Canlı transkript: dinlerken hap alt satırında kısmi metin
- Tkinter + Canvas; zaman tabanlı tween (easeOutCubic), ön-render orb/gölge dokuları
"""
import math
import queue
import threading
import time

import tkinter as tk
from tkinter import font as tkfont

from . import brain, config, ear, mouth, tools

# Cam paleti (Zlauncher theme.py ile aynı eksen)
BG = "#071324"
PILL_FILL = "#0E2240"; PILL_EDGE = "#2A4A6E"
PANEL_FILL = "#0E2240"; PANEL_EDGE = "#2A4A6E"
ACCENT = "#0A84FF"; ACCENT_HI = "#63B3FF"; ACCENT_DK = "#0060DF"
TEXT = "#F4F8FF"; TEXT2 = "#CADCF3"; MUTED = "#98B2D4"; FAINT = "#6684A8"
WARN = "#FFB340"
CHROMA = "#000000"  # siyah colorkey: tutmazsa cerceve golge gibi durur
GLASS_BTN = "#1C416E"; GLASS_BTN_HI = "#2A5A94"; GLASS_GHOST = "#16345C"

WIN_W = 424
COLLAPSED_H = 76
EXPANDED_H = 512
PANEL_TOP = 74
CHAT_TOP = PANEL_TOP + 16
EMPTY_H = 408
CHAT_H = 228
TALK_Y = CHAT_TOP + CHAT_H + 22
SEG_Y = TALK_Y + 60


def _lerp(a, b, t):
    return a + (b - a) * t


def _ease_out_cubic(x):
    return 1 - (1 - x) ** 3


def _hex2rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _blend(h1, h2, t):
    a, b = _hex2rgb(h1), _hex2rgb(h2)
    return "#%02X%02X%02X" % tuple(round(_lerp(a[i], b[i], t)) for i in range(3))


WAVE_COLORS = [_blend(ACCENT, ACCENT_HI, 1 - abs(i - 10) / 10) for i in range(21)]


def _rounded(c, x1, y1, x2, y2, r, **kw):
    """Gerçek yay noktalarıyla yuvarlatılmış dikdörtgen (tek gövde, dikişsiz)."""
    kw.pop("tags", None)
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = []
    for cx, cy, a1, a2 in ((x1 + r, y1 + r, 180, 270), (x2 - r, y1 + r, 270, 360),
                           (x2 - r, y2 - r, 0, 90), (x1 + r, y2 - r, 90, 180)):
        for a in range(a1, a2 + 1, 10):
            rad = math.radians(a)
            pts.extend((cx + r * math.cos(rad), cy + r * math.sin(rad)))
    return c.create_polygon(pts, smooth=False, tags="draw", **kw)


def _stadium(c, x1, y1, x2, y2, **kw):
    """Tam yuvarlak uçlu hap şekli — tek gövde (uçlarda daire görünmez)."""
    return _rounded(c, x1, y1, x2, y2, (y2 - y1) / 2, **kw)


def _glow_image(path, w=440, h=280, flip=False):
    from PIL import Image, ImageDraw, ImageFilter
    glow = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(glow)
    d.ellipse([-w * 0.45, h * 0.35, w * 0.75, h * 1.55], fill=(8, 80, 200))
    d.ellipse([-w * 0.2, h * 0.55, w * 0.5, h * 1.35], fill=(20, 120, 250))
    d.ellipse([0, h * 0.8, w * 0.3, h * 1.25], fill=(90, 170, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(36))
    img = Image.new("RGB", (w, h), (0, 0, 0))
    img = Image.blend(img, glow, 0.85)
    if flip:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    img.save(path)
    return path


_ORB_CACHE = {}

def _orb_images():
    """Cam orb dokuları: önce assets/art/orb.png (1234 sunucusundan üretildi), yoksa prosedürel."""
    if _ORB_CACHE:
        return _ORB_CACHE
    try:
        from pathlib import Path as _P
        _f = _P(__file__).resolve().parent.parent / "assets" / "art" / "orb.png"
        if _f.exists():
            from PIL import Image, ImageEnhance, ImageTk
            base = Image.open(_f).convert("RGBA")
            variants = {
                "idle": base,
                "listening": ImageEnhance.Brightness(base).enhance(1.18),
                "thinking": ImageEnhance.Brightness(base).enhance(0.62),
                "speaking": ImageEnhance.Brightness(base).enhance(1.1),
            }
            for name, im in variants.items():
                _ORB_CACHE[name] = {sz: ImageTk.PhotoImage(im.resize((sz, sz), Image.LANCZOS)) for sz in (24, 26, 28, 30, 32, 34, 36, 40, 48)}
            return _ORB_CACHE
    except Exception:
        pass
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageTk
        S = 96
        img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        px = img.load()
        stops = [(0.0, (99, 179, 255)), (0.45, (40, 140, 255)), (0.75, (10, 110, 240)), (1.0, (8, 60, 150))]
        for y in range(S):
            for x in range(S):
                dx, dy = (x - S / 2) / (S / 2), (y - S / 2) / (S / 2)
                d = math.sqrt(dx * dx + dy * dy)
                if d > 1.0:
                    continue
                col = stops[-1][1]
                for i in range(len(stops) - 1):
                    a, b = stops[i], stops[i + 1]
                    if a[0] <= d <= b[0]:
                        t = (d - a[0]) / max(1e-6, b[0] - a[0])
                        col = tuple(round(a[1][k] + (b[1][k] - a[1][k]) * t) for k in range(3))
                        break
                alpha = 255 if d < 0.92 else max(0, int(255 * (1 - (d - 0.92) / 0.08)))
                px[x, y] = col + (alpha,)
        hl = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ImageDraw.Draw(hl).ellipse([S * 0.18, S * 0.08, S * 0.52, S * 0.42], fill=(255, 255, 255, 110))
        hl = hl.filter(ImageFilter.GaussianBlur(7))
        mask = Image.new("L", (S, S), 0)
        ImageDraw.Draw(mask).ellipse([1, 1, S - 2, S - 2], fill=255)
        img = Image.composite(Image.alpha_composite(img, hl), img, mask)
        variants = {
            "idle": img,
            "listening": ImageEnhance.Brightness(img).enhance(1.18),
            "thinking": ImageEnhance.Brightness(img).enhance(0.62),
            "speaking": ImageEnhance.Brightness(img).enhance(1.1),
        }
        for name, im in variants.items():
            _ORB_CACHE[name] = {sz: ImageTk.PhotoImage(im.resize((sz, sz), Image.LANCZOS)) for sz in (24, 26, 28, 30, 32, 34, 36, 40, 48)}
    except Exception:
        pass
    return _ORB_CACHE


_SHADOW_CACHE = {}

def _shadow_image(w, h, r=30):
    key = (int(w // 4 * 4), int(h // 4 * 4), r)
    if key in _SHADOW_CACHE:
        return _SHADOW_CACHE[key]
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageTk
        W, H = key[0] + 24, key[1] + 24
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle([12, 12, W - 12, H - 12], radius=r, fill=(0, 0, 0, 92))
        im = im.filter(ImageFilter.GaussianBlur(8))
        _SHADOW_CACHE[key] = ImageTk.PhotoImage(im)
    except Exception:
        _SHADOW_CACHE[key] = None
    return _SHADOW_CACHE[key]


_PANEL_IMG = None


def _panel_glass_image():
    global _PANEL_IMG
    if _PANEL_IMG is not None:
        return _PANEL_IMG
    try:
        from pathlib import Path as _P
        from PIL import ImageTk
        f = _P(__file__).resolve().parent.parent / "assets" / "art" / "panel_glass.png"
        if f.exists():
            _PANEL_IMG = ImageTk.PhotoImage(file=str(f))
            return _PANEL_IMG
    except Exception:
        pass
    _PANEL_IMG = False
    return None


class _GlassButton(tk.Canvas):
    """Ana menüdeki gibi cam hap buton (ayarlar paneli için)."""

    def __init__(self, parent, text, width=120, height=34, command=None, active=False, primary=False):
        super().__init__(parent, width=width, height=height, bg=PANEL_FILL, highlightthickness=0)
        self._text = text
        self._cmd = command
        self._active = active
        self._primary = primary
        self._bhover = False
        self._pressed = False
        self._bw, self._bh = width, height
        self.bind("<Enter>", lambda e: (setattr(self, "_hover", True), self._redraw()))
        self.bind("<Leave>", lambda e: (setattr(self, "_hover", False), setattr(self, "_pressed", False), self._redraw()))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self.config(cursor="hand2")
        self._redraw()

    def set_active(self, v):
        self._active = bool(v)
        self._redraw()

    def _press(self, e):
        self._pressed = True
        self._redraw()

    def _release(self, e):
        was = self._pressed
        self._pressed = False
        self._redraw()
        if was and 0 <= e.x < self._bw and 0 <= e.y < self._bh and self._cmd:
            self._cmd()

    def _redraw(self):
        self.delete("all")
        if self._primary or self._active:
            fill = ACCENT_DK if self._pressed else (_blend(ACCENT, "#1F8FFF", 0.18) if self._bhover else ACCENT)
            fg = "white"
        else:
            fill = "#12283F" if self._pressed else (GLASS_BTN_HI if self._bhover else GLASS_BTN)
            fg = TEXT2
        dy = 1 if self._pressed else 0
        _stadium(self, 1, 1 + dy, self._bw - 1, self._bh - 1 + dy, fill=fill, outline="#2A4A6E" if not (self._active or self._primary) else "")
        self.create_line(self._bw * 0.22, 3 + dy, self._bw * 0.78, 3 + dy, fill=ACCENT_HI if (self._active or self._primary) else "#3A639C", width=1)
        self.create_text(self._bw / 2, self._bh / 2 + dy, text=self._text, fill=fg,
                         font=("Segoe UI Semibold", 12 if self._primary else 11))


class ZasistanUI:
    def __init__(self):
        self.q: queue.Queue = queue.Queue()
        self.stop_event = threading.Event()
        self.talk_event = threading.Event()
        self.confirm_event = threading.Event()
        self.confirm_answer = "n"
        self.mode = config.DEFAULT_MODE if config.DEFAULT_MODE in ("dry", "approve", "live") else "approve"
        self.state = "idle"
        self.level = 0.0
        self.partial = ""
        self.phase = 0.0
        self.expanded = False
        self.glow_on = bool(config.SETTINGS.get("glow", True))
        self.reduced = bool(config.SETTINGS.get("reduced_motion", False))
        self._settings_open = False
        self.msgs: list[tuple[str, str]] = []
        self._chat_scroll = 0.0
        self._tw = {}
        self._seg_off = ["dry", "approve", "live"].index(self.mode) * 65.33
        self._h = float(COLLAPSED_H)
        self._pill_w = 248.0
        self._seg_x = 26.0
        self._orb_scale = 1.0
        self._orb_pressed = False
        self._ripple_t0 = 0.0
        self._glow_a = [0.08, 0.08]
        self._confirm_t0 = 0.0
        self._confirm_prompt = ""
        self._press = None
        self._pressed_zone = None
        self._hover_zone = None
        self._zones: list[tuple[str, float, float, float, float]] = []
        self._partial_busy = False

        self.root = tk.Tk()
        self.root.title("Zasistan")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-transparentcolor", CHROMA)
        except tk.TclError:
            pass
        self.root.configure(bg=CHROMA)
        try:
            self._f11 = tkfont.Font(family="Segoe UI", size=11)
            self._f13 = tkfont.Font(family="Segoe UI", size=13)
        except Exception:
            self._f11 = None
            self._f13 = None
        sw = self.root.winfo_screenwidth()
        self._win_x = (sw - WIN_W) // 2
        self._win_y = 14
        self.root.geometry(f"{WIN_W}x{COLLAPSED_H}+{self._win_x}+{self._win_y}")
        self.canvas = tk.Canvas(self.root, width=WIN_W, height=EXPANDED_H, bg=CHROMA, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.root.bind("<Escape>", lambda e: self._stop_speaking())
        self.root.bind("<Return>", lambda e: self._answer_confirm("evet") if self.state == "confirm" else None)

        self._build_settings()
        self._build_glow(sw)
        self.root.after(300, self._apply_colorkey)
        self.worker = threading.Thread(target=self._worker, daemon=True)
        self.worker.start()
        self.root.after(50, self._tick)
        self.root.after(30, self._poll_events)

    def _apply_colorkey(self):
        """Pencere gorunur olduktan sonra seffaflik anahtarini yeniden uygula
        (bazi baslatma siralarinda magenta cerceve kaliyor; testle dogrulandi)."""
        try:
            self.root.attributes("-transparentcolor", CHROMA)
        except Exception:
            pass
        try:
            import ctypes
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
            ctypes.windll.user32.SetWindowLongW(hwnd, -20, style | 0x80000)
            ctypes.windll.user32.SetLayeredWindowAttributes(hwnd, ctypes.c_uint(0x000000), 255, 0x1)
        except Exception:
            pass

    # ---------------------------------------------------------------- glow
    def _build_glow(self, sw):
        import tempfile
        from pathlib import Path
        from PIL import ImageTk
        sh = self.root.winfo_screenheight()
        base = str(Path(tempfile.gettempdir()) / "zasistan_glow2.png")
        rbase = str(Path(tempfile.gettempdir()) / "zasistan_glow2r.png")
        _glow_image(base); _glow_image(rbase, flip=True)
        self.glows = []
        for path, left in ((base, True), (rbase, False)):
            w = tk.Toplevel(self.root)
            w.overrideredirect(True)
            w.attributes("-topmost", True)
            try:
                w.attributes("-transparentcolor", "black")
            except tk.TclError:
                pass
            img = ImageTk.PhotoImage(file=path)
            lbl = tk.Label(w, image=img, bg="black", borderwidth=0)
            lbl.image = img; lbl.pack()
            x = 0 if left else sw - 440
            w.geometry(f"440x280+{x}+{sh - 280}")
            w.attributes("-alpha", 0.1)
            self.glows.append(w)

    # ---------------------------------------------------------------- tween
    def _tween(self, key, target, dur, cur):
        if self.reduced:
            self._tw.pop(key, None)
            return target
        now = time.time()
        tw = self._tw.get(key)
        if tw is None or tw[4] != target:
            self._tw[key] = (cur, target, now, dur, target)
            return cur
        v0, v1, t0, d, _ = tw
        p = min(1.0, (now - t0) / d) if d > 0 else 1.0
        return _lerp(v0, v1, _ease_out_cubic(p))

    def _target_pill_w(self):
        if self.expanded or self.state == "confirm":
            return float(WIN_W - 24)
        return {"idle": 196.0, "listening": 296.0, "thinking": 244.0,
                "speaking": 296.0, "confirm": 324.0, "error": 260.0}.get(self.state, 260.0)

    # ---------------------------------------------------------------- çizim: hap
    def _draw_pill(self):
        c = self.canvas
        cx = WIN_W / 2
        pw = self._pill_w
        px1, px2 = cx - pw / 2, cx + pw / 2
        ph1, ph2 = 4, 60
        sh = _shadow_image(pw, ph2 - ph1)
        if sh:
            c.create_image(cx, (ph1 + ph2) / 2 + 10, image=sh, tags="draw")
        _rounded(c, px1, ph1, px2, ph2, 28, fill=PILL_FILL, outline="#3A639C" if getattr(self, "_hover_pill", False) else PILL_EDGE, width=1, tags="draw")
        c.create_line(cx - pw * 0.275, ph1 + 2, cx + pw * 0.275, ph1 + 2, fill="#1E3C63", width=1, tags="draw")
        oy = (ph1 + ph2) / 2
        ox = px1 + 28
        pulse = 1.0
        if self.state == "listening":
            pulse = 1.0 + min(self.level, 1.0) * 0.22
        elif self.state == "speaking":
            pulse = 1.0 + 0.08 * math.sin(self.phase * 6.283 * 1.1)
        elif self.state == "thinking":
            pulse = 1.0 + 0.03 * math.sin(self.phase * 6.283 / 2.8)
        pulse *= self._orb_scale
        # ripple (press)
        if self._ripple_t0 and not self.reduced:
            age = time.time() - self._ripple_t0
            for k in range(3):
                la = age - k * 0.04
                if 0 <= la < 0.28:
                    rr = 14 + (la / 0.28) * 12
                    col = _blend(ACCENT_HI, PILL_FILL, min(1.0, la / 0.28 + k * 0.15))
                    c.create_oval(ox - rr, oy - rr, ox + rr, oy + rr, outline=col, width=max(1, 2 - int(la / 0.28 * 2)), tags="draw")
        # orb gorseli / yedek daireler
        drawn = False
        orbs = _orb_images()
        if orbs:
            try:
                var = orbs.get(self.state if self.state in orbs else "idle") or orbs["idle"]
                want = int(round(28 * pulse))
                sz = min(var.keys(), key=lambda k: abs(k - want))
                c.create_image(ox, oy, image=var[sz], tags="draw")
                drawn = True
            except Exception:
                drawn = False
        if not drawn:
            r = 12 * pulse
            for rr, col in ((r + 6, "#0B2A4C"), (r + 2, ACCENT), (r, ACCENT_HI)):
                c.create_oval(ox - rr, oy - rr, ox + rr, oy + rr, fill=col, outline="", tags="draw")
        if self.state == "confirm":
            rr = 12 * pulse + 9 + 2.0 * math.sin(self.phase * 6.283 / 1.6)
            c.create_oval(ox - rr, oy - rr, ox + rr, oy + rr, outline=WARN, width=2, tags="draw")
        sub = {"idle": "dinlemeye hazır", "listening": "dinliyorum…", "thinking": "düşünüyorum…",
               "speaking": "konuşuyorum", "confirm": "onay bekliyor", "error": "bir hata oldu"}.get(self.state, self.state)
        if self.state == "listening" and self.partial:
            sub = (self.partial[:20] + "…") if len(self.partial) > 21 else self.partial
        c.create_text(ox + 22, 23, anchor="w", text="Zasistan", fill=TEXT, font=("Segoe UI Semibold", 14), tags="draw")
        c.create_text(ox + 22, 44, anchor="w", text=sub, fill=MUTED, font=("Segoe UI", 11), tags="draw")
        # waveform 21 cubuk
        if self.state in ("listening", "speaking"):
            if self.state == "listening":
                src = min(self.level, 1.0)
            else:
                _env = abs(math.sin(self.phase * 6.283 * 1.1) * 0.6 + math.sin(self.phase * 6.283 * 2.3) * 0.4)
                src = 0.35 + 0.65 * _env
            for i in range(17):
                bx = px2 - 118 + i * 6
                env = math.exp(-(((i - 8) / 5.0) ** 2))
                wob = 0.75 + 0.25 * math.sin(self.phase * 9 + i * 0.9)
                h = 4 + src * 24 * env * wob
                edge = min(i, 16 - i)
                col = WAVE_COLORS[int(i * 20 / 16)]
                if edge < 4:
                    col = _blend(PILL_FILL, col, 0.45 + edge * 0.18)
                _rounded(c, bx, oy - h / 2, bx + 3, oy + h / 2, 1.5, fill=col, outline="", tags="draw")
        self._orb_xy = (ox, oy)

    # ---------------------------------------------------------------- çizim: panel
    def _wrap(self, text, max_px, font=None):
        _f = font or self._f11
        if not _f:
            return [text]
        lines, cur = [], ""
        for word in text.split():
            trial = f"{cur} {word}".strip()
            if _f.measure(trial) <= max_px or not cur:
                cur = trial
            else:
                lines.append(cur); cur = word
        if cur:
            lines.append(cur)
        return lines or [""]

    def _draw_panel(self):
        if not self.expanded and self._h <= COLLAPSED_H + 30:
            return
        _bot = self._h - 12
        _hint_y = _bot - 8
        _seg_y = _bot - 36 - 34
        _talk_y = _seg_y - 12 - 44
        c = self.canvas
        py1 = 74
        sh = _shadow_image(WIN_W - 24, self._h - py1)
        if sh:
            c.create_image(WIN_W / 2, (py1 + self._h - 12) / 2 + 8, image=sh, tags="draw")
        _pimg = _panel_glass_image()
        if _pimg and self._h > EXPANDED_H - 60:
            c.create_image(WIN_W / 2, (py1 + self._h - 12) / 2, image=_pimg, tags="draw")
            _rounded(c, 12, py1, WIN_W - 12, self._h - 12, 22, fill="", outline=PANEL_EDGE, width=1, tags="draw")
        else:
            _rounded(c, 12, py1, WIN_W - 12, self._h - 12, 22, fill=PANEL_FILL, outline=PANEL_EDGE, width=1, tags="draw")
        c.create_line(WIN_W / 2 - 110, py1 + 2, WIN_W / 2 + 110, py1 + 2, fill="#1E3C63", width=1, tags="draw")

        # --- sohbet balonlari (canvas) ---
        view_top, view_bot = CHAT_TOP, _talk_y - 14
        if not any(r in ("user", "bot") for r, _t in self.msgs):
            _orbs = _orb_images()
            if _orbs and "idle" in _orbs:
                try:
                    c.create_image(WIN_W / 2, view_top + 56, image=_orbs["idle"][48], tags="draw")
                except Exception:
                    pass
            c.create_text(WIN_W / 2, view_top + 104, text="Hazır.", fill=MUTED, font=("Segoe UI", 13), tags="draw")
        lay = []  # (role, lines, bubble_h, bubble_w)
        total = 0.0
        for role, text in self.msgs:
            if role == "sys":
                lines = self._wrap(text, 340)
                bh = len(lines) * 16 + 6
                lay.append((role, lines, bh, 340))
            else:
                lines = self._wrap(text, 260, getattr(self, '_f13', None))
                bw = min(288, max((self._f13.measure(l) if getattr(self, "_f13", None) else 200) for l in lines) + 28)
                bh = len(lines) * 19 + 24
                lay.append((role, lines, bh, bw))
            total += lay[-1][2] + 12
        self._chat_total = total
        y = view_bot - total + self._chat_scroll
        for role, lines, bh, bw in lay:
            if y + bh >= view_top and y <= view_bot:
                if role == "sys":
                    ty = y + 8
                    for ln in lines:
                        c.create_text(WIN_W / 2, ty + 8, text=ln, fill=FAINT, font=("Segoe UI", 11), tags="draw")
                        ty += 16
                else:
                    if role == "user":
                        bx2 = WIN_W - 32; bx1 = bx2 - bw; fill = "#0B2A4C"
                    else:
                        bx1 = 32; bx2 = bx1 + bw; fill = "#0E2240"
                    _rounded(c, bx1, y, bx2, y + bh, 18, fill=fill, outline="#1E3C63", width=1, tags="draw")
                    ty = y + 12
                    for ln in lines:
                        c.create_text(bx1 + 14, ty + 9, anchor="w", text=ln, fill=TEXT if role == "bot" else TEXT2,
                                      font=("Segoe UI", 13), tags="draw")
                        ty += 19
            y += bh + 12
        # kaydirma cubugu (tasma varsa)
        if total > CHAT_H:
            frac = CHAT_H / total
            th = max(24, CHAT_H * frac)
            off = (1 - frac) * min(self._chat_scroll, total - CHAT_H) if total > CHAT_H else 0
            c.create_rectangle(WIN_W - 20, view_top + off, WIN_W - 17, view_top + off + th,
                               fill="#3A639C" if self._hover_zone == "chat" else "#1E3C63", outline="", tags="draw")

        # --- onay karti ---
        if self.state == "confirm":
            prog = min(1.0, (time.time() - (self._confirm_t0 or time.time())) / 0.18)
            off = 12 * (1 - _ease_out_cubic(prog))
            cy1 = PANEL_TOP + 16 + off
            cy2 = cy1 + 112
            _rounded(c, 26, cy1, WIN_W - 26, cy2, 20, fill="#0E2240", outline="#2A4A6E", width=1, tags="draw")
            c.create_oval(44, cy1 + 18, 52, cy1 + 26, fill=WARN, outline="", tags="draw")
            c.create_text(62, cy1 + 22, anchor="w", text="Onay gerekli", fill=TEXT,
                          font=("Segoe UI Semibold", 12), tags="draw")
            for j, ln in enumerate(self._wrap(self._confirm_prompt, 320)[:2]):
                c.create_text(44, cy1 + 44 + j * 16, anchor="w", text=ln, fill=TEXT2,
                              font=("Segoe UI", 11), tags="draw")
            # ilerleme cizgisi (90 sn)
            rem = max(0.0, 1 - (time.time() - self._confirm_t0) / 90.0) if self._confirm_t0 else 1.0
            c.create_line(44, cy2 - 8, 44 + 330 * rem, cy2 - 8, fill=ACCENT_HI, width=2, tags="draw")
            by = cy2 - 42
            self._zone("confirm_yes", WIN_W - 206, by, WIN_W - 118, by + 32)
            self._zone("confirm_no", WIN_W - 106, by, WIN_W - 26, by + 32)
            _rounded(c, WIN_W - 206, by, WIN_W - 118, by + 32, 16, fill=_blend(ACCENT, ACCENT_HI, 0.2) if self._hover_zone == "confirm_yes" else ACCENT, outline="", tags="draw")
            c.create_text(WIN_W - 162, by + 16, text="Evet", fill="white", font=("Segoe UI Semibold", 12), tags="draw")
            _rounded(c, WIN_W - 106, by, WIN_W - 26, by + 32, 16, fill="#1C416E", outline="#2A4A6E", width=1, tags="draw")
            c.create_text(WIN_W - 66, by + 16, text="Hayır", fill=TEXT2, font=("Segoe UI Semibold", 12), tags="draw")

        # --- konus butonu (cam) ---
        ty = _talk_y
        speaking = self.state == "speaking"
        tx1, tx2 = 32, (WIN_W - 32 - 48 if speaking else WIN_W - 32)
        if self._pressed_zone == "talk" or self._orb_pressed:
            tfill = ACCENT_DK
        elif self._hover_zone == "talk":
            tfill = _blend(ACCENT, "#1F8FFF", 0.18)
        else:
            tfill = ACCENT
        _stadium(c, tx1, ty, tx2, ty + 44, fill=tfill, outline="#2A4A6E", width=1)
        c.create_line(tx1 + 24, ty + 2, tx2 - 24, ty + 2, fill=ACCENT_HI, width=1, tags="draw")
        _tc = (tx1 + tx2) / 2
        self._draw_mic(_tc - 66, ty + 22, "white")
        c.create_text(_tc + 14, ty + 22, text="Basılı tut, konuş", fill="white",
                      font=("Segoe UI Semibold", 13), tags="draw")
        self._zone("talk", tx1, ty, tx2, ty + 44)
        if speaking:
            sx1 = WIN_W - 32 - 40
            _rounded(c, sx1, ty, WIN_W - 32, ty + 44, 14, fill=GLASS_BTN, outline="#2A4A6E", width=1, tags="draw")
            c.create_rectangle(sx1 + 14, ty + 16, sx1 + 26, ty + 28, fill=TEXT, outline="", tags="draw")
            self._zone("stop", sx1, ty, WIN_W - 32, ty + 44)

        # --- segment kontrolu ---
        sy = _seg_y
        seg_x, seg_w, seg_h = 32, 204, 34
        idx = ["dry", "approve", "live"].index(self.mode)
        _stadium(c, seg_x, sy, seg_x + seg_w, sy + seg_h, fill="#0A1A2E", outline="#2A4A6E", width=1)
        swd = (seg_w - 8) / 3
        thumb_x = seg_x + 4 + self._seg_off
        _stadium(c, thumb_x, sy + 3, thumb_x + swd - 4, sy + seg_h - 3, fill=ACCENT, outline="")
        for j, (k, lab) in enumerate((("dry", "Kuru"), ("approve", "Onaylı"), ("live", "Canlı"))):
            cxm = seg_x + 4 + j * swd + (swd - 4) / 2
            sel = j == idx
            _hlab = "white" if sel else (TEXT2 if self._hover_zone == f"seg_{k}" else MUTED)
            c.create_text(cxm, sy + seg_h / 2 + (1 if self._pressed_zone == f"seg_{k}" else 0), text=lab, fill=_hlab,
                          font=("Segoe UI Semibold", 11), tags="draw")
            if k == "live" and sel:
                c.create_oval(cxm + 24, sy + 8, cxm + 30, sy + 14, fill=WARN, outline="", tags="draw")
            self._zone(f"seg_{k}", seg_x + 4 + j * swd, sy, seg_x + 4 + (j + 1) * swd, sy + seg_h)

        # --- ikon butonlar: isima / hareket / kapat ---
        iy = sy + 1
        for name, ix, kind in (("glow", WIN_W - 144, "glow"), ("motion", WIN_W - 104, "motion"), ("close", WIN_W - 64, "close")):
            on = (kind == "glow" and self.glow_on) or (kind == "motion" and self.reduced)
            _ifill = GLASS_BTN_HI if self._hover_zone == name else GLASS_GHOST
            if self._pressed_zone == name:
                _ifill = "#12283F"
            _rounded(c, ix, iy, ix + 32, iy + 32, 10,
                     fill=_ifill, outline="#2A4A6E", width=1, tags="draw")
            col = ACCENT_HI if on else MUTED
            ccx, ccy = ix + 16, iy + 16 + (1 if self._pressed_zone == name else 0)
            if on:
                c.create_oval(ix + 23, iy + 23, ix + 29, iy + 29, fill=ACCENT_HI, outline="", tags="draw")
            if kind == "glow":
                c.create_oval(ccx - 4, ccy - 4, ccx + 4, ccy + 4, outline=col, width=2, tags="draw")
                for a in range(0, 360, 45):
                    import math as _mm
                    x1 = ccx + 6 * _mm.cos(a * _mm.pi / 180); y1 = ccy + 6 * _mm.sin(a * _mm.pi / 180)
                    x2 = ccx + 9 * _mm.cos(a * _mm.pi / 180); y2 = ccy + 9 * _mm.sin(a * _mm.pi / 180)
                    c.create_line(x1, y1, x2, y2, fill=col, width=2, tags="draw")
            elif kind == "motion":
                c.create_line(ccx - 9, ccy, ccx - 4, ccy - 5, ccx + 1, ccy + 5, ccx + 6, ccy, ccx + 9, ccy - 3,
                              fill=col, width=2, smooth=True, tags="draw")
            else:
                c.create_line(ccx - 6, ccy - 6, ccx + 6, ccy + 6, fill=col, width=2, tags="draw")
                c.create_line(ccx - 6, ccy + 6, ccx + 6, ccy - 6, fill=col, width=2, tags="draw")
            self._zone(name, ix, iy, ix + 32, iy + 32)

        # ayarlar dislisi (sag ust)
        _gx, _gy = WIN_W - 58, py1 + 24
        _rounded(c, _gx - 16, _gy - 16, _gx + 16, _gy + 16, 9, fill=GLASS_GHOST, outline="#2A4A6E", width=1, tags="draw")
        c.create_oval(_gx - 5, _gy - 5, _gx + 5, _gy + 5, outline=TEXT2, width=2, tags="draw")
        for _a in range(0, 360, 45):
            _r = math.radians(_a)
            c.create_line(_gx + 8 * math.cos(_r), _gy + 8 * math.sin(_r), _gx + 12 * math.cos(_r), _gy + 12 * math.sin(_r), fill=TEXT2, width=2, tags="draw")
        self._zone("settings", _gx - 16, _gy - 16, _gx + 16, _gy + 16)
        c.create_text(WIN_W / 2, _hint_y, text="Orb'u basılı tutmak da konuşur · kısa tık paneli açar",
                      fill=MUTED, font=("Segoe UI", 11), tags="draw")

    def _draw_mic(self, cx, cy, col):
        c = self.canvas
        _rounded(c, cx - 5, cy - 11, cx + 5, cy + 2, 5, fill=col, outline="", tags="draw")
        c.create_arc(cx - 10, cy - 9, cx + 10, cy + 9, start=180, extent=180, outline=col, width=2, tags="draw")
        c.create_line(cx, cy + 6, cx, cy + 11, fill=col, width=2, tags="draw")
        c.create_line(cx - 5, cy + 11, cx + 5, cy + 11, fill=col, width=2, tags="draw")

    def _zone(self, name, x1, y1, x2, y2):
        self._zones.append((name, x1, y1, x2, y2))

    def _zone_at(self, x, y):
        for name, x1, y1, x2, y2 in reversed(self._zones):
            if x1 <= x <= x2 and y1 <= y <= y2:
                return name
        return None

    def _draw(self):
        self._zones = []
        self.canvas.delete("draw")
        self._draw_pill()
        self._draw_panel()

    # ---------------------------------------------------------------- etkileşim
    def _on_press(self, e):
        zone = self._zone_at(e.x, e.y)
        self._pressed_zone = zone
        in_orb = zone is None and hasattr(self, "_orb_xy") and abs(e.x - self._orb_xy[0]) < 40 and abs(e.y - self._orb_xy[1]) < 40
        if zone == "talk" or in_orb:
            self.talk_event.set()
            if in_orb:
                self._orb_pressed = True
                self._ripple_t0 = time.time()
            self._press = (e.x_root, e.y_root, self._win_x, self._win_y, time.time(), "talk", e.x, e.y)
            return
        self._press = (e.x_root, e.y_root, self._win_x, self._win_y, time.time(), zone or "drag", e.x, e.y)

    def _on_motion(self, e):
        if self._press and self._press[5] == "drag":
            dx, dy = e.x_root - self._press[0], e.y_root - self._press[1]
            if abs(dx) + abs(dy) > 4:
                self.canvas.config(cursor="fleur")
                self._win_x, self._win_y = self._press[2] + dx, max(0, self._press[3] + dy)
                self.root.geometry(f"+{self._win_x}+{self._win_y}")
            return
        z = self._zone_at(e.x, e.y)
        orb = hasattr(self, "_orb_xy") and abs(e.x - self._orb_xy[0]) < 40 and abs(e.y - self._orb_xy[1]) < 40
        self._hover_zone = z
        self._hover_pill = (z is None and e.y < 72)
        self.canvas.config(cursor="hand2" if (z or orb) else "arrow")

    def _on_release(self, e):
        if not self._press:
            return
        _, _, _, _, t0, mode, sx, sy = self._press
        self._press = None
        held = time.time() - t0
        self.canvas.config(cursor="arrow")
        clicked = held < 0.30 and abs(e.x - sx) + abs(e.y - sy) < 6
        zone = self._pressed_zone
        self._pressed_zone = None
        # konuşma bırakma (orb veya düğme)
        if mode == "talk":
            self.talk_event.clear()
            self._orb_pressed = False
            if clicked and abs(e.x - (self._orb_xy[0] if hasattr(self, "_orb_xy") else 0)) < 40:
                self._toggle_expand()
            return
        if not clicked:
            return
        if zone == "confirm_yes":
            self._answer_confirm("evet"); return
        if zone == "confirm_no":
            self._answer_confirm("n"); return
        if zone == "stop":
            self._stop_speaking(); return
        if zone == "settings":
            self._toggle_settings(); return
        if zone == "glow":
            self._toggle_glow(); return
        if zone == "motion":
            self.reduced = not self.reduced
            config.save_settings({"reduced_motion": self.reduced})
            return
        if zone == "close":
            self._close(); return
        if zone and zone.startswith("seg_"):
            self._set_mode(zone[4:]); return
        if e.y < 70:  # hap gövdesine kısa tık
            self._toggle_expand()

    def _on_wheel(self, e):
        self._chat_scroll = max(0.0, min(getattr(self, "_chat_total", 0) - CHAT_H, self._chat_scroll + (120 if e.delta > 0 else -120)))

    def _toggle_expand(self):
        self.expanded = not self.expanded

    def _build_settings(self):
        f = tk.Frame(self.root, bg=PANEL_FILL, highlightthickness=1, highlightbackground="#2A4A6E")
        def lab(t):
            tk.Label(f, text=t, bg=PANEL_FILL, fg=MUTED, font=("Segoe UI", 11)).pack(anchor="w", padx=16, pady=(5, 0))
        def ent(val, show=None):
            e = tk.Entry(f, bg="#0A1A2E", fg=TEXT, insertbackground=TEXT, relief="flat",
                         highlightthickness=1, highlightbackground="#2A4A6E", font=("Segoe UI", 11), show=show or "")
            e.insert(0, val or "")
            e.pack(fill="x", padx=16, pady=(2, 0))
            return e
        tk.Label(f, text="Ayarlar", bg=PANEL_FILL, fg=TEXT, font=("Segoe UI Semibold", 14)).pack(anchor="w", padx=16, pady=(10, 0))
        lab("Beyin sağlayıcısı")
        prow = tk.Frame(f, bg=PANEL_FILL); prow.pack(fill="x", padx=16, pady=(4, 0))
        self._prov_btns = {}
        for k, t in (("local", "Yerel (LM Studio)"), ("api", "API")):
            b = _GlassButton(prow, t, width=132, height=32, command=lambda kk=k: self._set_provider(kk))
            b.pack(side="left", padx=(0, 8)); self._prov_btns[k] = b
        lab("Adres (Base URL)")
        self._ent_url = ent(config.SETTINGS.get("brain_base_url", ""))
        lab("API anahtarı (yerelde boş kalabilir)")
        self._ent_key = ent(config.SETTINGS.get("brain_api_key", ""), show="•")
        lab("Model")
        self._ent_model = ent(config.SETTINGS.get("brain_model", ""))
        mrow = tk.Frame(f, bg=PANEL_FILL); mrow.pack(fill="x", padx=16, pady=(6, 0))
        _GlassButton(mrow, "Modelleri listele", width=118, height=32,
                     command=self._fetch_models).pack(side="left")
        tk.Label(mrow, text="Whisper:", bg=PANEL_FILL, fg=MUTED, font=("Segoe UI", 11)).pack(side="left", padx=(14, 0))
        self._wh_btns = {}
        for k, t in (("turbo", "Turbo"), ("small", "Küçük")):
            b = _GlassButton(mrow, t, width=62, height=32, command=lambda kk=k: self._set_whisper(kk))
            b.pack(side="left", padx=(6, 0)); self._wh_btns[k] = b
        self._lst = tk.Listbox(f, height=2, bg="#0A1A2E", fg=TEXT2, relief="flat",
                               highlightthickness=1, highlightbackground="#2A4A6E",
                               font=("Segoe UI", 11), activestyle="none")
        self._lst.pack(fill="x", padx=16, pady=(6, 0))
        self._lst.bind("<<ListboxSelect>>", lambda e: self._ent_model.delete(0, "end") or self._ent_model.insert(0, self._lst.get(self._lst.curselection()[0])) if self._lst.curselection() else None)
        brow = tk.Frame(f, bg=PANEL_FILL); brow.pack(fill="x", padx=16, pady=(8, 8))
        _GlassButton(brow, "Kaydet", width=104, height=36, primary=True,
                     command=self._save_settings).pack(side="left")
        _GlassButton(brow, "Kapat", width=84, height=36,
                     command=self._toggle_settings).pack(side="left", padx=(8, 0))
        self._set_item = self.canvas.create_window(WIN_W // 2, -500, window=f, width=372, height=470)
        self._paint_provider_btns(); self._paint_whisper_btns()

    def _paint_provider_btns(self):
        for k, b in self._prov_btns.items():
            b.set_active(k == config.SETTINGS.get("brain_provider", "local"))

    def _set_provider(self, k):
        config.SETTINGS["brain_provider"] = k
        self._paint_provider_btns()

    def _paint_whisper_btns(self):
        for k, b in self._wh_btns.items():
            b.set_active(k == config.SETTINGS.get("whisper_model", "turbo"))

    def _set_whisper(self, k):
        config.SETTINGS["whisper_model"] = k
        self._paint_whisper_btns()

    def _fetch_models(self):
        # once girilen adres/anahtarla listele (kaydetmeden de calisir)
        config.SETTINGS["brain_base_url"] = self._ent_url.get().strip() or config.SETTINGS["brain_base_url"]
        config.SETTINGS["brain_api_key"] = self._ent_key.get().strip()
        config.reload_brain_settings()
        def run():
            models = brain.list_models()
            def fill():
                self._lst.delete(0, "end")
                for m in models:
                    self._lst.insert("end", m)
                self._log_sys(f"{len(models)} model listelendi." if models else "Model listesi alinamadi (adres/sunucu?).")
            self.root.after(0, fill)
        threading.Thread(target=run, daemon=True).start()

    def _save_settings(self):
        config.save_settings({
            "brain_provider": config.SETTINGS.get("brain_provider", "local"),
            "brain_base_url": self._ent_url.get().strip(),
            "brain_api_key": self._ent_key.get().strip(),
            "brain_model": self._ent_model.get().strip() or config.SETTINGS.get("brain_model", ""),
            "whisper_model": config.SETTINGS.get("whisper_model", "turbo"),
            "mode": self.mode, "glow": self.glow_on, "reduced_motion": self.reduced,
        })
        config.reload_brain_settings()
        brain._ensured = False
        self._log_sys("Ayarlar kaydedildi.")
        self._toggle_settings()

    def _toggle_settings(self):
        self._settings_open = not self._settings_open
        if self._settings_open:
            if not self.expanded:
                self.expanded = True
            self.canvas.coords(self._set_item, WIN_W // 2, PANEL_TOP + 234)
        else:
            self.canvas.coords(self._set_item, WIN_W // 2, -500)

    def _set_mode(self, mode):
        self.mode = mode
        config.save_settings({"mode": mode})
        self._log_sys(f"Mod: {mode}")

    def _toggle_glow(self):
        self.glow_on = not self.glow_on
        config.save_settings({"glow": self.glow_on})
        for w in self.glows:
            (w.withdraw() if not self.glow_on else w.deiconify())

    def _close(self):
        self.stop_event.set(); self.talk_event.clear(); self.confirm_event.set()
        self.root.destroy()

    def _stop_speaking(self, *_):
        try:
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass
        mouth.stop_speaking()

    def _answer_confirm(self, ans):
        self.confirm_answer = ans
        self.confirm_event.set()

    # ---------------------------------------------------------------- olaylar
    def _log(self, role, text):
        self.msgs.append((role, text))
        self._chat_scroll = 0.0

    def _log_sys(self, text):
        self._log("sys", text)

    def _poll_events(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "state":
                    self.state = val
                elif kind == "level":
                    raw = min(val * 6, 1.0)
                    raw = raw ** 0.7 if raw > 0.03 else 0.0
                    _dt = 0.03
                    coef = 1 - math.exp(-_dt / 0.06) if raw > self.level else 1 - math.exp(-_dt / 0.18)
                    self.level += (raw - self.level) * coef
                elif kind == "partial":
                    self.partial = val
                elif kind == "heard":
                    self._log("user", val)
                elif kind == "say":
                    self._log("bot", val)
                elif kind == "sys":
                    self._log_sys(str(val))
                elif kind == "confirm":
                    self._show_confirm(val)
        except queue.Empty:
            pass
        self.root.after(60, self._poll_events)

    def _show_confirm(self, prompt):
        self.state = "confirm"
        self._confirm_t0 = time.time()
        self._confirm_prompt = str(prompt)
        self.expanded = True

    def _tick(self):
        self.phase = time.time() % 20
        self._tick_n = getattr(self, "_tick_n", 0) + 1
        if self._tick_n % 25 == 0:
            self._apply_colorkey()
        _has_chat = any(r in ("user", "bot") for r, _t in self.msgs)
        if getattr(self, "_settings_open", False):
            target_h = 560.0
        else:
            target_h = float((EXPANDED_H if _has_chat else EMPTY_H) if (self.expanded or self.state == "confirm") else COLLAPSED_H)
        self._h = self._tween("h", target_h, 0.32 if self.expanded else 0.24, self._h)
        self._pill_w = self._tween("pw", self._target_pill_w(), 0.24, self._pill_w)
        orb_t = 0.9 if self._orb_pressed else 1.0
        self._orb_scale = self._tween("orb", orb_t, 0.08 if self._orb_pressed else 0.18, self._orb_scale)
        seg_i = ["dry", "approve", "live"].index(self.mode)
        self._seg_off = self._tween("seg", seg_i * ((204 - 8) / 3), 0.16, getattr(self, "_seg_off", 0.0))
        self.root.geometry(f"{WIN_W}x{int(self._h)}+{self._win_x}+{self._win_y}")
        self._draw()
        if self.glow_on:
            t = time.time()
            for idx, w in enumerate(self.glows):
                tt = t - (0.12 if idx == 1 else 0.0)
                if self.reduced:
                    a = {"listening": 0.35, "speaking": 0.4, "thinking": 0.2, "confirm": 0.4}.get(self.state, 0.1)
                elif self.state == "listening":
                    a = 0.22 + 0.55 * (min(self.level, 1.0) ** 1.4)
                elif self.state == "speaking":
                    a = 0.28 + 0.32 * abs(math.sin(tt * 6.283 * 1.1) * 0.6 + math.sin(tt * 6.283 * 2.3) * 0.4)
                elif self.state == "thinking":
                    a = 0.20 + 0.05 * math.sin(tt * 6.283 / 2.8)
                elif self.state == "confirm":
                    a = 0.34 + 0.12 * math.sin(tt * 6.283 / 1.6)
                elif self.state == "error":
                    a = 0.3
                else:
                    a = 0.08 + 0.015 * math.sin(tt * 6.283 / 6.0)
                self._glow_a[idx] += (a - self._glow_a[idx]) * (1.0 if self.reduced else 0.28)
                try:
                    w.attributes("-alpha", max(0.03, min(0.85, self._glow_a[idx])))
                except tk.TclError:
                    pass
        animating = self.reduced is False and any(time.time() - v[2] < v[3] for v in self._tw.values())
        self.root.after(16 if animating else 50, self._tick)

    # ---------------------------------------------------------------- worker
    def _confirm_fn(self, prompt_text):
        self.q.put(("confirm", prompt_text))
        self.confirm_event.wait(timeout=90)
        self.confirm_event.clear()
        return self.confirm_answer

    def _partial_cb(self, wave):
        if self._partial_busy:
            return
        self._partial_busy = True
        def run():
            try:
                txt = ear.transcribe_wave(wave, lang="tr", which="small")
                if txt:
                    self.q.put(("partial", txt))
            except Exception:
                pass
            finally:
                self._partial_busy = False
        threading.Thread(target=run, daemon=True).start()

    def _worker(self):
        self.q.put(("sys", "Beyin hazırlanıyor…"))
        if not brain.ensure_model():
            self.q.put(("state", "error"))
            self.q.put(("sys", "LM Studio açılamadı / model yüklenemedi."))
            return
        self.q.put(("sys", "Hazır. Orb'u basılı tutup konuşun; kısa tıklama paneli açar."))
        self.q.put(("state", "idle"))
        while not self.stop_event.is_set():
            self.talk_event.wait(timeout=0.5)
            if not self.talk_event.is_set():
                continue
            self.q.put(("state", "listening"))
            self.partial = ""
            wave = ear.record_while_active(
                lambda: self.talk_event.is_set() and not self.stop_event.is_set(),
                level_cb=lambda v: self.q.put(("level", v)),
                partial_cb=self._partial_cb)
            self.q.put(("state", "thinking"))
            self.partial = ""
            if wave is None or len(wave) < 8000:
                self.q.put(("state", "idle")); continue
            text = ear.transcribe_wave(wave, lang="tr", which=config.SETTINGS.get("whisper_model", "turbo"))
            if not text:
                self.q.put(("sys", "Ses algılanamadı.")); self.q.put(("state", "idle")); continue
            self.q.put(("heard", text))
            self._handle(text)
            self.q.put(("state", "idle"))

    def _handle(self, text):
        from . import assistant as _a
        low = text.lower()
        obj = {"say": "", "action": {"type": "none"}}
        try:
            if any(k in low for k in ("ekran", "gör", "gor", "bak", "ne var")):
                img = tools.grab_screen()
                obj, _ = brain.ask(text, brain.jpeg_bytes(img))
            else:
                obj, _ = brain.ask(text)
        except Exception as e:
            self.q.put(("sys", f"Beyin hatası: {e}")); return
        say = obj.get("say", "")
        action = obj.get("action", {"type": "none"})
        result_say = say
        if action.get("type") == "none" and _a.OPEN_HINT.search(text):
            query = _a._extract_open_query(text)
            if query:
                r = tools.tool_open_app(query, self.mode, input_fn=self._confirm_fn)
                result_say = r.get("say", ""); action = {"type": "open_app", "query": query}
        elif action.get("type") == "look":
            img2 = tools.grab_screen()
            obj2, _ = brain.ask("Bu ekran görüntüsünde ne var? Kısa anlat.", brain.jpeg_bytes(img2))
            result_say = obj2.get("say", "")
        elif action.get("type") not in (None, "none"):
            r = tools.execute(action, self.mode, input_fn=self._confirm_fn)
            if r.get("say"):
                result_say = r["say"]
        if not result_say:
            result_say = "Anlayamadım, tekrar söyler misin?"
        self.q.put(("say", result_say))
        self.q.put(("state", "speaking"))
        try:
            mouth.speak_sync(result_say)
        except Exception as e:
            self.q.put(("sys", f"Ses hatası: {e}"))

    def run(self):
        self.root.mainloop()


def main():
    ZasistanUI().run()
