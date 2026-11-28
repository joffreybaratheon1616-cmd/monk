"""Per-user translation helpers; missing keys fall back to English."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "translations"
SUPPORTED = ("en", "hi", "ru", "bn", "ur")
_CACHE = {}
def _load(code):
    if code not in _CACHE:
        try:
            _CACHE[code] = json.loads((ROOT / f"{code}.json").read_text(encoding="utf-8"))
        except Exception:
            _CACHE[code] = {}
    return _CACHE[code]
def tr(code, key):
    return _load(code).get(key, _load("en").get(key, key))
