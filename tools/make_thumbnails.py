"""Render the 480x270 JPG thumbnail of every scene into vj_visuals/assets/thumbs.

  python tools/make_thumbnails.py [scene ...] [--at 19.2] [--only-missing]
"""
import argparse
import sys
import time
from pathlib import Path

import moderngl
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vj_visuals.audio.demo import DemoTrack  # noqa: E402
from vj_visuals.core.engine import Engine  # noqa: E402
from vj_visuals.ui.theme import THUMBS  # noqa: E402

SIZE = (960, 540)                 # rendered at twice the size, for clean edges


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenes", nargs="*")
    ap.add_argument("--at", type=float, default=19.2, help="second of the demo track (18 = drop)")
    ap.add_argument("--warmup", type=float, default=2.0, help="seconds simulated before the picture")
    ap.add_argument("--palette", help="instead of the scene's first palette")
    ap.add_argument("--only-missing", action="store_true")
    ap.add_argument("--out", type=Path, default=THUMBS)
    args = ap.parse_args()
    ctx = moderngl.create_context(standalone=True, **({"backend": "egl"} if sys.platform == "linux" else {}))
    engine, track = Engine(ctx, SIZE), DemoTrack()
    engine.settings.grain = 0.3
    args.out.mkdir(parents=True, exist_ok=True)
    names = args.scenes or list(engine.classes)
    failed = [n for n in names if n not in engine.classes]
    for name in names:
        path = args.out / f"{name}.jpg"
        if name in failed or (args.only_missing and path.exists()):
            continue
        t = time.perf_counter()
        if engine.load(name) is None:
            failed.append(name)
            continue
        pal = engine.classes[name].palettes
        engine.set_palette(args.palette or (pal[0] if pal else "Ultraviolet"), instant=True)
        engine.go(name, seconds=0)
        n = int(args.warmup * 30)
        engine.flow = args.at * 0.8
        for i in range(n + 1):
            engine.render(track.frame(args.at - (n - i) / 30, 1 / 30))
            if name in engine.broken:
                break
        if name in engine.broken:
            failed.append(name)
            continue
        raw = engine.output.fbo.read(components=3, alignment=1)
        im = Image.frombytes("RGB", SIZE, raw).transpose(Image.FLIP_TOP_BOTTOM).resize((480, 270), Image.LANCZOS)
        im.save(path, quality=88, optimize=True)
        print(f"{name}: {path.stat().st_size // 1024} kB, {time.perf_counter() - t:.0f} s")
        engine.instances.pop(name)
    if failed:
        sys.exit("failed: " + ", ".join(failed))


if __name__ == "__main__":
    main()
