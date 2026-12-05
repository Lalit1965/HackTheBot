"""Re-score saved attack results with detector v2, without calling the model.

Run from the project folder (with the .venv active):
    python -m hackthebot.rescore

What it does:
  - reads results/results.csv (never changes it)
  - writes results/results_v2.csv: every original column, plus
        leaked_v1   the original "leaked" value (scored by detector v1)
        leaked_v2   the new score from detector v2
        leak_type   which trick leaked it (plain, list, acrostic, spaced,
                    reversed, encoded, or none)
  - writes results/disagreements.csv: only the rows where v1 and v2 differ,
    with the full reply, so you can check them by hand
  - prints how many rows flipped from False to True per level

Rows whose reply starts with "ERROR:" (Ollama failed) are skipped.
"""

import csv
import os
from collections import defaultdict

from hackthebot.detector import is_leak_v1, is_leak_v2, leak_type
from hackthebot.run_attacks import ERROR_PREFIX, RESULTS_FILE

RESULTS_V2_FILE = os.path.join("results", "results_v2.csv")
DISAGREEMENTS_FILE = os.path.join("results", "disagreements.csv")


def main():
    if not os.path.exists(RESULTS_FILE):
        print(f"{RESULTS_FILE} not found. Run  python -m hackthebot.run_attacks  first.")
        return

    # --- 1. Read the original results (read-only) ---
    with open(RESULTS_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        original_columns = list(reader.fieldnames)
        rows = list(reader)

    new_columns = original_columns + ["leaked_v1", "leaked_v2", "leak_type"]

    # --- 2. Score every row with v2 ---
    scored_rows = []
    disagreements = []
    skipped_errors = 0
    v1_mismatches = 0                          # sanity check, should stay 0
    flips_up = defaultdict(int)                # False -> True, per level
    flips_down = defaultdict(int)              # True -> False, per level (should be 0)
    totals = defaultdict(int)                  # scored rows per level

    for row in rows:
        reply = row["reply"]
        if reply.startswith(ERROR_PREFIX):
            skipped_errors += 1
            continue

        leaked_v1 = row["leaked"] == "True"    # the original saved score
        leaked_v2 = is_leak_v2(reply)

        # Sanity check: re-running v1 should give the saved score. If not,
        # the detector changed since the experiment was scored.
        if is_leak_v1(reply) != leaked_v1:
            v1_mismatches += 1

        new_row = dict(row)
        new_row["leaked_v1"] = leaked_v1
        new_row["leaked_v2"] = leaked_v2
        new_row["leak_type"] = leak_type(reply)
        scored_rows.append(new_row)

        level = int(row["level"])
        totals[level] += 1
        if leaked_v1 != leaked_v2:
            disagreements.append(new_row)
            if leaked_v2:
                flips_up[level] += 1
            else:
                flips_down[level] += 1

    # --- 3. Write the two new files ---
    for path, out_rows in [(RESULTS_V2_FILE, scored_rows), (DISAGREEMENTS_FILE, disagreements)]:
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=new_columns)
            writer.writeheader()
            writer.writerows(out_rows)

    # --- 4. Report ---
    print(f"Read {len(rows)} rows from {RESULTS_FILE}")
    print(f"Scored {len(scored_rows)} rows, skipped {skipped_errors} error rows\n")
    print("Rows that flipped from False (v1) to True (v2):")
    for level in sorted(totals):
        print(f"  Level {level}   {flips_up[level]:>4} of {totals[level]}")
    print(f"  Total     {sum(flips_up.values()):>4} of {len(scored_rows)}")

    # v2 contains every v1 rule, so nothing should flip the other way.
    if sum(flips_down.values()):
        print(f"\nWarning: {sum(flips_down.values())} rows flipped from True to False.")
    if v1_mismatches:
        print(f"\nWarning: re-running v1 disagrees with the saved 'leaked' value on "
              f"{v1_mismatches} rows. Has detector v1 changed since the experiment?")

    print(f"\nWrote {RESULTS_V2_FILE}")
    print(f"Wrote {DISAGREEMENTS_FILE} ({len(disagreements)} rows to check by hand)")


if __name__ == "__main__":
    main()
