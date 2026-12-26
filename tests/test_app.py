"""Logic of the app that needs no GPU, window, sound card or MIDI device."""
import json
import random

import numpy as np
import pytest

from vj_visuals import genres
from vj_visuals.audio.demo import DemoTrack
from vj_visuals.audio.frame import AudioFrame
from vj_visuals.autopilot import CAP, Autopilot, SceneInfo
from vj_visuals.core.fx import FX
from vj_visuals.core.palette import PALETTES
from vj_visuals.core.transitions import Transitions
from vj_visuals.midi import MidiHub, device_name, parse
from vj_visuals.output import SQUARE, Governor, cadence, convex, homography
from vj_visuals.project import DEFAULTS, Project
from vj_visuals.scenes import load_all
from vj_visuals.ui.controls import HOLD, KNOB, TOGGLE, TRIGGER, Control
from vj_visuals.ui.strings import EN, ES, NAMES_ES

SCENES = {n: SceneInfo(n, c, e, ("Ember", "Abyss", "Ice"), (("a", 0.0, 1.0), ("b", 0.0, 1.0))) for n, c, e in (
    ("calm1", "Liquid", (0.0, 0.4)), ("calm2", "Worlds", (0.0, 0.5)), ("mid1", "Models", (0.2, 0.8)),
    ("mid2", "Worlds", (0.3, 0.8)), ("mid3", "Particles", (0.2, 0.9)), ("hot1", "Models", (0.6, 1.0)),
    ("hot2", "Abstract", (0.7, 1.0)))}


def pilot(**kw):
    p = Autopilot(dict(SCENES), rng=random.Random(4), **kw)
    p.launched("mid1", None, 0.5)
    return p


def play(p, seconds, start=0.0, track=None, fps=30):
    """Run the demo track; returns [(time, Cue)]."""
    track, out = track or DemoTrack(), []
    for i in range(int(seconds * fps)):
        t = start + i / fps
        cue = p.update(track.frame(t, 1 / fps))
        if cue:
            out.append((t, cue))
            if cue.scene:
                p.launched(cue.scene, cue.palette, 0.5)
    return out


# -- autopilot ---------------------------------------------------------------------------
def test_drop_gets_a_hard_intense_change():
    cues = play(pilot(), 24)
    drop = [(t, c) for t, c in cues if c.reason == "drop"]
    assert len(drop) == 1 and 17.9 < drop[0][0] < 18.4
    cue = drop[0][1]
    assert SCENES[cue.scene].energy[1] >= 0.75 and cue.beats <= 1 and cue.transition in genres.GENRES["mix"].drop
    assert 0 < cue.flash <= 0.6


def test_no_change_during_the_build_up():
    assert not [c for t, c in play(pilot(bars=8), 20) if 15.5 < t < 17.9 and c.scene]


def test_changes_land_on_phrases():
    p, cues = pilot(bars=16), []
    for i in range(int(130 * 30)):                       # steady groove, 128 bpm
        t = i / 30
        beats = t * 128 / 60
        a = AudioFrame(time=t, dt=1 / 30, bpm=128, energy=0.6, signal=True, bar_phase=beats / 4 % 1,
                       phrase_phase=beats / 64 % 1, beat_count=int(beats))
        c = p.update(a)
        if c and c.scene:
            cues.append(beats / 4)
            p.launched(c.scene, c.palette, 0.6)
    assert len(cues) >= 3
    assert all(min(b % 16, 16 - b % 16) < 0.1 for b in cues)


def test_no_repeats_and_no_excluded_scenes():
    p = pilot(exclude={"mid2"})
    seen = []
    for _ in range(60):
        c = p.cue("smooth", 0.55)
        p.launched(c.scene, c.palette, 0.55)
        seen.append(c.scene)
    assert "mid2" not in seen
    assert all(a != b for a, b in zip(seen, seen[1:]))
    assert len(set(seen)) >= 3


def test_heavy_scenes_wait_for_energy():
    p = pilot()
    assert all(p.choose(0.2) not in ("hot1", "hot2") for _ in range(50))
    assert any(p.choose(0.95) in ("hot1", "hot2") for _ in range(20))


def test_hold_and_disabled():
    assert not [c for _t, c in play(pilot(hold=True), 60) if c.scene]
    p = pilot(enabled=False)
    assert not play(p, 60) and p.fx() == {} and p.modulated("mid1", {"a": 0.3}) == {"a": 0.3}


def test_tension_rises_and_is_released():
    for g in genres.GENRES.values():
        p = pilot(genre=g)
        play(p, 17.8)
        assert p.tension > 0.6 and p.fx()
        play(p, 1.2, start=17.8)
        assert p.tension < 0.1


def test_automatic_values_are_bounded():
    for g in genres.GENRES.values():
        p = pilot(genre=g, modulate=1.0)
        track = DemoTrack()
        for i in range(40 * 20):
            p.update(track.frame(i / 20, 1 / 20))
            for k, v in p.fx().items():
                assert 0 <= v <= CAP.get(k, 1.0)
            m = p.modulated("mid1", {"a": 0.95, "b": 0.0, "other": 0.4})
            assert 0 <= m["a"] <= 1 and 0 <= m["b"] <= 1 and m["other"] == 0.4


def test_one_scene_or_none_never_crashes():
    p = Autopilot({"calm1": SCENES["calm1"]})
    p.launched("calm1")
    play(p, 40)
    play(Autopilot({}), 40)


def test_silence_still_moves_on():
    p, n = pilot(bars=8), 0
    for i in range(30 * 60):
        t = i / 30
        c = p.update(AudioFrame(time=t, dt=1 / 30, bpm=120, signal=False, bar_phase=t / 2 % 1, phrase_phase=t / 32 % 1))
        if c and c.scene:
            n += 1
            p.launched(c.scene, None, 0.0)
    assert 1 <= n <= 6


# -- genres and presets ----------------------------------------------------------------------
def test_genres_reference_real_things():
    scenes, fx = load_all(), {d.key for d in FX}
    assert len(genres.GENRES) == 8 and sum(len(g.presets) for g in genres.GENRES.values()) >= 30
    for g in genres.GENRES.values():
        assert set(g.scenes) <= set(scenes), g.key
        assert g.palettes and set(g.palettes) <= set(PALETTES), g.key
        assert set(g.smooth) | set(g.cut) | set(g.drop) <= set(Transitions.NAMES), g.key
        for table in (g.base_fx, g.build_fx, g.drop_fx, g.fill_fx):
            assert set(table) <= fx and all(0 <= v <= 1 for v in table.values()), g.key
            assert not {"strobe", "invert"} & set(table), "automatic flashes go through App.flash"
        assert set(g.look) <= set(DEFAULTS["look"]) and g.flash <= 0.6
        assert len(g.presets) == 4 and len({p.name for p in g.presets}) == 4
        for p in g.presets:
            assert p.scene in scenes, f"{g.key}/{p.name}: no scene {p.scene}"
            ranges = {q.key: (q.lo, q.hi) for q in scenes[p.scene].params}
            assert set(p.params) <= set(ranges), f"{g.key}/{p.name}: {set(p.params) - set(ranges)}"
            assert all(ranges[k][0] <= v <= ranges[k][1] for k, v in p.params.items()), p.name
            assert p.palette in PALETTES and set(p.fx) <= fx and set(p.look) <= set(DEFAULTS["look"]), p.name


def test_prune_skips_what_is_missing():
    g = genres.prune(genres.GENRES["techno"], {}, set(), ("Crossfade",), ("Mercury",))
    assert not g.presets and not g.scenes and not g.build_fx and g.palettes == ("Mercury",)
    assert g.smooth == g.drop == ("Crossfade",)


# -- project file ------------------------------------------------------------------------------
def test_project_round_trip(tmp_path):
    f = tmp_path / "p.json"
    p = Project(f)
    p["genre"] = "house"
    p["looks"].append(dict(name="Año nuevo", scene="skull", params={"a": 1}))
    p["midi"]["maps"]["nano"] = {"cc:0:1": "master"}
    p.save()
    q = Project(f)
    assert q["genre"] == "house" and q["looks"][0]["name"] == "Año nuevo" and q["midi"]["maps"]["nano"] == {"cc:0:1": "master"}
    assert not list(tmp_path.glob("*.tmp"))


@pytest.mark.parametrize("text", ["", "{", "[]", "null", '{"look": 3, "output": {"corners": [1, 2]}}',
                                  '{"master": NaN, "looks": [1, {"name": 2}], "midi": {"maps": {"x": 4}}, "junk": 1}',
                                  '{"output": {"corners": [[0, "a"], [1, 0], [1, 1], [0, 1]]}, "params": {"s": {"k": "v"}}}'])
def test_project_survives_damage(tmp_path, text):
    f = tmp_path / "p.json"
    f.write_text(text, encoding="utf-8")
    d = Project(f).data
    assert set(d) == set(DEFAULTS) and d["output"]["corners"] == DEFAULTS["output"]["corners"]
    assert d["master"] == 1.0 and d["looks"] == [] and not d["midi"]["maps"]
    json.dumps(d)


def test_project_falls_back_to_the_backup(tmp_path):
    f = tmp_path / "p.json"
    p = Project(f)
    p["genre"] = "dnb"
    p.save()
    p.save()
    f.write_text("oops", encoding="utf-8")
    assert Project(f)["genre"] == "dnb"


# -- output ----------------------------------------------------------------------------------------
def test_homography_maps_corners():
    corners = [[0.05, 0.1], [0.9, 0.0], [1.0, 0.95], [0.0, 1.0]]
    h = homography(corners)
    for (u, v), (x, y) in zip(SQUARE, corners):
        q = h @ [x, y, 1]
        assert np.allclose(q[:2] / q[2], (u, v)) and q[2] > 0
    assert np.allclose(homography(SQUARE), np.eye(3)) and convex(corners)
    assert not convex([[0, 0], [1, 1], [1, 0], [0, 1]])


def test_governor_drops_fast_climbs_slowly_and_backs_off():
    g = Governor(60)
    g.set_scene("a")

    def run(seconds, cost):                  # GPU cost at full quality, scales with pixels
        for _ in range(int(seconds * 60)):
            gpu = cost * g.quality ** 2
            g.update(1 / 60, gpu, max(1 / 60, gpu))
        return g.quality
    assert run(3, 0.008) == 1.0
    low = run(6, 0.024)
    assert low <= 0.85 and low ** 2 * 0.024 < 1 / 60
    history = []
    for _ in range(120):
        history.append(run(1, 0.024))
    assert sum(a != b for a, b in zip(history, history[1:])) <= 6       # no seesaw
    g.set_scene("b")
    assert g.quality == 1.0
    g.set_scene("a")
    assert g.quality <= 0.85                                            # remembered
    assert run(400, 0.004) == 1.0


# -- midi ----------------------------------------------------------------------------------------------
def hub(**controls):
    store = dict(knob=0.5, sw=False, fx=0.0, n=0)
    cs = dict(
        knob=Control("knob", "", KNOB, lambda: store["knob"], lambda v: store.update(knob=v)),
        sw=Control("sw", "", TOGGLE, lambda: store["sw"], lambda v: store.update(sw=v)),
        fx=Control("fx", "", HOLD, lambda: store["fx"], lambda v: store.update(fx=v), amount=lambda: 0.7),
        go=Control("go", "", TRIGGER, set=lambda v: store.update(n=store["n"] + 1)))
    return MidiHub(cs, {"takeover": True, "maps": {}}), store


def test_midi_parsing():
    assert parse([0xB2, 21, 127]) == ("cc:2:21", 1.0, False)
    assert parse([0x90, 36, 0]) == ("note:0:36", 0.0, True)
    assert parse([0xF8]) is None and parse([0xE0, 0, 64])[1] == pytest.approx(0.5, abs=0.01)
    assert device_name("nanoKONTROL2 1") == device_name("nanoKONTROL2 4") == "nanoKONTROL2"
    assert device_name("Launchpad Mini:Launchpad Mini MIDI 1 24:0") == "Launchpad Mini:Launchpad Mini MIDI 1"


def test_midi_learn_and_soft_takeover():
    m, s = hub()
    m.learning = "knob"
    m.feed("dev", [0xB0, 5, 10])
    assert m.learning is None and s["knob"] == 0.5 and m.ghost["knob"] == pytest.approx(10 / 127)
    m.feed("dev", [0xB0, 5, 40])
    assert s["knob"] == 0.5
    m.feed("dev", [0xB0, 5, 70])                       # crossed 0.5: takes over
    assert s["knob"] == pytest.approx(70 / 127) and "knob" not in m.ghost
    m.feed("dev", [0xB0, 5, 120])                      # and follows from then on, fast moves too
    assert s["knob"] == pytest.approx(120 / 127)
    s["knob"] = 0.1                                    # moved on screen: the knob lets go again
    m.feed("dev", [0xB0, 5, 118])
    assert s["knob"] == 0.1


def test_midi_buttons():
    m, s = hub()
    m.settings["maps"]["d"] = {"note:0:1": "sw", "note:0:2": "fx", "note:0:3": "go", "cc:0:9": "sw"}
    m.feed("d", [0x90, 1, 100])
    m.feed("d", [0x80, 1, 0])
    assert s["sw"] is True
    m.feed("d", [0x90, 2, 100])
    assert s["fx"] == 0.7
    m.feed("d", [0x90, 2, 0])
    assert s["fx"] == 0.0
    m.feed("d", [0x90, 3, 1])
    assert s["n"] == 1
    for v in (0, 90, 127, 100, 0):                     # a CC button toggles once per press
        m.feed("d", [0xB0, 9, v])
    assert s["sw"] is False
    m.unbind("sw")
    assert not m.bindings("sw") and m.bindings("fx")


# -- text ------------------------------------------------------------------------------------------------
def test_strings():
    assert set(EN) <= set(ES)
    assert all(x.count("{") == ES[k].count("{") for k, x in EN.items())
    for d in FX:
        assert d.label in NAMES_ES, d.label
    for t in Transitions.NAMES:
        assert t in NAMES_ES, t


def test_scene_names_are_translated():
    missing = {x for c in load_all().values() for x in (c.label, c.category, *(p.label for p in c.params))} - set(NAMES_ES)
    assert not missing - {"Medusa", "Reactor"}


def test_governor_ignores_a_busy_cpu():
    g = Governor(60)
    g.set_scene("a")
    for _ in range(600):
        g.update(1 / 30, 0.004, 1 / 30)
    assert g.quality == 1.0


def test_genre_can_change_in_the_middle_of_anything():
    p, track, rng = pilot(), DemoTrack(), random.Random(1)
    for i in range(30 * 120):
        c = p.update(track.frame(i / 30, 1 / 30))
        if c and c.scene:
            p.launched(c.scene, c.palette, 0.5)
        if i % 17 == 0:
            p.genre = rng.choice(list(genres.GENRES.values()))
        p.fx()


def test_governor_reports_a_gpu_that_is_too_slow():
    g = Governor(60)
    g.set_scene("a")
    for _ in range(60 * 20):
        g.update(1 / 60, 0.030, 0.030)                 # even the lowest level takes 30 ms
    assert g.quality == Governor.LEVELS[-1] and g.exhausted
    g.rescale(1.5)                                     # 1080p -> 720p: about the same pixels
    assert not g.exhausted and 0.42 <= g.quality <= 0.35 * 1.5
    g.levels["b"] = 0
    g.rescale(1.5)
    assert g.levels["b"] == 0


@pytest.mark.parametrize("refresh,interval,fps", [(60, 1, 60), (59, 1, 59), (75, 1, 75), (120, 2, 60), (144, 2, 72),
                                                  (165, 2, 82.5), (240, 4, 60), (50, 1, 50)])
def test_cadence_never_falls_under_60(refresh, interval, fps):
    assert cadence(refresh, 60) == (interval, fps)


def test_settings_of_the_preview_are_kept(tmp_path):
    (tmp_path / "previa.json").write_text(json.dumps(dict(source="ddj", tone=dict(bass=2.0, junk=1), res="1600x900")))
    p = Project(tmp_path / "p.json")
    assert p["audio"]["source"] == "ddj" and p["audio"]["tone"] == dict(overall=1.0, bass=2.0, mid=1.0, high=1.0)
    (tmp_path / "previa.json").write_text("[]")
    assert Project(tmp_path / "p.json")["audio"] == DEFAULTS["audio"]
