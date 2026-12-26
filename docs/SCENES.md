# Writing a visual

One visual = `vj_visuals/scenes/<name>.py` (a `Scene` subclass, auto-discovered) plus shaders in
`vj_visuals/shaders/scenes/<name>*`. `horizon` is the reference example. Read these before starting:
`core/scene.py`, `core/gfx.py`, `core/geometry.py`, `core/mathx.py`, `shaders/common/*.glsl`, `audio/frame.py`.

## The bar

This runs on a projector at a party, next to Resolume-grade content. A visual is done when a still frame of it
would look good on a poster, *and* it moves with intent.

- **Composition.** One clear hero, large in frame, readable from 15 m. Foreground / subject / background depth.
- **Light.** HDR. Reflections of the env map, rim light, contact shadows or AO, emissives > 1 so bloom catches them.
  Flat or evenly lit 3D looks cheap. Avoid pure white areas larger than ~15 % of the frame and avoid full black frames.
- **Projector.** The wall turns black into grey and eats low contrast. Use saturated mid-to-bright colour and big shapes;
  never put the important detail in the darkest tones. Check with `--projector`.
- **Colour** only from the palette (`g_pal`, `pal(t)`, `palCycle(t)`), so palettes recolour everything. Test 3 palettes.
- **Motion.** Eased, continuous, with weight (use `Spring`, `damp`). No jitter, no pops. Camera always drifting.
- **Music.** Map different things to different sounds: kick -> mass/scale/impact, bass -> slow swelling,
  mids -> shape, hats -> sparkle, snare -> flash/shift, `buildup` -> tension that accumulates, `drop` -> a real event
  (burst, camera punch, reveal), `energy` -> overall density and speed. It must still look good in silence,
  and look clearly different in a breakdown and at peak time.
- Drive movement from `flow` (musical time), never `time * something_audio_reactive` (that makes phase jumps).

## API in brief

```python
class Thing(Scene):
    name = "thing"; label = "Thing"; category = "Models"   # Models|Liquid|Particles|Worlds|Abstract
    energy = (0.3, 1.0)                                    # when the autopilot may choose it
    params = (Param("spikes", "Spikes", 0.5), ...)         # 3-6 knobs, 0..1, each with an OBVIOUS visible effect
    palettes = ("Mercury", "Ember")                        # best first
    env = "studio"; msaa = True; render_scale = 1.0
    look = dict(bloom=0.12, exposure=1.0)                  # see post.LOOK_DEFAULTS
    dof = None                                             # or dict(aperture=0.6) and set self.focus every frame (needs render_scale 1)
    def setup(self): ...
    def update(self, a, flow): ...    # a: AudioFrame. CPU animation + self.cam
    def render(self, target): ...     # target is bound and cleared, depth test on
```

- `self.gfx.program(vert, frag, geom=..., tcs=..., tes=..., defines=...)`, `gfx.fullscreen(frag)`, `gfx.mesh(mesh, instances=, inst_format="4f 4f", inst_attrs=(...))`,
  `gfx.target/pingpong(size, comps=4, dtype="f4", count=2)` for GPU simulations, `gfx.shadow_map()`, `gfx.points(shader, n)`,
  `gfx.instanced(shader, verts, instances)`, `gfx.state(depth=, cull=, blend=, depth_write=)`.
- `shader.set(u_x=1.0, u_mat=numpy4x4)` ignores unknown uniforms; pass numpy matrices as they come from `mathx` (row-major, M @ v).
  `shader.tex(u_a=t1, u_b=t2)` - all textures of a draw in one call.
- After rendering into your own targets or a shadow map, call `target.use()` before drawing the final image.
- GLSL is 410 core. `common/globals.glsl` is prepended automatically (time, flow, bass, kick, spec(x), hist(x,age), pal(t), g_viewproj, cameraRay...).
  Those are macros: do not name variables `time flow bass mids highs kick snare hat drop energy buildup sat rot luma`.
- Write `gl_PointSize` for points (already enabled). Raymarchers: `msaa = False`, `render_scale` 0.5-0.75, write
  `gl_FragDepth = worldDepth(p)` if you want depth of field or to mix with meshes.
- Python per-frame work must stay under ~1 ms: push per-vertex / per-instance work to the GPU. `setup()` under ~1 s.
- Output linear HDR. Do not tone-map, add vignette, grain or chromatic aberration: the engine does.

## Budget

Target: 60 fps at 1080p on a mid laptop GPU that is also running DJ software. As a rule: <= 90 raymarch steps with
early-out, no nested marches beyond a short AO/shadow, <= ~1.5 M triangles, <= 500 k particles.
Software-GL proxy (`--bench`, 960x540, machine idle): mesh/particle scenes < 600 ms, raymarchers < 1500 ms.

## Looking at it

```
python tools/render.py thing --size 640x360 --at 3,11,17.5,18.3 --out shots/     # contact sheet
python tools/render.py thing --video 16:20 --size 640x360 --out shots/           # then check motion on extracted frames
```
Demo track: 0-8 s groove, 8-14 breakdown, 14-18 build-up, 18 drop, 18-32 peak.
