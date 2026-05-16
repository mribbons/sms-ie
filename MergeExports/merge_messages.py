#!/usr/bin/env python3
"""
merge_messages.py

Find SMS/MMS records present in the Pixel export but missing from the Samsung
export, and write them to an output ZIP file (same format as sms-ie exports)
suitable for direct import via sms-ie.

Standard library only — no third-party dependencies.

Deduplication keys:
    SMS: (norm_address, date, body)
         'date' is millisecond epoch.
         norm_address strips a leading '+' because Pixel stores "+614…"
         while Samsung stores "614…" for the same number.
    MMS: (date, norm_sender_address, text_body)
         MMS 'date' is second epoch. Text body is extracted from __parts.
         Falls back to (date, norm_sender_address) if no text part exists.
"""

import argparse
import json
import os
import sys
import zipfile
from pathlib import Path


# ---------------------------------------------------------------------------
# Normalisation helpers
# ---------------------------------------------------------------------------


def norm_addr(address) -> str:
    """Strip leading '+' so Pixel/Samsung address formats compare equal."""
    return (address or "").strip().lstrip("+")


# ---------------------------------------------------------------------------
# Key helpers
# ---------------------------------------------------------------------------


def sms_key(rec: dict) -> tuple:
    return (
        norm_addr(rec.get("address")),
        rec.get("date", ""),
        (rec.get("body") or "").strip(),
    )


def _mms_text(rec: dict) -> str:
    """Concatenated plain-text content from MMS __parts."""
    return " ".join(
        (p.get("text") or "").strip()
        for p in rec.get("__parts", [])
        if p.get("ct", "").startswith("text/plain")
    )


def _mms_sender(rec: dict) -> str:
    sender = rec.get("__sender_address")
    if isinstance(sender, dict):
        return norm_addr(sender.get("address"))
    return ""


def mms_key(rec: dict) -> tuple:
    return (
        rec.get("date", ""),
        _mms_sender(rec),
        _mms_text(rec),
    )


def record_key(rec: dict) -> tuple:
    if "m_type" in rec:
        return ("mms",) + mms_key(rec)
    return ("sms",) + sms_key(rec)


# ---------------------------------------------------------------------------
# Load helper
# ---------------------------------------------------------------------------


def load_ndjson_from_zip(zip_path: Path) -> list[dict]:
    """Read messages.ndjson from a sms-ie ZIP and return parsed records."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        with zf.open("messages.ndjson") as f:
            lines = f.read().decode("utf-8").splitlines()
    records = []
    for i, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as e:
            print(f"  WARNING: could not parse line {i}: {e}", file=sys.stderr)
    return records


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Find SMS/MMS records in Pixel export missing from Samsung export "
            "and write them to a new sms-ie-compatible ZIP."
        )
    )
    parser.add_argument("pixel", help="Path to Pixel messages ZIP export")
    parser.add_argument("samsung", help="Path to Samsung messages ZIP export")
    parser.add_argument(
        "-o",
        "--output",
        default="missing-messages.zip",
        help="Output ZIP file path (default: missing-messages.zip)",
    )
    args = parser.parse_args()

    pixel_path = Path(args.pixel)
    samsung_path = Path(args.samsung)
    output_path = Path(args.output)

    print(f"Loading Pixel messages from:   {pixel_path}")
    pixel_records = load_ndjson_from_zip(pixel_path)
    pixel_sms = sum(1 for r in pixel_records if "m_type" not in r)
    pixel_mms = len(pixel_records) - pixel_sms
    print(f"  {len(pixel_records)} records  (SMS: {pixel_sms}, MMS: {pixel_mms})")

    print(f"Loading Samsung messages from: {samsung_path}")
    samsung_records = load_ndjson_from_zip(samsung_path)
    sam_sms = sum(1 for r in samsung_records if "m_type" not in r)
    sam_mms = len(samsung_records) - sam_sms
    print(f"  {len(samsung_records)} records  (SMS: {sam_sms}, MMS: {sam_mms})")

    # Build Samsung key set
    print("\nBuilding Samsung deduplication index …")
    samsung_keys: set[tuple] = set()
    for rec in samsung_records:
        samsung_keys.add(record_key(rec))

    # Find missing Pixel records
    missing: list[dict] = []
    duplicates = 0
    for rec in pixel_records:
        k = record_key(rec)
        if k in samsung_keys:
            duplicates += 1
        else:
            missing.append(rec)

    missing_sms = sum(1 for r in missing if "m_type" not in r)
    missing_mms = len(missing) - missing_sms

    print(f"\nResults:")
    print(f"  Duplicates (already in Samsung): {duplicates}")
    print(
        f"  Missing from Samsung (to import): {len(missing)}"
        f"  (SMS: {missing_sms}, MMS: {missing_mms})"
    )

    if not missing:
        print("\nNo missing records — output file not written.")
        return

    # Collect binary part paths needed by missing MMS records.
    # The _data field is an absolute device path; the ZIP stores files
    # as  data/<basename>  — so we match by filename only.
    needed_basenames: dict[str, str] = {}  # basename -> original _data value
    for rec in missing:
        for part in rec.get("__parts", []):
            data_path = part.get("_data")
            if data_path:
                bn = os.path.basename(data_path)
                needed_basenames[bn] = data_path

    print(f"\nBinary MMS parts needed: {len(needed_basenames)}")

    # Build a basename → zip-entry-name map from the pixel ZIP
    with zipfile.ZipFile(pixel_path, "r") as pixel_zip:
        pixel_part_map: dict[str, str] = {
            os.path.basename(name): name
            for name in pixel_zip.namelist()
            if name.startswith("data/")
        }

        # Write output ZIP
        output_path.parent.mkdir(parents=True, exist_ok=True)

        ndjson_bytes = (
            "\n".join(json.dumps(r, ensure_ascii=False) for r in missing) + "\n"
        ).encode("utf-8")

        found_parts = 0
        missing_parts = 0

        with zipfile.ZipFile(
            output_path, "w", compression=zipfile.ZIP_DEFLATED
        ) as out_zip:
            out_zip.writestr("messages.ndjson", ndjson_bytes)

            for bn, orig_path in needed_basenames.items():
                if bn in pixel_part_map:
                    zip_entry = pixel_part_map[bn]
                    data = pixel_zip.read(zip_entry)
                    # Write with the same zip-internal path so the importer finds it
                    out_zip.writestr(zip_entry, data)
                    found_parts += 1
                else:
                    print(
                        f"  WARNING: binary part not found in pixel ZIP: {orig_path}",
                        file=sys.stderr,
                    )
                    missing_parts += 1

    print(
        f"Binary parts copied: {found_parts}"
        + (
            f" ({missing_parts} not found — see warnings above)"
            if missing_parts
            else ""
        )
    )
    print(f"\nWrote {len(missing)} records to: {output_path}")


if __name__ == "__main__":
    main()
