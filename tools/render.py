"""Headless renderer: judge visuals without a screen or a sound card.

  python tools/render.py SCENE --at 3,10,17.9,20 --out shots/       stills + contact sheet
  python tools/render.py SCENE --video 0:8 --fps 30 --out shots/    mp4
  python tools/render.py SCENE --bench                              ms/frame
Options: --size 960x540 --palette NAME --param height=0.9,wire=0 --warmup 1.0
         --projector --fx name=0.5,... --transition other_scene:NAME
Demo track: 0-8 s groove, 8-14 breakdown, 14-18 build-up, 18 = DROP, 18-32 peak.
"""
import argparse
import math
import subprocess
import sys
import time
from pathlib import Path

import moderngl
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vj_visuals.audio.demo import DemoTrack  # noqa: E402
from vj_visuals.core.engine import Engine  # noqa: E402


def grab(engine):
    w, h = engine.size
    raw = engine.output.fbo.read(components=3, alignment=1)
    return np.frombuffer(raw, "u1").reshape(h, w, 3)[::-1]


def pairs(s):
    return {k: float(v) for k, v in (kv.split("=") for kv in s.split(","))} if s else {}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("--at", default="3,10,17.5,20.05")
    ap.add_argument("--video")
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--size", default="960x540")
    ap.add_argument("--palette")
    ap.add_argument("--param", default="")
    ap.add_argument("--fx", default="")
    ap.add_argument("--transition")
    ap.add_argument("--warmup", type=float, default=1.0)
    ap.add_argument("--projector", action="store_true")
    ap.add_argument("--bench", action="store_true")
    ap.add_argument("--out", default="shots")
    args = ap.parse_args()

    ctx = moderngl.create_context(standalone=True, backend="egl") if sys.platform == "linux" \
        else moderngl.create_context(standalone=True)
    size = tuple(int(x) for x in args.size.split("x"))
    engine = Engine(ctx, size)
    s = engine.load(args.scene)
    if s is None:
        sys.exit(engine.broken.get(args.scene, "unknown scene"))
    engine.set_palette(args.palette or (s.palettes[0] if s.palettes else "Ultraviolet"), instant=True)
    s.values.update(pairs(args.param))
    for k, v in s.values.items():
        setattr(s.p, k, v)
    if args.projector:
        engine.settings.projector = 1.0
    for k, v in pairs(args.fx).items():
        engine.fx.set(k, v)
    engine.go(args.scene)
    track, out = DemoTrack(), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    def step(t, dt):
        engine.render(track.frame(t, dt))
        if args.scene in engine.broken:
            sys.exit(engine.broken[args.scene])

    def warm(t0):
        n = max(1, int(args.warmup * 30))
        engine.flow = t0 * 0.8
        for i in range(n):
            step(max(0.0, t0 - (n - i) / 30), 1 / 30)

    if args.bench:
        warm(2)
        ctx.finish()
        t = time.perf_counter()
        for i in range(10):
            step(2 + i / 60, 1 / 60)
        ctx.finish()
        print(f"{args.scene}: {(time.perf_counter() - t) * 100:.0f} ms/frame here (software GL)")
    elif args.video:
        a, b = (float(x) for x in args.video.split(":"))
        path = out / f"{args.scene}.mp4"
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                               f"{size[0]}x{size[1]}", "-r", str(args.fps), "-i", "-", "-c:v", "libx264", "-crf", "18",
                               "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)
        warm(a)
        n = int((b - a) * args.fps)
        other = args.transition.split(":") if args.transition else None
        for i in range(n):
            if other and i == n // 3:
                engine.go(other[0], other[1], seconds=(b - a) / 3)
            step(a + i / args.fps, 1 / args.fps)
            ff.stdin.write(grab(engine).tobytes())
        ff.stdin.close()
        ff.wait()
        print(path)
    else:
        times = [float(x) for x in args.at.split(",")]
        imgs = []
        for t in times:
            if args.transition:
                other = args.transition.split(":")
                warm(t)
                engine.go(other[0], other[1], seconds=1.0)
                for i in range(15):
                    step(t + i / 30, 1 / 30)
            else:
                warm(t)
            step(t, 1 / 30)
            img = Image.fromarray(grab(engine))
            img.save(out / f"{args.scene}_{t:g}.png")
            imgs.append(img)
        cols = min(2, len(imgs))
        rows = math.ceil(len(imgs) / cols)
        sheet = Image.new("RGB", (size[0] * cols, size[1] * rows))
        for i, im in enumerate(imgs):
            sheet.paste(im, (i % cols * size[0], i // cols * size[1]))
        sheet.save(out / f"{args.scene}_sheet.png")
        print(out / f"{args.scene}_sheet.png")


if __name__ == "__main__":
    main()
