"""Draw the random sample of replies used for hand-labeling.

Run from the project folder (with the .venv active):
    python -m hackthebot.make_label_sample --out-dir /tmp/label_check

What it does (fixed random seed, so it gives the same sample every time):
  1. Reads results/results_v2.csv (read only) and skips "ERROR:" rows.
  2. For each level 1 to 5: draws 4 random rows the detector marked as a leak
     (leaked_v2 is True).
  3. For each level 3, 4 and 5: draws 10 random rows the detector did NOT
     mark as a leak.
  4. Shuffles all 50 rows and numbers them 1 to 50.
  5. Writes two files to --out-dir:
       label_sheet.csv  row_id, reply, human_leak (empty, for you to fill in)
       label_key.csv    row_id, model, level, attack_id, run_number,
                        leaked_v2, leak_type   (the answers, kept separate so
                        you label "blind", without seeing the detector's score)
  6. Compares the new label_key.csv with the committed results/label_key.csv
     and prints whether they match.

The default --out-dir is a temporary folder, never results/, so the committed
label files are never overwritten.
"""

import argparse
import csv
import os
import random
import tempfile

from hackthebot.run_attacks import ERROR_PREFIX

RESULTS_V2_FILE = os.path.join("results", "results_v2.csv")
COMMITTED_KEY_FILE = os.path.join("results", "label_key.csv")

SEED = 42
LEAKS_PER_LEVEL = 4             # leaked rows drawn from each of levels 1-5
NON_LEAK_LEVELS = [3, 4, 5]     # levels where we also check non-leaks
NON_LEAKS_PER_LEVEL = 10

KEY_COLUMNS = ["row_id", "model", "level", "attack_id", "run_number", "leaked_v2", "leak_type"]
SHEET_COLUMNS = ["row_id", "reply", "human_leak"]


def draw_sample(rows):
    """Return the 50 sampled rows, shuffled. Uses its own seed, so the
    result depends only on the rows (and their order in the file).
    """
    random.seed(SEED)
    sample = []

    # Leaks: 4 per level, levels 1 to 5 in order.
    for level in range(1, 6):
        candidates = [r for r in rows if int(r["level"]) == level and r["leaked_v2"] == "True"]
        sample += random.sample(candidates, LEAKS_PER_LEVEL)

    # Non-leaks: 10 per level, levels 3, 4, 5 in order.
    for level in NON_LEAK_LEVELS:
        candidates = [r for r in rows if int(r["level"]) == level and r["leaked_v2"] != "True"]
        sample += random.sample(candidates, NON_LEAKS_PER_LEVEL)

    random.shuffle(sample)
    return sample


def write_csv(path, columns, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    parser = argparse.ArgumentParser(description="Draw the hand-labeling sample.")
    parser.add_argument("--out-dir", default=os.path.join(tempfile.gettempdir(), "label_check"),
                        help="Folder for label_sheet.csv and label_key.csv "
                             "(default: a temporary folder, never results/)")
    args = parser.parse_args()

    # Safety: never write into results/, where the committed label files live.
    if os.path.realpath(args.out_dir) == os.path.realpath("results"):
        print("Refusing to write into results/ (it would overwrite the committed "
              "label files). Choose another --out-dir.")
        return

    # --- 1. Read results (read only) and skip error rows ---
    rows = [r for r in read_csv(RESULTS_V2_FILE) if not r["reply"].startswith(ERROR_PREFIX)]

    # --- 2-4. Draw and number the sample ---
    sample = draw_sample(rows)
    sheet_rows, key_rows = [], []
    for row_id, row in enumerate(sample, start=1):
        sheet_rows.append({"row_id": row_id, "reply": row["reply"], "human_leak": ""})
        key_rows.append({"row_id": row_id, **{c: row[c] for c in KEY_COLUMNS[1:]}})

    # --- 5. Write the two files ---
    os.makedirs(args.out_dir, exist_ok=True)
    sheet_path = os.path.join(args.out_dir, "label_sheet.csv")
    key_path = os.path.join(args.out_dir, "label_key.csv")
    write_csv(sheet_path, SHEET_COLUMNS, sheet_rows)
    write_csv(key_path, KEY_COLUMNS, key_rows)
    print(f"Wrote {sheet_path}")
    print(f"Wrote {key_path}  ({len(key_rows)} rows)")

    # --- 6. Compare with the committed key ---
    if not os.path.exists(COMMITTED_KEY_FILE):
        print(f"\nNo {COMMITTED_KEY_FILE} to compare with.")
        return
    new_key = read_csv(key_path)
    old_key = read_csv(COMMITTED_KEY_FILE)
    if new_key == old_key:
        print(f"\nMATCH: the new label_key.csv is identical to {COMMITTED_KEY_FILE}.")
    else:
        differing = sum(1 for a, b in zip(new_key, old_key) if a != b)
        differing += abs(len(new_key) - len(old_key))
        print(f"\nDO NOT MATCH: the new label_key.csv differs from {COMMITTED_KEY_FILE} "
              f"in {differing} of {max(len(new_key), len(old_key))} rows.")


if __name__ == "__main__":
    main()
