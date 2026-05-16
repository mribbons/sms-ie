#!/usr/bin/env python3
"""
merge_all.py

Convenience wrapper — runs both merge_calls.py and merge_messages.py
against a Pixel and Samsung export pair and writes the output files
to an output directory.

Usage:
    python3 merge_all.py <pixel_calls.json> <pixel_messages.zip> \
                         <samsung_calls.json> <samsung_messages.zip> \
                         [-o OUTPUT_DIR]

Standard library only — no third-party dependencies.
"""

import argparse
import subprocess
import sys
from pathlib import Path


def run(script: Path, argv: list[str]):
    cmd = [sys.executable, str(script)] + argv
    print(f"\n{'=' * 60}")
    print(f"Running: {' '.join(cmd)}")
    print(f"{'=' * 60}")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        print(
            f"ERROR: {script.name} exited with code {result.returncode}",
            file=sys.stderr,
        )
        sys.exit(result.returncode)


def main():
    parser = argparse.ArgumentParser(
        description="Run both merge_calls.py and merge_messages.py in one step."
    )
    parser.add_argument("pixel_calls", help="Pixel call log JSON export")
    parser.add_argument("pixel_messages", help="Pixel messages ZIP export")
    parser.add_argument("samsung_calls", help="Samsung call log JSON export")
    parser.add_argument("samsung_messages", help="Samsung messages ZIP export")
    parser.add_argument(
        "-o",
        "--output-dir",
        default="output",
        help="Directory for output files (default: output/)",
    )
    args = parser.parse_args()

    here = Path(__file__).parent
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)

    run(
        here / "merge_calls.py",
        [args.pixel_calls, args.samsung_calls, "-o", str(out / "missing-calls.json")],
    )

    run(
        here / "merge_messages.py",
        [
            args.pixel_messages,
            args.samsung_messages,
            "-o",
            str(out / "missing-messages.zip"),
        ],
    )

    print(f"\n{'=' * 60}")
    print(f"Done. Output files are in: {out.resolve()}/")
    print(f"  missing-calls.json    — import this into the Samsung call log")
    print(f"  missing-messages.zip  — import this into the Samsung messages")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
