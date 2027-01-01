# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Giriş noktası: python zasistan.py <komut> ... veya çift tıklama için loop."""
import sys

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from zasistan.cli import main

if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.argv += ["loop"]
    raise SystemExit(main())
