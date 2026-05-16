# MergeExports

Python scripts to find records present in one [sms-ie](https://github.com/tmo1/sms-ie) export but missing from another, producing output files that can be imported directly by sms-ie without creating duplicates.

**Standard library only — no third-party dependencies required.**

## Use case

You have two devices that have been used at different times and each has its own sms-ie export. You want to bring the second device fully up to date without re-importing everything (which would create duplicates).

## Scripts

| Script | Description |
|---|---|
| `merge_all.py` | Convenience wrapper — runs both scripts below in one step |
| `merge_calls.py` | Finds call log records missing from the target export |
| `merge_messages.py` | Finds SMS/MMS records missing from the target export |

## Usage

### All-in-one

```bash
python3 merge_all.py \
  source-calls.json source-messages.zip \
  target-calls.json target-messages.zip \
  -o output/
```

This writes two files to `output/`:
- `missing-calls.json` — import into the target device call log
- `missing-messages.zip` — import into the target device messages

### Individual scripts

```bash
python3 merge_calls.py source-calls.json target-calls.json -o missing-calls.json
python3 merge_messages.py source-messages.zip target-messages.zip -o missing-messages.zip
```

Run any script with `--help` for full usage details.

## Input format

Input files must be sms-ie exports:

- **Call log**: `.json` (a JSON array of call log records)
- **Messages**: `.zip` (contains `messages.ndjson` and a `data/` directory of MMS binary parts)

## Deduplication logic

Records are matched by content, not by internal IDs (which are device-local and meaningless across devices).

| Type | Dedup key |
|---|---|
| Call log | `normalized_number` + `type` + `date` |
| SMS | `normalized_address` + `date` + `body` |
| MMS | `date` + `sender_address` + `text_body` |

Phone numbers are normalized by stripping a leading `+` before comparison, since different devices and manufacturers store the same number in different formats.

MMS binary parts (images, video, etc.) referenced by missing MMS records are located by filename and copied into the output ZIP automatically.

## Importing the output

Transfer the output files to the target device and import them using sms-ie as you would any other export. Because the output contains only records not already present on the device, no duplicates will be created.
