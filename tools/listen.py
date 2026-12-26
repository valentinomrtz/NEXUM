"""Console meter to check what the program hears.

    python tools/listen.py              follow the music (what the show does)
    python tools/listen.py --list       show every device that can be heard
    python tools/listen.py --source 2   listen to one of them
"""
import argparse
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vj_visuals.audio.analyzer import Analyzer  # noqa: E402
from vj_visuals.audio.capture import AudioInput  # noqa: E402


def bar(value, width=8):
    n = round(max(0.0, min(1.0, value)) * width)
    return "#" * n + "." * (width - n)


def hit(name, value):
    return name if value > 0.35 else " " * len(name)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="list the devices and exit")
    ap.add_argument("--source", type=int, metavar="N", help="number from --list (default: automatic)")
    ap.add_argument("--seconds", type=float, default=0, help="stop after this long")
    args = ap.parse_args()

    sources = AudioInput.sources() if args.list or args.source is not None else []
    if args.list:
        for i, s in enumerate(sources):
            print(f"{i:3d}  {s.kind:6s}  {s.name}{'   <- default' if s.is_default else ''}")
        if not sources:
            print("No audio devices found.")
        return
    if args.source is not None and not 0 <= args.source < len(sources):
        ap.error(f"--source must be one of the {len(sources)} devices shown by --list")

    width = shutil.get_terminal_size().columns - 1
    audio = AudioInput()
    audio.open(None if args.source is None else sources[args.source].id)
    analyzer, status = Analyzer(audio.samplerate), None
    start = last = time.monotonic()
    shown = 0.0
    print("Ctrl+C to stop\n")
    try:
        while not args.seconds or last - start < args.seconds:
            now = time.monotonic()
            analyzer.push(audio.read())
            f = analyzer.frame(now, now - last)
            last = now
            if audio.status != status:
                status = audio.status
                print(f"\r{status:{width}s}")
            if now - shown > 0.05:
                shown = now
                beat = "".join("O" if i == f.beat_count % 4 else "-" for i in range(4))
                line = (f"in {bar(audio.rms * 3)}  bass {bar(f.bass)} mid {bar(f.mid)} high {bar(f.high)}  "
                        f"{f.bpm:6.1f} bpm {beat}  {hit('KICK', f.kick)} {hit('SNARE', f.snare)} {hit('HAT', f.hat)}  "
                        f"energy {bar(f.energy, 5)} build {bar(f.buildup, 5)} {hit('DROP!', f.drop)}")
                print("\r" + line[:width], end="", flush=True)
            time.sleep(1 / 60)
    except KeyboardInterrupt:
        pass
    finally:
        audio.close()
        print()


if __name__ == "__main__":
    main()
