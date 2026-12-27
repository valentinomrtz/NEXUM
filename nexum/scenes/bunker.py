"""Bunker: a concrete hall, a slowly turning nested frame, and precise light."""
import math

import moderngl
import numpy as np

from ..core.geometry import Mesh
from ..core.mathx import Spring, damp, look_at, perspective, rotate, scale, smoothstep, translate
from ..core.scene import Param, Scene

PORTALS, SPACING = 11, 6.0
RINGS, RING_GAP = 28, 2.0
NEST = 7
NEST_Z = -9.0
END_Z = -64.0


def taper(z):
    """The hall narrows with depth so every slab shows its face, like a stepped ziggurat."""
    return 1 - 0.0078 * (2 - z)


def smoke_volume(gfx, n=64, seed=3):
    """Tiling 3D cloud texture (0..1, mean ~0.5), so haze needs one lookup instead of an fbm."""
    f = np.fft.fftfreq(n) * n
    k = np.sqrt(f[:, None, None] ** 2 + f[None, :, None] ** 2 + f[None, None, :] ** 2)
    k[0, 0, 0] = 1e9
    spectrum = np.fft.fftn(np.random.default_rng(seed).standard_normal((n, n, n))) * (k + 1.5) ** -2.3
    v = np.fft.ifftn(spectrum).real
    v = np.clip(v / v.std() * 0.2 + 0.5, 0, 1).astype("f2")
    t = gfx.ctx.texture3d((n, n, n), 1, v.tobytes(), dtype="f2")
    t.filter = (moderngl.LINEAR, moderngl.LINEAR)
    return t


class Haze:
    """Volumetric light at low resolution, composited over an already drawn target.

    `frag` includes scenes/bunker_haze.glsl and marches from the camera to the depth
    buffer, writing (scattered light, view distance)."""

    def __init__(self, gfx, frag, size, scale=0.34):
        self.gfx, self.scale = gfx, scale
        self.march = gfx.fullscreen(frag)
        self.comp = gfx.program("common/fullscreen.vert", "scenes/bunker_haze_comp.frag")
        self.full = self.low = None
        self.resize(size)

    def resize(self, size):
        for t in (self.full, self.low):
            if t:
                t.release()
        self.full = self.gfx.target(size, depth=True)
        self.low = self.gfx.target((size[0] * self.scale, size[1] * self.scale))

    def draw(self, target, textures, **uniforms):
        self.gfx.ctx.copy_framebuffer(self.full.fbo, target.fbo)
        self.march.tex(u_depth=self.full.depth, **textures).run(self.low, **uniforms)
        target.use()
        self.gfx.state(depth=False, blend="add")
        self.comp.tex(u_low=self.low, u_depth=self.full.depth)
        self.gfx.points(self.comp, 3, mode=moderngl.TRIANGLES)


def square_ring(profile):
    """Sweep a closed (radius, z) polygon around a square, mitred corners, flat faces.
    uv = (position along the side -1..1, profile segment index)."""
    corners = np.array([(1, 1), (-1, 1), (-1, -1), (1, -1)], float)
    pos, nor, uv = [], [], []
    prof = np.asarray(profile, float)
    for s in range(4):
        c0, c1 = corners[s], corners[(s + 1) % 4]
        out = (c0 + c1) / 2
        for k in range(len(prof)):
            (r0, z0), (r1, z1) = prof[k], prof[(k + 1) % len(prof)]
            n = np.array([(z1 - z0) * out[0], (z1 - z0) * out[1], -(r1 - r0)])
            q = [(*c0 * r0, z0), (*c0 * r1, z1), (*c1 * r1, z1), (*c1 * r0, z0)]
            pos += [q[i] for i in (0, 1, 2, 0, 2, 3)]
            nor += [n / np.linalg.norm(n)] * 6
            uv += [((-1, -1, 1, -1, 1, 1)[i], k) for i in range(6)]
    p = np.array(pos, "f4")
    return Mesh(p, np.array(nor, "f4"), np.array(uv, "f4"), np.arange(len(p), dtype="u4"))


def chamfered(inner, outer, half_depth, bevel):
    """Profile of a square_ring bar with chamfered edges (clockwise in (r, z) so faces point out)."""
    i, o, d, b = inner, outer, half_depth, bevel
    return [(i + b, -d), (o - b, -d), (o, -d + b), (o, d - b), (o - b, d), (i + b, d), (i, d - b), (i, -d + b)]


class Bunker(Scene):
    name = "bunker"
    label = "Bunker"
    category = "Abstract"
    energy = (0.3, 1.0)
    params = (
        Param("twist", "Twist", 0.5),
        Param("chase", "Chase", 0.65),
        Param("rays", "Light rays", 0.6),
        Param("spin", "Sculpture spin", 0.5),
        Param("tint", "Colour", 0.55),
    )
    palettes = ("Crimson", "Ice", "Monochrome", "Acid")
    env = "void"
    env_intensity = 0.5
    look = dict(bloom=0.13, exposure=1.0, vignette=0.45, aberration=0.008)

    def setup(self):
        g = self.gfx
        self.smoke = smoke_volume(g)
        self.solid = g.program("scenes/bunker.vert", "scenes/bunker.frag")
        self.depth_only = g.program("scenes/bunker.vert", "scenes/bunker_depth.frag", defines={"DEPTH": 1})
        self.glow = g.program("scenes/bunker.vert", "scenes/bunker_led.frag")
        self.floor = g.program("scenes/bunker_floor.vert", "scenes/bunker_floor.frag")
        self.shadow = g.shadow_map(1024)
        self.haze = Haze(g, "scenes/bunker_haze.frag", self.size)

        inst = dict(inst_format="4f 4f 4f 4f", inst_attrs=("in_m0", "in_m1", "in_m2", "in_i"))
        self.portal = g.mesh(square_ring(chamfered(5.0, 13.0, 0.9, 0.12)), instances=np.zeros((PORTALS, 16)), **inst)
        self.nest = g.mesh(square_ring(chamfered(0.87, 1.0, 0.075, 0.012)), instances=np.zeros((NEST, 16)), **inst)
        self.nest_led = g.mesh(square_ring(chamfered(0.862, 0.872, 0.03, 0.002)), instances=np.zeros((NEST, 16)), **inst)
        self.ring = g.mesh(square_ring(chamfered(4.42, 4.55, 0.06, 0.02)), instances=np.zeros((RINGS, 16)), **inst)
        self.portal.update_instances(np.stack([self._pack(translate(0, 0, 2 - SPACING * k) @ scale(taper(2 - SPACING * k), taper(2 - SPACING * k), 1), k, 0) for k in range(PORTALS)]))

        self.led = np.zeros(RINGS)
        self.nest_lv = np.zeros(NEST)
        self.step = -1
        self.punch, self.jolt = Spring(0, 110, 13), Spring(0, 60, 9)
        self.turn = 0.0
        self.presence = 0.0

    def resize(self, size):
        self.haze.resize(size)

    @staticmethod
    def _pack(m, idx, level):
        """Row-major 3x4 instance matrix + (index, level, 0, 0)."""
        return np.concatenate([m[:3].reshape(-1), (idx, level, 0, 0)])

    # -- light sequencer -----------------------------------------------------
    def _sequence(self, a):
        """Sixteenth-note patterns. Every pattern lights a constant number of rings per
        step, so the room never flashes as a whole."""
        step = a.beat_count * 4 + int(a.beat_phase * 4)
        decay = math.exp(-a.dt * (13.0 - 7.0 * a.buildup))
        self.led *= decay
        self.nest_lv *= math.exp(-a.dt * 6.0)
        amt = self.presence * (0.6 + 0.4 * smoothstep(0.2, 0.7, a.energy))
        if step != self.step:
            self.step = step
            k = np.arange(RINGS)
            section = (a.beat_count // 16) % 4
            if a.buildup > 0.15:
                on = (k - step) % 7 == 0
            elif section == 0:
                on = (k - step) % 9 == 0
            elif section == 1:
                on = ((k - step) % 16 == 0) | ((k + step) % 16 == 0)
            elif section == 2:
                on = (k // 2 * 5 + step * 3) % 16 < 2
            else:
                on = (k * 7 + step // 2 * 4) % 28 < 3
            self.led = np.maximum(self.led, on * (amt if a.buildup < 0.15 else 0.4 + 0.6 * a.buildup))
            self.nest_lv = np.maximum(self.nest_lv, ((np.arange(NEST) * 3 + step) % NEST < 1) * amt)
        calm = 0.5 + 0.5 * np.sin(np.arange(RINGS) * 0.45 - a.time * 1.3)
        breathe = (1 - self.presence) * 0.30 * calm ** 10
        lv = self.led * (0.4 + 2.4 * self.p.chase) + breathe + 0.004 + a.drop ** 3 * 0.45
        return lv, self.nest_lv * (0.4 + self.p.chase) + 0.35 * a.kick + 0.12 + 0.3 * a.buildup + a.drop ** 2

    def update(self, a, flow):
        self.presence = max(damp(self.presence, 0.0, 1.6, a.dt), min(1.0, a.kick * 1.05))
        k = self.punch.step(a.kick, a.dt)
        d = self.jolt.step(min(1.0, a.drop * 1.2) if a.drop > 0.6 else 0.0, a.dt)
        ph = a.phrase_phase * math.tau

        # Continuous drift plus an eased mechanical tick on every beat.
        tick = a.beat_count + (1 - (1 - min(1.0, a.beat_phase * 2.2)) ** 4)
        self.turn += a.dt * (0.10 + 0.25 * a.energy + 0.9 * a.buildup) * (0.3 + 1.4 * self.p.spin)
        turn = self.turn + tick * 0.045
        lag = 0.34 * math.sin(ph * 2 + flow * 0.09) + 0.55 * a.buildup + 0.25 * d
        lv, nest_lv = self._sequence(a)

        nest = []
        for i in range(NEST):
            s = 3.35 * 0.80 ** i * (1 + 0.05 * k * (1 - i / NEST) + 0.22 * d * (1 - i / NEST))
            t = turn + i * lag
            # Roll freely but only sway in yaw and pitch, so the figure always faces the room.
            m = translate(0, 0.35, NEST_Z) @ rotate((0, 1, 0), 0.8 * math.sin(t * 0.8)) \
                @ rotate((1, 0, 0), 0.6 * math.sin(t * 0.57 + 1)) @ rotate((0, 0, 1), t * 0.7) @ scale(s)
            nest.append(self._pack(m, i, nest_lv[i]))
        self.nest.update_instances(np.stack(nest))
        self.nest_led.update_instances(np.stack(nest))

        amt = (0.35 + 1.5 * self.p.twist)
        z = 1 - RING_GAP * np.arange(RINGS)
        twist = amt * (0.055 * math.sin(ph) + 0.03 * math.sin(flow * 0.13)) + 0.05 * a.buildup * amt
        ang = np.arange(RINGS) * twist + 0.02 * k
        size = taper(z) * (1 - 0.18 * np.abs(np.sin(ang * 2)))      # stay inside the portals when turned
        self.ring.update_instances(np.stack([
            self._pack(translate(0, 0, z[i]) @ rotate((0, 0, 1), ang[i]) @ scale(size[i], size[i], 1), i, lv[i])
            for i in range(RINGS)]))
        self.u = dict(
            u_ring=np.stack([np.cos(ang), np.sin(ang), size, lv], 1).astype("f4"),
            u_gobo=((tick * 0.25) % 1024, (self.turn * 0.12 + tick / 96) % 1.0),
            u_back=(0.55 + 0.45 * a.bass + 0.7 * k * self.presence + 1.0 * a.buildup + 1.6 * a.drop) * (0.55 + 0.45 * a.energy),
            u_rays=self.p.rays, u_tint=self.p.tint, u_end=END_Z)

        c = self.cam
        c.fov = 52 - 3.0 * k * self.presence + 6 * a.buildup - 7 * d
        c.far = 120.0
        c.pos = np.array([1.5 * math.sin(flow * 0.11), 0.0 + 0.7 * math.sin(flow * 0.083), 3.2 - 0.25 * k - 1.2 * a.buildup])
        c.target = np.array([0.35 * math.sin(flow * 0.07), 0.25, NEST_Z])
        c.up = (0.05 * math.sin(flow * 0.06), 1, 0)

    def render(self, target):
        g = self.gfx
        # Shadow map seen from the light at the far end, for the god rays.
        light = (0.0, 0.6, END_Z)
        sm = self.shadow
        sm.matrix = perspective(17.5, 1.0, 20.0, 80.0) @ look_at(light, (0, 0.2, 0))
        sm.fbo.use()
        sm.fbo.clear(depth=1.0)
        g.state(depth=True)
        self.depth_only.set(u_vp=sm.matrix, u_flip=1.0)
        self.nest.draw(self.depth_only)
        self.portal.draw(self.depth_only)
        target.use()

        u = dict(self.u, u_shadow_mat=sm.matrix, u_light=light)
        for sh in (self.solid, self.glow, self.floor):
            sh.set(**u)
        g.state(depth=True)
        for flip in (-1.0, 1.0):     # mirrored world first, then the wet floor over it
            for sh in (self.solid, self.glow):
                sh.set(u_flip=flip)
            self.solid.tex(u_smoke=self.smoke, u_shadow=sm.tex)
            self.solid.set(u_metal=0.0)
            self.portal.draw(self.solid)
            self.solid.set(u_metal=1.0)
            self.nest.draw(self.solid)
            self.glow.set(u_kind=0.0)
            self.ring.draw(self.glow)
            self.glow.set(u_kind=1.0)
            self.nest_led.draw(self.glow)
            self.floor.set(u_kind=1.0, u_flip=flip)
            self.floor.tex(u_smoke=self.smoke, u_shadow=sm.tex)
            g.points(self.floor, 6, mode=moderngl.TRIANGLES)   # end light panel
            if flip < 0:
                g.state(depth=True, blend="premul")
                self.floor.set(u_kind=0.0)
                g.points(self.floor, 6, mode=moderngl.TRIANGLES)
                g.state(depth=True)
        self.haze.draw(target, dict(u_smoke=self.smoke, u_shadow=sm.tex), **u)
