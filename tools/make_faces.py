"""Cut every face out of a set of photos, aligned by the eyes, for the "faces" visual.

    python tools/make_faces.py caras-originales.zip          (or a folder of photos)
    python tools/make_faces.py fotos/ --out C:/ruta/caras     (default: <settings folder>/caras)
    python tools/make_faces.py caras.zip --eyes "photo1=590,612,775,620"   (eyes by hand, in photo pixels)

Each face becomes its own 512x512 JPG with the eyes always at the same place, so the
morph lines eyes up with eyes. Photos with several people give one file per face;
small faces in the background are skipped. Writes _revision.jpg next to them to check.

The photos are personal: they stay in the settings folder, never in the repository.
Needs OpenCV 4 and Pillow, only here: pip install "opencv-python-headless<5" pillow
"""
import argparse
import io
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nexum.project import config_dir  # noqa: E402

SIZE = 512
EYES = ((0.37, 0.42), (0.63, 0.42))      # where the eyes land, as a fraction of SIZE
SMALLEST = 0.45                          # faces narrower than this x the biggest in the photo are background
_cascade = lambda name: cv2.CascadeClassifier(cv2.data.haarcascades + name)  # noqa: E731
FACES = [_cascade("haarcascade_frontalface_alt2.xml"), _cascade("haarcascade_frontalface_default.xml")]
EYE = [_cascade("haarcascade_eye_tree_eyeglasses.xml"), _cascade("haarcascade_eye.xml")]


def photos(src):
    """(name, PIL image) of every photo in a zip or a folder."""
    src = Path(src)
    if src.suffix.lower() == ".zip":
        with zipfile.ZipFile(src) as z:
            for info in z.infolist():
                name = info.filename
                if not info.flag_bits & 0x800:           # names stored without the UTF-8 flag
                    try:
                        name = name.encode("cp437").decode("utf-8")
                    except UnicodeError:
                        pass
                if name.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                    yield Path(name).stem, Image.open(io.BytesIO(z.read(info)))
    else:
        for p in sorted(src.iterdir()):
            if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                yield p.stem, Image.open(p)


def detect(gray, neighbours=5):
    h, w = gray.shape
    least = max(40, int(min(h, w) * 0.07))
    for c in FACES:
        found = c.detectMultiScale(gray, 1.08, neighbours, minSize=(least, least))
        if len(found):
            return [tuple(map(int, f)) for f in found]
    return []


def confirmed(gray, box):
    """Both face detectors see a face here."""
    x, y, w, h = box
    pad = w // 4
    roi = gray[max(0, y - pad):y + h + pad, max(0, x - pad):x + w + pad]
    return all(len(c.detectMultiScale(roi, 1.08, 4, minSize=(int(w * .7),) * 2)) for c in FACES)


def eyes(gray, box):
    """Centres of the two eyes inside a face box, or None."""
    x, y, w, h = box
    roi = gray[y + int(h * .18):y + int(h * .58), x:x + w]
    for c in EYE:
        found = c.detectMultiScale(roi, 1.05, 4, minSize=(max(8, w // 10),) * 2, maxSize=(w // 3,) * 2)
        pts = sorted(((x + ex + ew / 2, y + int(h * .18) + ey + eh / 2) for ex, ey, ew, eh in found))
        best = None
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                (ax, ay), (bx, by) = pts[i], pts[j]
                d = bx - ax
                if 0.25 * w < d < 0.65 * w and abs(by - ay) < 0.25 * d and (ax < x + w / 2 < bx):
                    score = abs((ax + bx) / 2 - (x + w / 2)) + abs(by - ay)
                    if best is None or score < best[0]:
                        best = (score, (ax, ay), (bx, by))
        if best:
            return best[1], best[2]
    return None


ANGLES = (0, -15, 15, -30, 30, -45, 45)


def find_faces(gray, angles=ANGLES, neighbours=5):
    """[((left eye, right eye), how)] of the main faces, left to right, in photo coordinates.
    Haar cascades only see upright faces, so the photo is also searched turned by ANGLES."""
    h, w = gray.shape
    cands = []                                        # (eye pair, face width, found eyes, |angle|)
    for ang in angles:
        m = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
        cos, sin = abs(m[0, 0]), abs(m[0, 1])
        nw, nh = int(h * sin + w * cos), int(h * cos + w * sin)
        m[0, 2] += nw / 2 - w / 2
        m[1, 2] += nh / 2 - h / 2
        img = cv2.warpAffine(gray, m, (nw, nh)) if ang else gray
        back = cv2.invertAffineTransform(m)
        for box in detect(img, neighbours):
            found = eyes(img, box)
            # turned photos make false faces: both detectors must agree there
            if ang and not confirmed(img, box):
                continue
            x, y, bw, bh = box
            pair = found or ((x + .32 * bw, y + .40 * bh), (x + .68 * bw, y + .40 * bh))
            pts = sorted(tuple(back @ np.array([px, py, 1.0])) for px, py in pair)
            cands.append((tuple(pts), bw, found is not None, abs(ang)))
    if any(c[3] == 0 or c[2] for c in cands):       # a turned face without eyes only when nothing better
        cands = [c for c in cands if c[3] == 0 or c[2]]
    # one candidate per face: best = eyes found, then least turned
    cands.sort(key=lambda c: (not c[2], c[3]))
    faces = []
    for c in cands:
        (l, r), mid = c[0], np.mean(c[0], axis=0)
        d = np.hypot(r[0] - l[0], r[1] - l[1])
        if all(np.hypot(*(mid - np.mean(f[0], axis=0))) > 0.8 * d for f in faces):
            faces.append(c)
    if not faces:
        return []
    widest = max(f[1] for f in faces)
    faces = [f for f in faces if f[1] >= SMALLEST * widest]
    faces.sort(key=lambda f: np.mean(f[0], axis=0)[0])
    return [(f[0], ("eyes" if f[2] else "box") + (f" turned {f[3]}" if f[3] else "")) for f in faces]


def align(rgb, left, right):
    """Similarity transform putting the eyes on EYES, then crop SIZE x SIZE."""
    (lx, ly), (rx, ry) = left, right
    (tlx, tly), (trx, try_) = ((u * SIZE, v * SIZE) for u, v in EYES)
    src_v, dst_v = complex(rx - lx, ry - ly), complex(trx - tlx, try_ - tly)
    k = dst_v / src_v                                   # rotation and scale as one complex number
    a, b = k.real, k.imag
    t = complex(tlx, tly) - k * complex(lx, ly)
    m = np.array([[a, -b, t.real], [b, a, t.imag]], np.float32)
    return cv2.warpAffine(rgb, m, (SIZE, SIZE), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT101)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="zip or folder with the photos")
    ap.add_argument("--out", type=Path, default=None, help="where to write the faces")
    ap.add_argument("--eyes", action="append", default=[], metavar="NAME=X1,Y1,X2,Y2",
                    help="eye centres by hand for a photo the detector misses (repeatable)")
    args = ap.parse_args()
    manual = {}
    for item in args.eyes:
        key, nums = item.split("=")
        x1, y1, x2, y2 = map(float, nums.split(","))
        manual[key.strip()] = ((x1, y1), (x2, y2))
    out = args.out or config_dir() / "caras"
    out.mkdir(parents=True, exist_ok=True)
    made, report = [], []
    for name, im in photos(args.source):
        im = ImageOps.exif_transpose(im).convert("RGB")
        full = im.width
        im.thumbnail((2000, 2000))
        k = im.width / full
        rgb = np.asarray(im)
        gray = cv2.equalizeHist(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY))
        if name in manual:
            found = [(tuple((x * k, y * k) for x, y in manual[name]), "by hand")]
        else:
            found = find_faces(gray) or find_faces(gray, (-25, -20, -10, 10, 20, 25), 3)   # finer second look
        if not found:
            report.append(f"{name}: no face found")
            continue
        for i, (pair, how) in enumerate(found):
            face = align(rgb, *pair)
            fname = f"{name}{f' {i + 1}' if len(found) > 1 else ''}.jpg"
            Image.fromarray(face).save(out / fname, quality=92)
            made.append((fname, face))
            report.append(f"{fname}: {how}")
    if made:                                            # a sheet to check the crops at a glance
        cols = 6
        sheet = Image.new("RGB", (cols * 170, (len(made) + cols - 1) // cols * 190), "white")
        d = ImageDraw.Draw(sheet)
        for i, (fname, face) in enumerate(made):
            x, y = i % cols * 170, i // cols * 190
            sheet.paste(Image.fromarray(face).resize((160, 160)), (x + 5, y + 5))
            d.text((x + 5, y + 168), fname[:26], fill="black")
        sheet.save(out / "_revision.jpg", quality=85)
    print("\n".join(report))
    print(f"\n{len(made)} faces in {out}")


if __name__ == "__main__":
    main()
