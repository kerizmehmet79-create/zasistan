# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Uygulama indeksi: Başlat/Masaüstü kısayolları + Registry + PATH + bilinen klasörlerden
çalıştırılabilirleri topla, SQLite'a yaz, fuzzy ara.

Model yolu tahmin etmez: find_app(query) adayları skorlu döner, open_app seçileni açar.
"""
import difflib
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

from . import config

FOLD = str.maketrans({"İ": "i", "I": "i", "ı": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g",
                      "ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c"})

def normalize(s: str) -> str:
    s = (s or "").translate(FOLD).lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def tokens(s: str) -> list[str]:
    return normalize(s).split()

# ----------------------------------------------------------------------------
# Kısayol (.lnk) hedefi çözümleme: win32com varsa onu, yoksa PowerShell COM'u kullan
# ----------------------------------------------------------------------------
def resolve_lnk(path: Path) -> str:
    try:
        import win32com.client  # type: ignore
        ws = win32com.client.Dispatch("WScript.Shell")
        sc = ws.CreateShortcut(str(path))
        return sc.TargetPath or ""
    except Exception:
        return ""

def _resolve_lnks_ps(paths: list[Path]) -> dict[str, str]:
    """Tek PowerShell çağrısıyla çok sayıda .lnk hedefini TSV olarak al."""
    if not paths:
        return {}
    lines = "\n".join(str(p) for p in paths)
    ps = (
        "$ws=New-Object -ComObject WScript.Shell\n"
        "while($true){ $p=[Console]::In.ReadLine(); if($p -eq $null){break}; "
        "if($p.Trim() -eq ''){continue}; "
        "$s=$ws.CreateShortcut($p); Write-Output ($p + \"`t\" + $s.TargetPath) }"
    )
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           input=lines, capture_output=True, text=True, timeout=120)
        out = {}
        for line in r.stdout.splitlines():
            if "\t" in line:
                k, v = line.split("\t", 1)
                out[k.strip()] = v.strip()
        return out
    except Exception:
        return {}

# ----------------------------------------------------------------------------
# Kaynaklar
# ----------------------------------------------------------------------------
def _lnk_dirs() -> list[Path]:
    dirs = [
        Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs",
        Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / r"Microsoft\Windows\Start Menu\Programs",
        Path.home() / "Desktop",
        Path.home() / "OneDrive" / "Desktop",
    ]
    return [d for d in dirs if d.exists()]

def _collect_shortcuts() -> list[dict]:
    lnks: list[Path] = []
    for d in _lnk_dirs():
        lnks.extend(d.rglob("*.lnk"))
    # yinelenenleri at (Masaüstü iki yerden gelebilir)
    seen, uniq = set(), []
    for p in lnks:
        k = str(p).lower()
        if k not in seen:
            seen.add(k); uniq.append(p)
    targets = _resolve_lnks_ps(uniq)
    entries = []
    for p in uniq:
        name = p.stem
        target = targets.get(str(p), "") or resolve_lnk(p)
        # Hedefi olmayan (örn. F: diski gibi) kırık kısayolu cezalandır: yine listede kalsın ama geride
        missing = bool(target) and not Path(target).exists()
        entries.append({"name": name, "path": target or str(p), "kind": "lnk",
                        "link": str(p), "source": "shortcut",
                        "priority": 10 if missing else 0})
    return entries

def _collect_registry() -> list[dict]:
    entries = []
    try:
        import winreg
    except ImportError:
        return entries
    # App Paths: ad -> exe tam yolu
    for hive, root in ((winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\App Paths"),
                       (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\App Paths")):
        try:
            with winreg.OpenKey(hive, root) as k:
                i = 0
                while True:
                    try:
                        sub = winreg.EnumKey(k, i); i += 1
                    except OSError:
                        break
                    try:
                        with winreg.OpenKey(k, sub) as sk:
                            val, _ = winreg.QueryValueEx(sk, "")
                            exe = (val or "").replace('"', "").split(";")[0].strip()
                            if exe and Path(exe).exists():
                                entries.append({"name": Path(sub).stem, "path": exe, "kind": "exe",
                                                  "link": "", "source": "app_paths", "priority": 2})
                    except OSError:
                        pass
        except OSError:
            pass
    # Uninstall: görünen ad -> DisplayIcon / InstallLocation içindeki exe
    uninstall_roots = [
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, root in uninstall_roots:
        try:
            with winreg.OpenKey(hive, root) as k:
                i = 0
                while True:
                    try:
                        sub = winreg.EnumKey(k, i); i += 1
                    except OSError:
                        break
                    try:
                        with winreg.OpenKey(k, sub) as sk:
                            def q(n):
                                try: return winreg.QueryValueEx(sk, n)[0]
                                except OSError: return ""
                            disp = q("DisplayName")
                            if not disp or q("SystemComponent") == 1:
                                continue
                            icon = str(q("DisplayIcon") or "").split(",")[0].strip().strip('"')
                            loc = str(q("InstallLocation") or "").strip().strip('"')
                            exe = ""
                            for cand in (icon,):
                                if cand.lower().endswith(".exe") and Path(cand).exists():
                                    exe = cand; break
                            if not exe and loc and Path(loc).is_dir():
                                exes = [p for p in Path(loc).glob("*.exe")
                                        if "uninstall" not in p.stem.lower() and "setup" not in p.stem.lower()]
                                if exes:
                                    exes.sort(key=lambda p: -p.stat().st_size if p.exists() else 0)
                                    exe = str(exes[0])
                            if exe:
                                entries.append({"name": disp, "path": exe, "kind": "exe",
                                                  "link": "", "source": "uninstall", "priority": 3})
                    except OSError:
                        pass
        except OSError:
            pass
    return entries

def _collect_path_and_roots() -> list[dict]:
    entries = []
    seen = set()
    def add_exe(p: Path, source="scan", priority=4):
        k = str(p).lower()
        if k in seen or p.suffix.lower() not in (".exe", ".bat", ".cmd"):
            return
        seen.add(k)
        entries.append({"name": p.stem, "path": str(p), "kind": p.suffix.lower().lstrip("."),
                        "link": "", "source": source, "priority": priority})
    # PATH
    for d in (os.environ.get("PATH", "").split(";")):
        if d and Path(d).exists():
            for p in Path(d).glob("*.exe"):
                add_exe(p, "path", 3)
    # Bilinen kökler (üstten sınırlı derinlik — oyun/data bataklığına girme)
    roots = [Path(r"C:\Program Files"), Path(r"C:\Program Files (x86)"),
             Path(r"E:\Apps"), Path(r"D:\Zemodel")]
    for root in roots:
        if not root.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            depth = len(Path(dirpath).relative_to(root).parts) if Path(dirpath) != root else 0
            if depth > 3:
                dirnames[:] = []
                continue
            for fn in filenames:
                if fn.lower().endswith((".exe", ".bat", ".cmd")):
                    add_exe(Path(dirpath) / fn)
    # D:\Zemodel gibi "klasör uygulama" kısayolları Desktop'tan lnk olarak zaten gelir
    return entries

def collect() -> list[dict]:
    raw = _collect_shortcuts() + _collect_registry() + _collect_path_and_roots()
    by_path: dict[str, dict] = {}
    for e in raw:
        if not e["path"]:
            continue
        key = (e["path"]).lower()
        cur = by_path.get(key)
        if cur is None or e["priority"] < cur["priority"]:
            by_path[key] = e
    return sorted(by_path.values(), key=lambda e: (e["priority"], normalize(e["name"])))

# ----------------------------------------------------------------------------
# SQLite indeks
# ----------------------------------------------------------------------------
def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(config.INDEX_DB)
    c.execute("""CREATE TABLE IF NOT EXISTS apps(
        id INTEGER PRIMARY KEY, name TEXT, norm TEXT, path TEXT UNIQUE,
        kind TEXT, link TEXT, source TEXT, priority INT, uses INT DEFAULT 0)""")
    return c

def build_index() -> int:
    entries = collect()
    c = _conn()
    c.execute("DELETE FROM apps")
    c.executemany(
        "INSERT OR REPLACE INTO apps(name,norm,path,kind,link,source,priority) VALUES(?,?,?,?,?,?,?)",
        [(e["name"], normalize(e["name"]), e["path"], e["kind"], e["link"], e["source"], e["priority"])
         for e in entries])
    c.commit(); c.close()
    return len(entries)

def index_age_days() -> float | None:
    if not config.INDEX_DB.exists():
        return None
    import time
    return (time.time() - config.INDEX_DB.stat().st_mtime) / 86400

def ensure_index(max_age_days: float = 7.0) -> int:
    age = index_age_days()
    if age is None or age > max_age_days:
        return build_index()
    c = _conn(); n = c.execute("SELECT COUNT(*) FROM apps").fetchone()[0]; c.close()
    if n == 0:
        return build_index()
    return n

def _score(query_norm: str, name_norm: str, uses: int, priority: int) -> float:
    if not query_norm:
        return 0.0
    score = 0.0
    if name_norm == query_norm:
        score = 100
    elif name_norm.startswith(query_norm):
        score = 80
    elif query_norm in name_norm:
        score = 60
    else:
        qt, nt = set(query_norm.split()), set(name_norm.split())
        if qt & nt:
            score = 40 + 20 * len(qt & nt) / max(len(qt), 1)
    score += difflib.SequenceMatcher(None, query_norm, name_norm).ratio() * 30
    score += min(uses, 20) * 0.5 - priority * 1.0
    return score

# Türkçe uygulama adları → Windows/exe adları
ALIASES = {
    "not defteri": ["notepad"],
    "hesap makinesi": ["calculator", "calc"],
    "dosya gezgini": ["explorer", "file explorer"],
    "dosya yoneticisi": ["explorer", "file explorer"],
    "terminal": ["wt", "windows terminal"],
    "komut istemi": ["cmd"],
    "ayarlar": ["systemsettings", "settings"],
    "ses kaydedici": ["soundrecorder", "voice recorder"],
    "ekran klavyesi": ["osk"],
    "gorev yoneticisi": ["taskmgr"],
    "denetim masasi": ["control", "control panel"],
}

def find(query: str, limit: int = 10) -> list[dict]:
    ensure_index()
    qn = normalize(query)
    queries = [qn]
    for key, syns in ALIASES.items():
        # "not defterini" gibi -ni/-nı ekli söyleyişler de eşleşsin
        if qn == key or qn.startswith(key + " ") or qn.startswith(key):
            for syn in syns:
                queries.append(normalize(syn))
    c = _conn(); c.row_factory = sqlite3.Row
    rows = c.execute("SELECT * FROM apps").fetchall()
    hits = []
    for r in rows:
        s = 0.0
        for qq in queries:
            s = max(s, _score(qq, r["norm"], r["uses"], r["priority"]))
            stem = normalize(Path(r["path"]).stem)
            s = max(s, _score(qq, stem, r["uses"], r["priority"]) - 5)
        if s >= 35:
            hits.append({**dict(r), "score": round(s, 1)})
    hits.sort(key=lambda h: -h["score"])
    c.close()
    return hits[:limit]

def top_names(limit: int = 40) -> list[str]:
    """Öncelikli uygulama adları (Whisper prompt bias'ı için)."""
    ensure_index()
    c = _conn()
    rows = c.execute("SELECT name FROM apps ORDER BY priority ASC, uses DESC LIMIT ?", (limit,)).fetchall()
    c.close()
    out, seen = [], set()
    for (n,) in rows:
        if n and n.lower() not in seen:
            seen.add(n.lower()); out.append(n)
    return out

def bump_use(app_id: int):
    c = _conn()
    c.execute("UPDATE apps SET uses=uses+1 WHERE id=?", (app_id,))
    c.commit(); c.close()

def open_entry(entry: dict) -> dict:
    """Kayıtlı uygulamayı aç. .lnk ise os.startfile, .exe/.bat/.cmd ise subprocess."""
    path = entry["path"]
    link = entry.get("link") or ""
    if entry["kind"] == "lnk" and link and Path(link).exists():
        os.startfile(link)  # type: ignore[attr-defined]
        bump_use(entry["id"])
        return {"opened": link, "via": "lnk"}
    if entry["kind"] in ("bat", "cmd"):
        subprocess.Popen(["cmd", "/c", path], cwd=str(Path(path).parent))
    elif entry["kind"] == "lnk":
        # hedef boşsa klasör/dosya olabilir
        os.startfile(path)  # type: ignore[attr-defined]
    else:
        subprocess.Popen([path], cwd=str(Path(path).parent))
    bump_use(entry["id"])
    return {"opened": path, "via": entry["kind"]}
