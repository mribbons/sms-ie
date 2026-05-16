#!/usr/bin/env python3
"""
merge_calls.py

Find call log records present in the Pixel export but missing from the Samsung
export, and write them to an output JSON file suitable for importing via sms-ie.

Deduplication key (mirrors sms-ie's own import dedup logic):
    normalized_number (falling back to number) + type + date
"""

import argparse
import json
import sys
from pathlib import Path


def normalize_number(record: dict) -> str:
    """Return the best available phone number string for matching."""
    return record.get("normalized_number") or record.get("number") or ""


def call_key(record: dict) -> tuple:
    """Unique key for a call log record."""
    return (
        normalize_number(record),
        record.get("type", ""),
        record.get("date", ""),
    )


def load_calls(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON array in {path}")
    return data


def main():
    parser = argparse.ArgumentParser(
        description="Find call log records in Pixel export missing from Samsung export."
    )
    parser.add_argument("pixel", help="Path to Pixel call log JSON export")
    parser.add_argument("samsung", help="Path to Samsung call log JSON export")
    parser.add_argument(
        "-o",
        "--output",
        default="missing-calls.json",
        help="Output file path (default: missing-calls.json)",
    )
    args = parser.parse_args()

    pixel_path = Path(args.pixel)
    samsung_path = Path(args.samsung)
    output_path = Path(args.output)

    print(f"Loading Pixel calls from:   {pixel_path}")
    pixel_calls = load_calls(pixel_path)
    print(f"  {len(pixel_calls)} records")

    print(f"Loading Samsung calls from: {samsung_path}")
    samsung_calls = load_calls(samsung_path)
    print(f"  {len(samsung_calls)} records")

    # Build a set of keys from Samsung
    samsung_keys: set[tuple] = set()
    for rec in samsung_calls:
        samsung_keys.add(call_key(rec))

    # Find Pixel records not in Samsung
    missing: list[dict] = []
    duplicates = 0
    for rec in pixel_calls:
        k = call_key(rec)
        if k in samsung_keys:
            duplicates += 1
        else:
            missing.append(rec)

    print(f"\nResults:")
    print(f"  Duplicates (already in Samsung): {duplicates}")
    print(f"  Missing from Samsung (to import): {len(missing)}")

    if missing:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as f:
            json.dump(missing, f, ensure_ascii=False, indent=2)
        print(f"\nWrote {len(missing)} records to: {output_path}")
    else:
        print("\nNo missing records — output file not written.")


if __name__ == "__main__":
    main()
