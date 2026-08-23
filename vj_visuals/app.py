"""Standalone desktop app: connects to the system's audio (sound card
loopback, or a microphone/line-in device) and renders real-time,
audio-reactive visuals in a native window."""
import argparse
import sys

import pygame

from .analyzer import AudioAnalyzer
from .audio_capture import AudioCapture
from .hud import Hud
from .visuals import MODES, VisualRenderer


def _find_by_name(devices, needle):
    needle = needle.lower()
    for d in devices:
        if needle in d.name.lower():
            return d
    raise SystemExit(f'No device matching "{needle}". Run --list-devices to see options.')


def print_devices():
    try:
        print("Speakers (use with --source system --device \"<name>\"):")
        default_id = AudioCapture.default_speaker().id
        for s in AudioCapture.list_speakers():
            default = "  [default]" if getattr(s, "id", None) == default_id else ""
            print(f"  - {s.name}{default}")

        print('\nMicrophones / inputs (use with --source mic --device "<name>"):')
        for m in AudioCapture.list_microphones(include_loopback=True):
            tag = "  [loopback]" if getattr(m, "isloopback", False) else ""
            print(f"  - {m.name}{tag}")
    except Exception as exc:
        print(f"Could not query audio devices: {exc}", file=sys.stderr)
        raise SystemExit(1)


def build_capture(args):
    capture = AudioCapture(samplerate=44100, blocksize=1024)
    try:
        if args.source == "system":
            speaker = _find_by_name(AudioCapture.list_speakers(), args.device) if args.device else None
            capture.open_loopback(speaker)
        else:
            mic = _find_by_name(AudioCapture.list_microphones(), args.device) if args.device else None
            capture.open_microphone(mic)
    except Exception as exc:
        print(f"Could not open audio source: {exc}", file=sys.stderr)
        print(
            "\nOn macOS, system-audio loopback isn't allowed by the OS. "
            'Install a virtual device (e.g. BlackHole) and run with '
            '--source mic --device "BlackHole" instead.',
            file=sys.stderr,
        )
        raise SystemExit(1)
    return capture


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="vj-visuals",
        description="Real-time, audio-reactive VJ visuals driven by whatever is playing on this PC.",
    )
    parser.add_argument("--list-devices", action="store_true", help="List audio devices and exit.")
    parser.add_argument(
        "--source", choices=["system", "mic"], default="system",
        help="'system' = loopback capture of the sound card's output (default). "
             "'mic' = a regular input device (mic, line-in, or a virtual loopback input).",
    )
    parser.add_argument("--device", type=str, default=None, help="Substring to match a device name.")
    parser.add_argument("--mode", choices=MODES, default="bars", help="Initial visual mode.")
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    args = parser.parse_args(argv)

    if args.list_devices:
        print_devices()
        return

    capture = build_capture(args)
    analyzer = AudioAnalyzer(samplerate=capture.samplerate)

    # Only the video/event subsystem is needed — skip pygame.init()'s default
    # mixer init so this app never touches an audio *output* device (and
    # doesn't spam ALSA/CoreAudio warnings when there isn't one).
    pygame.display.init()
    pygame.display.set_caption("VJ Visuals Generator")
    flags = pygame.FULLSCREEN if args.fullscreen else pygame.RESIZABLE
    screen = pygame.display.set_mode((args.width, args.height), flags)
    clock = pygame.time.Clock()

    renderer = VisualRenderer(screen, mode=args.mode)
    hud = Hud()
    source_label = f"Source: {args.source}" + (f" ({args.device})" if args.device else "")

    mode_keys = {pygame.K_1: "bars", pygame.K_2: "radial", pygame.K_3: "particles"}
    running = True
    try:
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_q):
                        running = False
                    elif event.key == pygame.K_f:
                        pygame.display.toggle_fullscreen()
                    elif event.key == pygame.K_h:
                        hud.toggle()
                    elif event.key in mode_keys:
                        renderer.mode = mode_keys[event.key]
                elif event.type == pygame.VIDEORESIZE:
                    screen = pygame.display.set_mode((event.w, event.h), flags)
                    renderer.resize(event.w, event.h)

            try:
                while True:
                    block = capture.read(timeout=0)
                    if block is None:
                        break
                    analyzer.push(block)
            except Exception as exc:
                print(f"Audio capture error: {exc}", file=sys.stderr)
                running = False
                continue

            frame = analyzer.update()
            renderer.render(frame)
            hud.render(screen, frame, renderer.mode, source_label)
            pygame.display.flip()
            clock.tick(60)
    finally:
        capture.close()
        pygame.quit()


if __name__ == "__main__":
    main()
