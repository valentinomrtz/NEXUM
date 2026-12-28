"""Musical styles: what the autopilot plays, how it mixes and how it looks.

Names of scenes, params, palettes, fx and transitions that do not exist (yet)
are skipped at runtime by `prune()`; tests/test_app.py fails on them."""
from dataclasses import dataclass, field, replace


@dataclass(frozen=True)
class Preset:
    """A hand-made look. `look` values multiply the genre's, `fx` are amounts."""
    name: str
    scene: str
    palette: str
    params: dict = field(default_factory=dict)
    fx: dict = field(default_factory=dict)
    look: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Genre:
    key: str
    label: str
    bpm: tuple                         # expected range, only a hint
    colors: tuple                      # two colours that identify it in the UI
    scenes: dict = field(default_factory=dict)     # {scene: weight}; empty = everything
    palettes: tuple = ()               # favourite first
    bars: int = 16                     # phrase length between changes
    blend: float = 8                   # beats of a normal transition
    smooth: tuple = ("Crossfade",)     # transitions for phrase changes
    cut: tuple = ("Crossfade",)        # for hard changes at peak time
    drop: tuple = ("Crossfade",)       # when the drop lands
    cut_chance: float = 0.3            # hard change instead of a blend when the energy is high
    flash: float = 0.35                # one white flash on the drop
    base_fx: dict = field(default_factory=dict)    # always there, subtle
    build_fx: dict = field(default_factory=dict)   # grows during build-ups
    drop_fx: dict = field(default_factory=dict)    # released by the drop, fades over a bar
    fill_fx: dict = field(default_factory=dict)    # short accents before a phrase ends
    fills: float = 0.4                 # how often
    motion: float = 0.5                # how much the knobs breathe
    look: dict = field(default_factory=dict)       # PostSettings + speed, intensity
    presets: tuple = ()


def _g(key, *a, **k):
    return Genre(key, *a, presets=PRESETS[key], **k)


def _p(name, scene, palette, params=None, fx=None, look=None):
    return Preset(name, scene, palette, params or {}, fx or {}, look or {})


PRESETS = {
    "house": (
        _p("Disco dorada", "mirrorball", "Gold Noir", dict(spots=.8, shafts=.7, ribbons=.55, flip=.55, spin=.5),
           dict(streaks=.35), dict(bloom=1.15)),
        _p("Cromo al atardecer", "chrome", "Sunset", dict(mass=.65, split=.35, ripple=.5, iris=.7, backdrop=.6),
           dict(streaks=.2)),
        _p("Medusas rosas", "medusa", "Toxic Rose", dict(pulse=.7, length=.65, glow=.75, rays=.6, swarm=.8)),
        _p("Flor nocturna", "bloom", "Ember", dict(open=.65, translucency=.75, pollen=.7, ripple=.6),
           look=dict(bloom=1.1)),
    ),
    "techno": (
        _p("Búnker rojo", "bunker", "Crimson", dict(twist=.55, chase=.75, rays=.7, spin=.45, tint=.6), dict(trails=.12)),
        _p("Tinta magnética", "ferrofluid", "Mercury", dict(spikes=.8, density=.6, magnet=.65, drops=.45, iris=.25, backdrop=.4)),
        _p("Arena hipnótica", "cymatics", "Ultraviolet", dict(detail=.6, bounce=.6, grain=.4, sparkle=.6, tilt=.35)),
        _p("Monolitos", "monoliths", "Monochrome", dict(height=.65, impact=.75, glow=.7, orb=.7, tilt=.5),
           dict(mirror=.5), dict(contrast=1.05)),
    ),
    "hardtrance": (
        _p("Catedral láser", "lasers", "Neon Tokyo", dict(beams=.95, spread=.65, haze=.6, sheets=.75, heads=.8, speed=.7),
           dict(streaks=.25)),
        _p("Hipervelocidad", "corridor", "Aurora", dict(speed=.85, curve=.6, pulse=.85, haze=.45, wet=.8, streaks=.75),
           dict(punch=.3)),
        _p("Prisma ácido", "crystal", "Acid", dict(glow=.8, fire=.85, fracture=.85, shards=.9, tint=.45, spin=.7),
           dict(kaleido=.35)),
        _p("Agujero de luz", "singularity", "Ultraviolet", dict(gravity=.7, spin=.8, size=.7, jet=.95, nebula=.75, tilt=.45),
           dict(streaks=.3)),
    ),
    "industrial": (
        _p("Fundición", "foundry", "Ember", dict(sparks=.9, heat=.8, smoke=.55, force=.9, beacons=.7), look=dict(grain=1.1)),
        _p("Cráneo de acero", "skull", "Crimson", dict(finish=.5, lines=.7, shatter=.85, glitch=.85, jaw=.8, halo=.6),
           dict(rgb=.2)),
        _p("Reactor crítico", "reactor", "Ember", dict(spin=.85, open=.45, core=.9, lights=.8, rays=.75, zoom=.6),
           dict(crt=.25)),
        _p("Alarma", "bunker", "Crimson", dict(twist=.85, chase=.95, rays=.85, spin=.8, tint=.8), dict(rgb=.25, glitch=.15),
           dict(contrast=1.05)),
    ),
    "melodic": (
        _p("Abismo", "medusa", "Abyss", dict(pulse=.5, length=.75, glow=.8, rays=.75, swarm=.9)),
        _p("Templo boreal", "temple", "Aurora", dict(morph=.45, veins=.75, shafts=.8, fog=.55, rose=.8, speed=.4)),
        _p("Cristal de hielo", "crystal", "Ice", dict(glow=.7, fire=.65, fracture=.5, shards=.6, tint=.55, spin=.4),
           dict(streaks=.25)),
        _p("Constelación", "attractor", "Ultraviolet", dict(width=.45, pulse=.75, focus=.6, zoom=.55),
           fx=dict(trails=.2)),
    ),
    "dnb": (
        _p("Serpiente", "serpent", "Acid", dict(iridescence=.75, ruffle=.8, glow=.75, knot=.6, distance=.35),
           dict(punch=.35)),
        _p("Túnel de neón", "corridor", "Neon Tokyo", dict(speed=1.0, curve=.8, pulse=.9, haze=.4, wet=.7, streaks=.85),
           dict(rgb=.2)),
        _p("Rayos verdes", "lasers", "Emerald", dict(beams=.9, spread=.8, haze=.55, sheets=.85, heads=.7, speed=.9)),
        _p("Calavera ácida", "skull", "Acid", dict(finish=.3, lines=.85, shatter=.8, glitch=.7, jaw=.9, halo=.75),
           dict(punch=.3)),
    ),
    "ambient": (
        _p("Mar en calma", "medusa", "Emerald", dict(pulse=.3, length=.85, glow=.7, rays=.85, swarm=.6)),
        _p("Horizonte", "horizon", "Aurora", dict(height=.35, wire=.45, sun=.85, fog=.75)),
        _p("Metamorfosis", "morph", "Ice", dict(chaos=.3, size=.5, glow=.65, zoom=.45)),
        _p("Jardín", "bloom", "Abyss", dict(open=.6, width=.6, translucency=.7, pollen=.8, veins=.6)),
    ),
    "mix": (
        _p("Puerta de fuego", "singularity", "Ember", dict(gravity=.6, spin=.6, size=.65, jet=.7, nebula=.7, tilt=.4)),
        _p("Neón total", "corridor", "Neon Tokyo", dict(speed=.6, curve=.5, pulse=.75, haze=.5, wet=.8, streaks=.5)),
        _p("Calavera de oro", "skull", "Gold Noir", dict(finish=1.0, lines=.75, shatter=.6, glitch=.3, jaw=.6, halo=.8)),
        _p("Bola de espejos", "mirrorball", "Neon Tokyo", dict(spots=.9, shafts=.6, ribbons=.8, flip=.8, spin=.6),
           dict(streaks=.3)),
    ),
}

GENRES = {g.key: g for g in (
    _g("house", "House", (118, 128), ("#ff7a45", "#ffb86b"),
       scenes=dict(mirrorball=1.4, faces=0.8, chrome=1.2, medusa=1.1, monoliths=1.0, morph=1.0, bloom=1.0, horizon=0.8,
                   ferrofluid=0.5, serpent=0.5),
       palettes=("Sunset", "Gold Noir", "Toxic Rose", "Ember", "Ultraviolet"),
       smooth=("Crossfade", "Liquid", "Luma melt", "Iris", "Light burn"),
       cut=("Shutter", "Light burn"), drop=("Light burn", "Zoom blur"),
       bars=32, blend=16, cut_chance=0.1, flash=0.2,
       build_fx=dict(streaks=0.5, liquid=0.35), drop_fx=dict(punch=0.35, streaks=0.4),
       fill_fx=dict(punch=0.35, streaks=0.5, mirror=0.5), fills=0.25, motion=0.6,
       look=dict(speed=0.9, intensity=0.95, contrast=1.06, saturation=1.12, bloom=1.25, grain=0.7, aberration=0.8)),
    _g("techno", "Techno", (126, 140), ("#ff2d4a", "#8b93a7"),
       scenes=dict(bunker=1.3, monoliths=1.1, ferrofluid=1.2, cymatics=1.1, corridor=1.1, attractor=1.0,
                   singularity=1.0, chrome=0.5, reactor=0.4),
       palettes=("Mercury", "Crimson", "Ultraviolet", "Monochrome"),
       smooth=("Crossfade", "Luma melt", "Ink bleed", "Iris"),
       cut=("Shutter", "Zoom blur"), drop=("Glitch cut", "Light burn"),
       bars=32, blend=16, cut_chance=0.35, flash=0.35,
       base_fx=dict(trails=0.10), build_fx=dict(trails=0.55, tunnel=0.3), drop_fx=dict(punch=0.5, rgb=0.35),
       fill_fx=dict(mirror=0.5, stutter=0.5, trails=0.6), fills=0.3, motion=0.4,
       look=dict(speed=0.9, intensity=1.0, contrast=1.2, saturation=0.95, bloom=0.95, grain=1.2)),
    _g("hardtrance", "Hard Trance", (138, 150), ("#00d5ff", "#b04dff"),
       scenes=dict(lasers=1.4, corridor=1.1, horizon=1.0, crystal=1.1, temple=1.0, singularity=1.1, serpent=1.0,
                   attractor=0.6),
       palettes=("Neon Tokyo", "Aurora", "Acid", "Ultraviolet"),
       smooth=("Zoom blur", "Kaleido spin", "Particles", "Light burn"),
       cut=("Zoom blur", "Shutter", "Light burn"), drop=("Light burn", "Zoom blur"),
       bars=16, blend=8, cut_chance=0.4, flash=0.5,
       build_fx=dict(tunnel=0.5, trails=0.5, streaks=0.6), drop_fx=dict(punch=0.9, streaks=0.7, rgb=0.3),
       fill_fx=dict(kaleido=0.6, punch=0.7, stutter=0.55), fills=0.55, motion=0.7,
       look=dict(speed=1.25, intensity=1.12, contrast=1.1, saturation=1.25, bloom=1.35, grain=0.5)),
    _g("industrial", "Industrial", (130, 160), ("#ff4a14", "#a3a3a3"),
       scenes=dict(foundry=1.4, reactor=1.2, skull=1.2, bunker=1.2, ferrofluid=0.9, corridor=0.8, monoliths=0.6),
       palettes=("Crimson", "Ember", "Mercury", "Monochrome"),
       smooth=("Ink bleed", "Shutter", "Tile flip", "Glitch cut"),
       cut=("Glitch cut", "Shutter", "Tile flip"), drop=("Glitch cut", "Light burn"),
       bars=16, blend=4, cut_chance=0.75, flash=0.45,
       base_fx=dict(rgb=0.12), build_fx=dict(rgb=0.6, sort=0.4, crt=0.4), drop_fx=dict(glitch=0.8, punch=0.7, rgb=0.6),
       fill_fx=dict(glitch=0.7, stutter=0.7, crt=0.6, sort=0.5), fills=0.65, motion=0.5,
       look=dict(speed=1.05, intensity=1.15, contrast=1.3, saturation=1.0, bloom=0.9, grain=1.9, aberration=1.6)),
    _g("melodic", "Melodic · Progressive", (120, 128), ("#5b8cff", "#00c2a8"),
       scenes=dict(medusa=1.2, faces=1.0, bloom=1.2, crystal=1.1, temple=1.1, morph=1.0, attractor=1.0, horizon=0.9,
                   chrome=0.6, serpent=0.7),
       palettes=("Aurora", "Abyss", "Ultraviolet", "Ice", "Sunset"),
       smooth=("Crossfade", "Liquid", "Particles", "Luma melt", "Ink bleed"),
       cut=("Iris", "Zoom blur"), drop=("Light burn", "Particles"),
       bars=32, blend=24, cut_chance=0.08, flash=0.2,
       build_fx=dict(streaks=0.45, liquid=0.3, trails=0.35), drop_fx=dict(streaks=0.5, punch=0.3),
       fill_fx=dict(streaks=0.5, mirror=0.5), fills=0.25, motion=0.8,
       look=dict(speed=0.85, intensity=0.95, contrast=1.05, saturation=1.15, bloom=1.3, grain=0.6)),
    _g("dnb", "Drum & Bass", (170, 178), ("#9dff2e", "#00a878"),
       scenes=dict(corridor=1.2, lasers=1.1, serpent=1.1, skull=1.0, attractor=1.0, singularity=1.0, ferrofluid=0.9,
                   reactor=0.8, bunker=0.8),
       palettes=("Acid", "Neon Tokyo", "Crimson", "Emerald"),
       smooth=("Zoom blur", "Glitch cut", "Cube", "Shutter"),
       cut=("Glitch cut", "Shutter", "Zoom blur"), drop=("Glitch cut", "Zoom blur"),
       bars=16, blend=4, cut_chance=0.6, flash=0.4,
       build_fx=dict(rgb=0.5, tunnel=0.4), drop_fx=dict(glitch=0.5, punch=0.9, rgb=0.5),
       fill_fx=dict(stutter=0.8, glitch=0.5, mirror=0.5), fills=0.6, motion=0.7,
       look=dict(speed=1.2, intensity=1.15, contrast=1.18, saturation=1.2, bloom=1.05, grain=1.0)),
    _g("ambient", "Ambient · Warm-up", (70, 118), ("#3fd0c9", "#5a6bff"),
       scenes=dict(medusa=1.3, faces=1.1, bloom=1.2, horizon=1.1, cymatics=0.9, morph=1.0, attractor=0.9, monoliths=0.7),
       palettes=("Abyss", "Aurora", "Emerald", "Ice", "Gold Noir"),
       smooth=("Crossfade", "Liquid", "Luma melt", "Ink bleed", "Particles"),
       cut=("Crossfade",), drop=("Light burn",),
       bars=64, blend=32, cut_chance=0.0, flash=0.0,
       build_fx=dict(liquid=0.3), fill_fx=dict(liquid=0.4), fills=0.15, motion=1.0,
       look=dict(speed=0.6, intensity=0.8, contrast=1.04, saturation=1.12, bloom=1.4, grain=0.5, aberration=0.6)),
    _g("mix", "Mix total", (60, 200), ("#ff3d8b", "#5b8cff"),
       palettes=("Ultraviolet", "Neon Tokyo", "Sunset", "Aurora", "Ember", "Acid", "Abyss", "Crimson", "Toxic Rose"),
       smooth=("Crossfade", "Liquid", "Particles", "Kaleido spin", "Ink bleed", "Cube", "Luma melt", "Zoom blur"),
       cut=("Glitch cut", "Shutter", "Zoom blur", "Tile flip"), drop=("Light burn", "Glitch cut", "Zoom blur"),
       bars=16, blend=8, cut_chance=0.35, flash=0.35,
       build_fx=dict(trails=0.45, streaks=0.4, rgb=0.25), drop_fx=dict(punch=0.7, streaks=0.4),
       fill_fx=dict(kaleido=0.5, mirror=0.5, glitch=0.5, stutter=0.6, punch=0.5), fills=0.45, motion=0.6,
       look=dict(speed=1.0, intensity=1.05, contrast=1.12, saturation=1.15, bloom=1.1, grain=0.8)),
)}


def prune(genre, scenes, fx, transitions, palettes):
    """The genre without anything this build does not have.
    scenes: {name: Scene class}; the rest are collections of names."""
    def fxs(d):
        return {k: v for k, v in d.items() if k in fx}

    def trans(names):
        return tuple(n for n in names if n in transitions) or tuple(transitions[:1])

    pals = tuple(p for p in genre.palettes if p in palettes)
    presets = tuple(
        replace(p, fx=fxs(p.fx), params={k: v for k, v in p.params.items()
                                         if k in {q.key for q in scenes[p.scene].params}})
        for p in genre.presets if p.scene in scenes and p.palette in palettes)
    return replace(genre, scenes={k: v for k, v in genre.scenes.items() if k in scenes} if genre.scenes else {},
                   palettes=pals, smooth=trans(genre.smooth), cut=trans(genre.cut), drop=trans(genre.drop),
                   base_fx=fxs(genre.base_fx), build_fx=fxs(genre.build_fx), drop_fx=fxs(genre.drop_fx),
                   fill_fx=fxs(genre.fill_fx), presets=presets)
