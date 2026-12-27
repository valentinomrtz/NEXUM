"""Serpent: a scaled dragon sliding along an endless knot, breathing with the music."""
import math

import numpy as np

from ..core import geometry
from ..core.mathx import Spring, damp, normalize, smoothstep
from ..core.scene import Param, Scene
from .skull import load_baked

NODES = 512            # spine samples uploaded every frame
LENGTH = 43.0          # body length, world units
ROWS, COLS = 720, 26   # scales
PLATES, SPINES = 290, 116
HEAD_SCALE = 2.35      # the head asset is 1/10 of its sculpting units


class Serpent(Scene):
    name = "serpent"
    label = "Serpent"
    category = "Models"
    energy = (0.2, 1.0)
    params = (
        Param("iridescence", "Iridescence", 0.6),
        Param("ruffle", "Raised scales", 0.55),
        Param("glow", "Inner light", 0.55),
        Param("knot", "Knot tightness", 0.5),
        Param("distance", "Distance", 0.4),
    )
    palettes = ("Aurora", "Emerald", "Ember", "Ultraviolet")
    env = "studio"
    env_intensity = 1.1
    look = dict(bloom=0.12, exposure=1.1, vignette=0.5)

    def setup(self):
        g = self.gfx
        p, n, s, part, tri = load_baked("skull_serpent.npz")
        self.head_mesh = g.mesh(geometry.Mesh(p, n, np.stack([part + 0.98 * s[:, 0], s[:, 1]], 1).astype("f4"), tri.reshape(-1).astype("u4")))
        self.eye_mesh = g.mesh(geometry.sphere(1.0, 32, 20))
        quad = lambda nu, nv: g.mesh(geometry.parametric(lambda u, v: np.stack([u * 2 - 1, v, 0 * u], -1), nu, nv))
        self.scale_mesh, self.plate_mesh, self.tube_mesh, self.spine_mesh = quad(2, 4), quad(12, 3), quad(20, 520), quad(10, 7)

        frag = "scenes/serpent.frag"
        self.scales = g.program("scenes/serpent_scale.vert", frag)
        self.plates = g.program("scenes/serpent_scale.vert", frag, defines={"PLATE": 1})
        self.tube = g.program("scenes/serpent_tube.vert", frag, defines={"SKIN": 1})
        self.spines = g.program("scenes/serpent_spine.vert", frag, defines={"SPINE": 1})
        self.head = g.program("scenes/serpent_head.vert", frag, defines={"HEAD": 1})
        self.eyes = g.program("scenes/serpent_eye.vert", "scenes/serpent_eye.frag")
        dark = "void main() {}\n"
        self.cast = [g.program(f"scenes/serpent_{k}.vert", dark, defines={"SHADOW": 1}) for k in ("tube", "head", "spine")]
        self.shadow = g.shadow_map(1536)
        self.bg = g.fullscreen("scenes/serpent_bg.frag")
        self.ao_pass = g.fullscreen("scenes/serpent_ao.frag")
        self.ao = g.target((192, 24), comps=2)
        self.ao.tex.repeat_y = True
        self.embers = g.program("scenes/serpent_ember.vert", "scenes/serpent_ember.frag")

        self.spine_tex = g.data_texture(np.zeros((3, NODES, 4)), linear=True)
        self.jaw, self.rear, self.swell = Spring(0, 130, 13), Spring(0, 40, 8), Spring(0, 110, 12)
        self.kick_age = [9.0, 9.0, 9.0]
        self.drop_age, self.prev, self.hot = 99.0, (0.0, 0.0), 0.3
        self.aim = np.zeros(3)
        self.lead = 0.8

    def path(self, phi, tight, t):
        """Slowly evolving (3,4) torus knot. Returns points and the direction of the serpent's back: upwards,
        banking outwards. The knot never climbs steeply, so the frame has no flips and slides along with the body."""
        R = 2.75 + 0.15 * math.sin(t * 0.21)
        r = 1.55 - 0.35 * tight + 0.12 * np.sin(phi + t * 0.17)
        a, b = 3 * phi, 4 * phi + 0.25 * np.sin(phi + t * 0.13)
        ca, sa, cb, sb = np.cos(a), np.sin(a), np.cos(b), np.sin(b)
        k = R + r * cb
        p = np.stack([k * sa, r * 1.05 * sb + 0.35 * np.sin(phi + t * 0.19), k * ca], -1)
        return p, np.stack([0.5 * cb * sa, 1 + 0.35 * sb, 0.5 * cb * ca], -1)

    def update(self, a, flow):
        dt = a.dt
        kick0, drop0 = self.prev
        self.prev = (a.kick, a.drop)
        self.kick_age = [t + dt for t in self.kick_age]
        self.drop_age += dt
        if a.kick > kick0 + 0.25:
            self.kick_age = [0.0] + self.kick_age[:2]
        if a.drop > drop0 + 0.3:
            self.drop_age = 0.0
        self.hot = damp(self.hot, a.energy, 1.5, dt)

        # Spine: walk back from the head along the knot, resample at equal arc length.
        head_phi = flow * 0.145
        phi = head_phi - np.linspace(-0.04, 1.0, 900) * 2 * np.pi
        p, up = self.path(phi, self.p.knot, flow)
        seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
        s = np.concatenate([[0], np.cumsum(seg)])
        s0 = np.interp(-head_phi, -phi, s)
        want = s0 + np.linspace(0, LENGTH, NODES)
        P = np.stack([np.interp(want, s, p[:, k]) for k in range(3)], 1)
        U = np.stack([np.interp(want, s, up[:, k]) for k in range(3)], 1)
        # The neck rises out of the coils.
        lift = np.clip(1 - np.linspace(0, LENGTH, NODES) / 5.0, 0, 1)[:, None] ** 2
        P += lift * (P[0] * (0.30, 0, 0.30) + (0.12 * math.sin(flow * 0.7), 1.0 + 0.12 * math.sin(flow * 0.53), 0))
        T = np.gradient(P, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        U -= T * np.sum(U * T, 1, keepdims=True)
        U /= np.linalg.norm(U, axis=1, keepdims=True)
        x = np.linspace(0, 1, NODES)
        rad = 0.42 + 0.11 * np.sin(np.clip(x / 0.75, 0, 1) * np.pi) ** 0.8
        rad *= np.clip((1.005 - x) / 0.42, 0, 1) ** 0.75
        swell = self.swell.step(a.bass, dt)
        rad *= 1 + 0.07 * swell
        for age in self.kick_age:                       # a pulse swallowed down the body with every kick
            if age < 2.2:
                rad *= 1 + 0.16 * math.exp(-age * 1.1) * np.exp(-((x * LENGTH - age * 13.0) / 0.9) ** 2)
        tex = np.zeros((3, NODES, 4), "f4")
        tex[0, :, :3], tex[0, :, 3] = P, rad
        tex[1, :, :3], tex[1, :, 3] = U, x
        tex[2, :, :3] = T
        self.spine_tex.write(tex.tobytes())

        # Camera: travels ahead of the head so the face keeps coming at us, with the coils behind it.
        az = 3 * head_phi
        lead = 0.85 + 0.40 * math.sin(flow * 0.11) - 0.15 * a.buildup
        dist = 6.6 + 4.0 * self.p.distance - 0.8 * smoothstep(0.4, 1, self.hot) - 0.9 * a.buildup + 0.8 * math.sin(flow * 0.083 + 1)
        el = 0.34 + 0.20 * math.sin(flow * 0.097 + 0.5)
        self.cam.fov = 40 - 2.5 * swell
        head = P[0]
        self.aim = np.array([damp(c, v, 2.2, dt) for c, v in zip(self.aim, head * (0.55, 0.62, 0.55))])
        self.cam.orbit(az + lead, el, dist, self.aim)
        self.cam.up = (0.10 * math.sin(flow * 0.13), 1, 0)
        self.cam.near, self.cam.far = 0.3, 40.0

        # Head: follows the neck, turned a little towards the viewer; rears up on the drop.
        fwd = normalize(-T[0] + 0.30 * normalize(self.cam.pos - head))
        rear = self.rear.step(1.0 if self.drop_age < 2.6 else 0.25 * a.buildup, dt)
        fwd = normalize(fwd + U[0] * (0.05 * math.sin(flow * 0.9) - 0.12 * rear))
        side = normalize(np.cross(U[0], fwd))
        top = np.cross(fwd, side)
        m = np.eye(4)
        m[:3, :3] = np.stack([side, top, fwd], 1) * HEAD_SCALE * (rad[0] / 0.42)
        m[:3, 3] = head
        self.head_m = m
        self.jaw_x = self.jaw.step(0.05 + 0.16 * a.mid + 0.18 * a.kick + 0.42 * rear, dt)

    def render(self, target):
        g, p = self.gfx, self.p
        u = dict(u_irid=p.iridescence, u_ruffle=p.ruffle, u_glow=p.glow, u_head=self.head_m, u_jaw=max(0.0, self.jaw_x),
                 u_ages=tuple(min(t, 9.0) for t in self.kick_age), u_drop_age=min(self.drop_age, 30.0), u_hot=self.hot,
                 u_len=LENGTH, u_rows=(ROWS, COLS, PLATES, SPINES))
        self.ao_pass.tex(u_spine=self.spine_tex).run(self.ao)
        light = np.array([0.35, 1.0, 0.25])
        m = self.shadow.begin(light, radius=5.4)
        for sh, mesh, n in zip(self.cast, (self.tube_mesh, self.head_mesh, self.spine_mesh), (1, 1, SPINES)):
            sh.set(u_light=m, **u).tex(u_spine=self.spine_tex)
            mesh.draw(sh, n)

        target.use()
        self.bg.run(target, **u)
        g.state(depth=True)
        u.update(u_shadow_mat=m, u_key=light / np.linalg.norm(light))
        for sh, mesh, n in ((self.head, self.head_mesh, 1), (self.tube, self.tube_mesh, 1), (self.scales, self.scale_mesh, ROWS * COLS),
                            (self.plates, self.plate_mesh, PLATES), (self.spines, self.spine_mesh, SPINES)):
            sh.set(**u).tex(u_spine=self.spine_tex, u_ao=self.ao, u_shadow=self.shadow.tex)
            mesh.draw(sh, n)
        self.eyes.set(**u)
        self.eye_mesh.draw(self.eyes, 2)
        g.state(depth=True, blend="add", depth_write=False)
        self.embers.set(**u).tex(u_spine=self.spine_tex)
        g.points(self.embers, 9000)
        g.state(depth=True)
