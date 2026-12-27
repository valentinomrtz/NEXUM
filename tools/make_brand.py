"""Build the icons and logo the program uses from brand/NexumLogo.png.

    python tools/make_brand.py

Writes
  brand/nexum.ico           the .exe icon (taskbar, Explorer, shortcuts), 16-256 px
  brand/nexum-icon.png      the same at 256 px, for the README
  nexum/assets/brand.npz    window icons (RGBA) and the mark / full logo as alpha masks,
                            so the program itself needs no image library

Small icons use a square crop on the N (it reads at 16 px); 128 px and up show the
whole mark with its orbit. Needs Pillow, only here.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "brand" / "NexumLogo.png"
MARK = (255, 278, 1001, 690)          # N and its orbit, with the glow
TIGHT = (390, 210, 870, 690)          # square on the N, orbit clipped
LOGO = (120, 278, 1134, 872)          # mark and the NEXUM wordmark
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def icon(src, size):
    box, pad = (TIGHT, 0.02) if size <= 64 else (MARK, 0.06)
    crop = src.crop(box)
    s = size * 4                                      # draw big, then shrink: smooth corners
    canvas = Image.new("RGB", (s, s), (0, 0, 0))
    k = s * (1 - 2 * pad) / max(crop.size)
    c = crop.resize((max(1, round(crop.width * k)), max(1, round(crop.height * k))), Image.LANCZOS)
    canvas.paste(c, ((s - c.width) // 2, (s - c.height) // 2))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, s - 1, s - 1), radius=round(s * 0.22), fill=255)
    out = canvas.convert("RGBA")
    out.putalpha(mask)
    return out.resize((size, size), Image.LANCZOS)


def alpha(src, box, height):
    """White-on-black artwork as a coverage mask, `height` px tall."""
    g = src.crop(box).convert("L")
    g = g.resize((round(g.width * height / g.height), height), Image.LANCZOS)
    return np.asarray(g, np.uint8)


def main():
    src = Image.open(SRC).convert("RGB")
    icons = {s: icon(src, s) for s in SIZES}
    icons[256].save(ROOT / "brand" / "nexum-icon.png")
    icons[256].save(ROOT / "brand" / "nexum.ico", sizes=[(s, s) for s in SIZES],
                    append_images=[icons[s] for s in SIZES[:-1]])
    np.savez_compressed(ROOT / "nexum" / "assets" / "brand.npz",
                        **{f"icon{s}": np.asarray(icons[s], np.uint8) for s in (16, 32, 48, 64, 128, 256)},
                        mark=alpha(src, MARK, 128), logo=alpha(src, LOGO, 320))
    print("brand/nexum.ico, brand/nexum-icon.png, nexum/assets/brand.npz")


if __name__ == "__main__":
    main()
