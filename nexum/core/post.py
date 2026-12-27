"""Post-processing: depth of field, bloom, lens + grade + tone map, FXAA."""
from dataclasses import dataclass


@dataclass
class PostSettings:
    # Creative (multiplies / adds to each scene's own look)
    bloom: float = 1.0
    exposure: float = 1.0
    aberration: float = 1.0
    vignette: float = 0.8
    grain: float = 1.0
    contrast: float = 1.06
    saturation: float = 1.05
    # Output
    master: float = 1.0        # 0 = blackout
    strobe: float = 0.0        # white flash amount
    # Projector calibration
    projector: float = 0.0     # 0 monitor .. 1 projector on a wall
    proj_gamma: float = 1.25
    proj_saturation: float = 1.3
    proj_crush: float = 0.02
    wall: tuple = (1.0, 1.0, 1.0)   # colour of the wall, compensated for


LOOK_DEFAULTS = dict(bloom=0.10, bloom_threshold=0.0, exposure=1.0, aberration=0.012, vignette=0.55, grain=0.035)


class Post:
    LEVELS = 6

    def __init__(self, gfx, size):
        self.gfx = gfx
        self._down = gfx.fullscreen("post/bloom_down.frag")
        self._up = gfx.fullscreen("post/bloom_up.frag")
        self._dof = gfx.fullscreen("post/dof.frag")
        self._final = gfx.fullscreen("post/final.frag")
        self._fxaa = gfx.fullscreen("post/fxaa.frag")
        self._t = {}
        self.resize(size)

    def resize(self, size):
        for t in self._t.values():
            t.release()
        self.size = size
        w, h = size
        self._t = {"dof": self.gfx.target(size), "ldr": self.gfx.target(size, dtype="f1")}
        self.n = 0
        for i in range(self.LEVELS):
            w, h = max(1, w // 2), max(1, h // 2)
            if min(w, h) < 4:
                break
            self._t[f"d{i}"] = self.gfx.target((w, h), comps=4)
            self._t[f"u{i}"] = self.gfx.target((w, h), comps=4)
            self.n = i + 1

    def dof(self, color, depth, focus, aperture):
        self._dof.tex(u_src=color, u_depth=depth).run(
            self._t["dof"], u_focus=max(0.05, focus), u_aperture=aperture, u_max_px=self.size[1] * 0.016)
        return self._t["dof"]

    def bloom(self, src, threshold):
        cur = src
        for i in range(self.n):
            dst = self._t[f"d{i}"]
            sw, sh = cur.size
            self._down.tex(u_src=cur).run(dst, u_px=(1 / sw, 1 / sh), u_first=1.0 if i == 0 else 0.0,
                                          u_threshold=threshold)
            cur = dst
        for i in range(self.n - 2, -1, -1):
            dst = self._t[f"u{i}"]
            sw, sh = cur.size
            self._up.tex(u_src=cur, u_add=self._t[f"d{i}"]).run(dst, u_px=(1 / sw, 1 / sh), u_mix=0.62)
            cur = dst
        return cur

    def finish(self, src, look, s, out):
        lk = {**LOOK_DEFAULTS, **look}
        b = self.bloom(src, lk["bloom_threshold"])
        wall = [1 / max(0.25, c) for c in s.wall]
        m = min(wall)
        self._final.tex(u_src=src, u_bloom=b).run(
            self._t["ldr"], u_bloom_amt=lk["bloom"] * s.bloom, u_exposure=lk["exposure"] * s.exposure,
            u_aberration=lk["aberration"] * s.aberration, u_vignette=min(1.0, lk["vignette"] * s.vignette * (1 - 0.5 * s.projector)),
            u_grain=lk["grain"] * s.grain * (1 - 0.7 * s.projector), u_contrast=s.contrast, u_saturation=s.saturation,
            u_master=s.master, u_strobe=s.strobe,
            u_proj=(s.projector, s.proj_gamma, s.proj_saturation, s.proj_crush), u_wall=tuple(w / m for w in wall))
        self._fxaa.tex(u_src=self._t["ldr"]).run(out)
