"""Base class for visuals. One file in vj_visuals/scenes/ = one visual."""
import math
from dataclasses import dataclass

import numpy as np

from .mathx import damp, look_at, perspective


@dataclass(frozen=True)
class Param:
    """A live knob. Shown in the UI, mappable to MIDI, smoothed for you."""
    key: str
    label: str
    default: float
    lo: float = 0.0
    hi: float = 1.0


class Camera:
    def __init__(self):
        self.pos, self.target, self.up = np.array([0.0, 0, 5]), np.zeros(3), (0, 1, 0)
        self.fov, self.near, self.far = 45.0, 0.05, 100.0

    def orbit(self, yaw, pitch, dist, target=(0, 0, 0)):
        self.target = np.asarray(target, dtype=float)
        cp = math.cos(pitch)
        self.pos = self.target + dist * np.array([math.sin(yaw) * cp, math.sin(pitch), math.cos(yaw) * cp])

    def view(self):
        return look_at(self.pos, self.target, self.up)

    def proj(self, aspect):
        return perspective(self.fov, aspect, self.near, self.far)


class _Values:
    pass


class Scene:
    # -- identity (override) ------------------------------------------------
    name = "scene"            # unique id, = file name
    label = "Scene"           # shown in the UI
    category = "Abstract"     # Models | Liquid | Particles | Worlds | Abstract
    energy = (0.0, 1.0)       # music energy range it suits; used by the autopilot
    params = ()               # tuple[Param]
    palettes = ()             # names from palette.PALETTES that suit it, best first

    # -- rendering setup (override) -----------------------------------------
    env = "studio"            # reflections: studio | neon | horizon | void
    env_intensity = 1.0
    msaa = True               # False for full-screen raymarchers (render() gets a plain target)
    render_scale = 1.0        # < 1 for expensive raymarchers; upscaled by the engine
    # Look defaults, any subset of: bloom, bloom_threshold, exposure, aberration, vignette, grain
    look = {}
    # Depth of field: None, or dict(aperture=0..1.5); set self.focus (world units) each frame
    dof = None

    def __init__(self, gfx, size):
        self.gfx, self.ctx, self.size = gfx, gfx.ctx, tuple(size)
        self.cam = Camera()
        self.focus = 5.0
        self.values = {p.key: p.default for p in self.params}
        self.p = _Values()
        for k, v in self.values.items():
            setattr(self.p, k, v)
        self.setup()

    # -- lifecycle ------------------------------------------------------------
    def setup(self):
        """Create programs, meshes, textures. Called once."""

    def resize(self, size):
        """The render target changed size. Recreate size-dependent targets."""

    def update(self, a, flow):
        """Advance the simulation and move self.cam. `a` is an AudioFrame,
        `flow` is musical time (advances faster when the track is intense).
        GPU simulation passes belong in render(), after the camera is known."""

    def render(self, target):
        """Draw linear HDR colour into `target` (already cleared to black).
        If you bind other framebuffers, call target.use() before drawing to it."""

    def triggered(self):
        """The visual was just launched (reset one-shot animation here)."""

    # -- used by the engine -----------------------------------------------------
    def tick(self, a, flow):
        for k, v in self.values.items():
            setattr(self.p, k, damp(getattr(self.p, k), v, 8.0, a.dt))
        self.update(a, flow)
