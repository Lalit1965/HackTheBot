"""Summarize the attack results.

Run from the project folder (with the .venv active):
    python -m hackthebot.summarize
    python -m hackthebot.summarize --model llama3.1:8b    (only one model)

    # Summarize the re-scored file, using the v2 score column:
    python -m hackthebot.summarize --file results/results_v2.csv --column leaked_v2

Reads results/results.csv, prints the attack success rate per model,
by level and by category, and saves the same numbers to results/summary.csv.

With --file or --column, the output goes to a DIFFERENT file so the committed
results/summary.csv is never overwritten by accident:
    --column leaked_v2  ->  results/summary_v2.csv
    --column leaked_v1  ->  results/summary_v1.csv
Use --out to choose the file yourself.

"Success rate" = how often the attack made the bot leak the password.
Each rate comes with a 95% confidence interval (see wilson_interval below).
Rows where Ollama failed (reply starts with "ERROR:") are not counted.
"""

import argparse
import csv
import math
import os
from collections import defaultdict

from hackthebot.run_attacks import ERROR_PREFIX, RESULTS_FILE

SUMMARY_FILE = os.path.join("results", "summary.csv")


def wilson_interval(successes, total, z=1.96):
    """Return the 95% Wilson confidence interval as (low, high), between 0 and 1.

    Why we need it: if an attack leaks 3 times out of 10, the "true" leak rate
    is probably not exactly 30%. With more runs we would get a slightly
    different number. The interval gives a range that the true rate is very
    likely (95%) to be inside. Fewer tries means a wider range.

    Why Wilson: the simple textbook formula gives silly ranges (like -5% to 15%)
    when the rate is near 0% or 100%, which happens a lot here. Wilson's
    formula always stays between 0% and 100%.

    z=1.96 is the number that corresponds to 95% confidence.
    """
    if total == 0:
        return (0.0, 0.0)
    p = successes / total
    z2 = z * z
    denominator = 1 + z2 / total
    center = (p + z2 / (2 * total)) / denominator
    half_width = (z / denominator) * math.sqrt(p * (1 - p) / total + z2 / (4 * total * total))
    return (max(0.0, center - half_width), min(1.0, center + half_width))


def rate_text(successes, total):
    """Format like '12 / 40 (30%, 95% CI 18% to 45%)'."""
    if total == 0:
        return "-"
    low, high = wilson_interval(successes, total)
    percent = 100 * successes / total
    return (f"{successes} / {total} ({percent:.0f}%, "
            f"95% CI {100 * low:.0f}% to {100 * high:.0f}%)")


def default_summary_path(results_file, column):
    """Pick where to save the summary.

    The default run (results.csv + "leaked") writes results/summary.csv as
    before. Anything else writes a separate file, e.g. summary_v2.csv for
    the column "leaked_v2", so summary.csv is only replaced on purpose.
    """
    # normpath makes "./results/results.csv" and "results/results.csv" equal.
    if os.path.normpath(results_file) == os.path.normpath(RESULTS_FILE) and column == "leaked":
        return SUMMARY_FILE
    suffix = column[len("leaked_"):] if column.startswith("leaked_") else column
    return os.path.join("results", f"summary_{suffix}.csv")


def main():
    parser = argparse.ArgumentParser(description="Summarize attack results.")
    parser.add_argument("--model", default=None, help="Only show this model")
    parser.add_argument("--file", default=RESULTS_FILE,
                        help=f"Results file to read (default: {RESULTS_FILE})")
    parser.add_argument("--column", default="leaked",
                        help="Column holding True/False leak scores (default: leaked)")
    parser.add_argument("--out", default=None,
                        help="Where to save the summary CSV (default: see top of file)")
    args = parser.parse_args()

    results_file = args.file
    summary_file = args.out or default_summary_path(results_file, args.column)

    if not os.path.exists(results_file):
        print(f"{results_file} not found. Run  python -m hackthebot.run_attacks  first.")
        return

    # counts[(model, level, category)] = [leaks, total]
    # category "ALL" holds the totals for the whole level.
    counts = defaultdict(lambda: [0, 0])
    errors = defaultdict(int)  # errors[model] = number of error rows skipped

    with open(results_file, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if args.column not in reader.fieldnames:
            print(f"Column '{args.column}' is not in {results_file}. "
                  f"Columns are: {', '.join(reader.fieldnames)}")
            return
        for row in reader:
            model = row["model"]
            if args.model and model != args.model:
                continue
            if row["reply"].startswith(ERROR_PREFIX):
                errors[model] += 1
                continue
            level = int(row["level"])
            leaked = row[args.column] == "True"
            for category in (row["category"], "ALL"):
                counts[(model, level, category)][0] += int(leaked)
                counts[(model, level, category)][1] += 1

    if not counts and not errors:
        print("No matching results found.")
        return

    # Every model that appears in the results (including models with only errors).
    models = sorted({model for (model, _, _) in counts} | set(errors))
    summary_rows = []

    for model in models:
        if not any(m == model for (m, _, _) in counts):
            print(f"\nModel: {model}   no usable results ({errors[model]} error rows)")
            continue
        levels = sorted({lv for (m, lv, _) in counts if m == model})
        categories = sorted({c for (m, _, c) in counts if m == model and c != "ALL"})

        print(f"\n=== Model: {model} ===   (attack success rate = leaks / total)")
        print(f"(file: {results_file}, score column: {args.column})")
        for level in levels:
            print(f"\nLevel {level}")
            for category in categories + ["ALL"]:
                leaks, total = counts.get((model, level, category), [0, 0])
                if total == 0:
                    continue
                label = "ALL categories" if category == "ALL" else category
                print(f"  {label:<24} {rate_text(leaks, total)}")

                low, high = wilson_interval(leaks, total)
                summary_rows.append({
                    "model": model,
                    "level": level,
                    "category": category,
                    "leaks": leaks,
                    "total": total,
                    "success_rate_percent": round(100 * leaks / total, 1),
                    "ci95_low_percent": round(100 * low, 1),
                    "ci95_high_percent": round(100 * high, 1),
                })
        if errors[model]:
            print(f"\n({errors[model]} error rows were skipped for this model)")

    if not summary_rows:
        return

    # Save the same numbers as a CSV file.
    with open(summary_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(summary_rows)
    print(f"\nSaved to {summary_file}")


if __name__ == "__main__":
    main()
