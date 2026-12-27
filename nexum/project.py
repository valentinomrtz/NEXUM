"""Everything the user sets, saved automatically as JSON in the config folder.

`Project.data` is a plain nested dict shaped like DEFAULTS. Unknown or damaged
values in an old file are ignored, never fatal."""
import copy
import json
import logging
import math
import os
import shutil
import sys
import threading
import time
from pathlib import Path

log = logging.getLogger("vj.project")

LOOK = dict(speed=1.0, intensity=1.0, exposure=1.0, contrast=1.06, saturation=1.05,
            bloom=1.0, aberration=1.0, vignette=0.8, grain=1.0)

DEFAULTS = {
    "version": 2,
    "lang": "es",
    "ui_scale": 1.0,
    "last_scene": "",
    "genre": "techno",
    "palette": "Ultraviolet",
    "look": dict(LOOK),
    "master": 1.0,
    "params": {},                       # {scene: {param: value}}
    "fx": {},                           # {fx: last amount used}
    "fx_sync": False,
    "looks": [],                        # user presets, see App.capture_look
    "audio": {"source": None, "tone": {"overall": 1.0, "bass": 1.0, "mid": 1.0, "high": 1.0}, "offset_ms": 0.0},
    "autopilot": {"enabled": True, "bars": 0, "palettes": True, "modulate": 0.5, "fx": 1.0,
                  "presets": True, "flash": True, "exclude": []},
    "transition": {"name": "", "beats": 0},     # "" / 0 = chosen by the genre
    "output": {"auto_open": True, "monitor": "", "corners": [[0, 0], [1, 0], [1, 1], [0, 1]],
               "flip_x": False, "flip_y": False, "feather": 0.0, "res": "1080", "fps": 60,
               "auto_quality": True, "quality": 1.0},
    "projector": {"enabled": None, "amount": 1.0, "gamma": 1.25, "saturation": 1.3, "crush": 0.02,
                  "wall": [1.0, 1.0, 1.0]},
    "midi": {"takeover": True, "maps": {}},     # {device: {"cc:0:21": control id}}
    "window": {"x": None, "y": None, "w": 1440, "h": 860, "maximized": True},
}
_OPTIONAL = {"source": str, "enabled": bool, "x": int, "y": int}


def config_dir():
    env = os.environ.get("NEXUM_CONFIG_DIR") or os.environ.get("VJ_CONFIG_DIR")
    if env:
        p = Path(env)
    else:
        if sys.platform == "win32":
            base, names = Path(os.environ.get("LOCALAPPDATA") or Path.home()), ("NEXUM", "VJVisuals")
        elif sys.platform == "darwin":
            base, names = Path.home() / "Library" / "Application Support", ("NEXUM", "VJ Visuals")
        else:
            base, names = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"), ("nexum", "vj-visuals")
        p, old = base / names[0], base / names[1]
        if not p.exists() and old.is_dir():          # the program used to be called VJ Visuals: keep its settings
            try:
                shutil.copytree(old, p)
            except OSError:
                pass
    p.mkdir(parents=True, exist_ok=True)
    return p


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def merge(default, value, key=""):
    """`value` where it has the shape of `default`, else the default."""
    if default is None:
        return value if isinstance(value, _OPTIONAL.get(key, ())) else None
    if isinstance(default, bool):
        return value if isinstance(value, bool) else default
    if isinstance(default, (int, float)):
        return type(default)(value) if _number(value) else default
    if isinstance(default, dict):
        if not isinstance(value, dict):
            return copy.deepcopy(default)
        if not default:                                # free-form table
            return value
        return {k: merge(d, value.get(k, d), k) for k, d in default.items()}
    if isinstance(default, list):
        if not isinstance(value, list):
            return copy.deepcopy(default)
        if default and (len(value) != len(default) or not all(isinstance(v, type(d)) or (_number(v) and _number(d))
                                                              for v, d in zip(value, default))):
            return copy.deepcopy(default)
        return [merge(d, v) for d, v in zip(default, value)] if default else value
    return value if isinstance(value, type(default)) else default


def _clean(data):
    """Drop malformed entries of the free-form tables."""
    data["params"] = {s: {k: float(v) for k, v in p.items() if _number(v)}
                      for s, p in data["params"].items() if isinstance(p, dict)}
    data["fx"] = {k: float(v) for k, v in data["fx"].items() if _number(v)}
    data["looks"] = [x for x in data["looks"] if isinstance(x, dict) and isinstance(x.get("name"), str)
                     and isinstance(x.get("scene"), str)]
    maps = data["midi"]["maps"]
    data["midi"]["maps"] = {d: {k: v for k, v in m.items() if isinstance(v, str)}
                            for d, m in maps.items() if isinstance(m, dict)}
    data["autopilot"]["exclude"] = [s for s in data["autopilot"]["exclude"] if isinstance(s, str)]
    return data


def _read(path):
    return _clean(merge(DEFAULTS, json.loads(path.read_text(encoding="utf-8"))))


class Project:
    def __init__(self, path=None):
        self.path = Path(path) if path else config_dir() / "project.json"
        self._dirty_at = None
        self._lock = threading.Lock()
        self.data = copy.deepcopy(DEFAULTS)
        self.fresh = not self.path.exists()
        for p in (self.path, self.path.with_suffix(".bak")):
            if not p.exists():
                continue
            try:
                self.data = _read(p)
                break
            except Exception:
                log.exception("could not read %s", p)
                try:
                    os.replace(p, p.with_suffix(".corrupt"))
                except OSError:
                    pass
        if self.fresh:
            self._from_preview()

    def _from_preview(self):
        """Keep the audio device and sensitivity chosen in the preview version."""
        try:
            old = json.loads((self.path.parent / "previa.json").read_text(encoding="utf-8"))
            self.data["audio"] = merge(DEFAULTS["audio"], {"source": old.get("source"), "tone": old.get("tone")})
        except (OSError, ValueError, AttributeError):
            pass

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value
        self.touch()

    def touch(self):
        """Something changed: save soon."""
        if self._dirty_at is None:
            self._dirty_at = time.monotonic()

    def autosave(self, delay=1.5):
        if self._dirty_at is not None and time.monotonic() - self._dirty_at > delay:
            self._dirty_at = None
            text = json.dumps(self.data, indent=1, ensure_ascii=False)
            threading.Thread(target=self._write, args=(text,), daemon=True).start()

    def save(self):
        self._dirty_at = None
        self._write(json.dumps(self.data, indent=1, ensure_ascii=False))

    def _write(self, text):
        with self._lock:
            try:
                tmp = self.path.with_suffix(".tmp")
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(text)
                    f.flush()
                    os.fsync(f.fileno())
                if self.path.exists():
                    os.replace(self.path, self.path.with_suffix(".bak"))
                os.replace(tmp, self.path)
            except OSError:
                log.exception("could not save %s", self.path)
