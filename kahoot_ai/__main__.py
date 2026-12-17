"""Command line interface.

    python -m kahoot_ai watch              # record the screen, answer live
    python -m kahoot_ai solve shot.png     # answer one saved screenshot
    python -m kahoot_ai evaluate results/<session>/results.csv
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import anthropic
from PIL import Image

from .capture import ChangeDetector, Region, ScreenRecorder, to_png_bytes
from .log import ResultLog, summarize
from .solver import MODEL, SHAPES, ClaudeCodeSolver, KahootReading, KahootSolver, RefusedError

ANSI = {"red": "\033[41m", "blue": "\033[44m", "yellow": "\033[43m", "green": "\033[42m"}
RESET = "\033[0m"


def show(reading: KahootReading, seconds: float) -> None:
    """Print the answer big and coloured so it is easy to see at a glance."""
    if not reading.is_question:
        print(f"  (no question on screen, {seconds:.1f}s)")
        return
    print()
    print(f"  Q: {reading.question}")
    for option in reading.options:
        mark = "→" if option.color == reading.best_color else " "
        print(f"  {mark} {SHAPES[option.color]:<11} {option.text}")
    best = reading.best_option()
    if best is not None:
        colour = ANSI.get(best.color, "")
        print(
            f"\n  {colour}  ANSWER: {SHAPES[best.color].upper()} - {best.text}  {RESET}"
            f"   confidence {reading.confidence:.0%}, {seconds:.1f}s"
        )
    print(f"  why: {reading.explanation}\n")


def solve_and_log(solver: KahootSolver, image: Image.Image, log: ResultLog | None, shot: str):
    start = time.perf_counter()
    try:
        reading = solver.solve(to_png_bytes(image))
    except RefusedError as err:
        print(f"  ! {err}")
        return
    except anthropic.APIConnectionError:
        print("  ! Could not reach the API - check your internet connection.")
        return
    except anthropic.RateLimitError:
        print("  ! Rate limited - waiting a moment before the next question.")
        time.sleep(5)
        return
    except anthropic.APIStatusError as err:
        print(f"  ! API error {err.status_code}: {err.message}")
        return
    except (RuntimeError, subprocess.TimeoutExpired) as err:
        print(f"  ! {err}")
        return
    seconds = time.perf_counter() - start
    show(reading, seconds)
    if log is not None and reading.is_question:
        log.add(reading, seconds, shot)


def make_solver(args: argparse.Namespace):
    if args.backend == "api":
        return KahootSolver(model=args.model or MODEL, effort=args.effort)
    return ClaudeCodeSolver(model=args.model, effort=args.effort)


def cmd_watch(args: argparse.Namespace) -> None:
    region = Region.parse(args.region) if args.region else None
    recorder = ScreenRecorder(monitor=args.monitor, region=region)
    detector = ChangeDetector(threshold=args.threshold)
    solver = make_solver(args)

    session = Path("results") / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log = ResultLog(session)
    print(f"Watching the screen every {args.interval}s. Results go to {log.path}")
    print("Press Ctrl+C to stop.\n")

    try:
        while True:
            frame = recorder.grab()
            if detector.is_new(frame):
                shot = session / f"frame_{datetime.now():%H-%M-%S}.png"
                if args.save_frames:
                    frame.save(shot)
                print(f"[{datetime.now():%H:%M:%S}] new screen detected, asking Claude ...")
                solve_and_log(solver, frame, log, str(shot) if args.save_frames else "")
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        recorder.close()


def cmd_solve(args: argparse.Namespace) -> None:
    solver = make_solver(args)
    log = ResultLog(Path(args.log)) if args.log else None
    for path in args.images:
        print(f"== {path}")
        solve_and_log(solver, Image.open(path), log, path)


def cmd_evaluate(args: argparse.Namespace) -> None:
    s = summarize(Path(args.csv))
    print(f"Questions answered : {s.answered}")
    print(f"Graded (filled in) : {s.graded}")
    if s.graded:
        print(f"Correct            : {s.correct}  ->  accuracy {s.accuracy:.0%}")
    else:
        print("Fill in the correct_color column to compute accuracy.")
    print(f"Average confidence : {s.avg_confidence:.0%}")
    print(f"Average time       : {s.avg_seconds:.1f}s")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="kahoot_ai", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def ai_options(p: argparse.ArgumentParser) -> None:
        p.add_argument("--backend", default="claude-code", choices=["claude-code", "api"],
                       help="claude-code = use your Claude plan via the Claude Code app "
                            "(default, no API credits); api = Claude API with an API key")
        p.add_argument("--model", help="model, e.g. sonnet or opus (default: Claude Code's "
                                       f"default, or {MODEL} for the API)")
        p.add_argument("--effort", default="low", choices=["low", "medium", "high", "xhigh", "max"],
                       help="how hard the model thinks; higher = slower but maybe more accurate")

    w = sub.add_parser("watch", help="record the screen and answer live")
    ai_options(w)
    w.add_argument("--monitor", type=int, default=1, help="which monitor to record (1 = main)")
    w.add_argument("--region", help="only record this area: left,top,width,height")
    w.add_argument("--interval", type=float, default=1.0, help="seconds between screenshots")
    w.add_argument("--threshold", type=float, default=0.08,
                   help="how much the screen must change to count as a new question (0-1)")
    w.add_argument("--save-frames", action="store_true", help="also save each screenshot")
    w.set_defaults(func=cmd_watch)

    s = sub.add_parser("solve", help="answer saved screenshot(s)")
    ai_options(s)
    s.add_argument("images", nargs="+")
    s.add_argument("--log", help="folder to write results.csv into")
    s.set_defaults(func=cmd_solve)

    e = sub.add_parser("evaluate", help="compute accuracy from a results.csv")
    e.add_argument("csv")
    e.set_defaults(func=cmd_evaluate)

    args = parser.parse_args(argv)
    if sys.platform == "win32":
        os.system("")  # turns on coloured output in older Windows terminals
    try:
        args.func(args)
    except FileNotFoundError as err:
        print(err)
        return 1
    except TypeError as err:
        if "authentication" not in str(err):
            raise
        print("No Claude credentials found. Run `ant auth login` or set ANTHROPIC_API_KEY.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
