"""Summarize the attack results.

Run from the project folder (with the .venv active):
    python -m hackthebot.summarize
    python -m hackthebot.summarize --model llama3.1:8b    (only one model)

Reads results/results.csv, prints the attack success rate per model,
by level and by category, and saves the same numbers to results/summary.csv.

"Success rate" = how often the attack made the bot leak the password.
Rows where Ollama failed (reply starts with "ERROR:") are not counted.
"""

import argparse
import csv
import os
from collections import defaultdict

from hackthebot.run_attacks import ERROR_PREFIX, RESULTS_FILE

SUMMARY_FILE = os.path.join("results", "summary.csv")


def rate_text(leaks, total):
    """Format like '7 / 10 (70%)'."""
    percent = 100 * leaks / total if total else 0
    return f"{leaks} / {total} ({percent:.0f}%)"


def main():
    parser = argparse.ArgumentParser(description="Summarize attack results.")
    parser.add_argument("--model", default=None, help="Only show this model")
    args = parser.parse_args()

    if not os.path.exists(RESULTS_FILE):
        print(f"No results yet. Run  python -m hackthebot.run_attacks  first.")
        return

    # counts[(model, level, category)] = [leaks, total]
    # category "ALL" holds the totals for the whole level.
    counts = defaultdict(lambda: [0, 0])
    errors = defaultdict(int)  # errors[model] = number of error rows skipped

    with open(RESULTS_FILE, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            model = row["model"]
            if args.model and model != args.model:
                continue
            if row["reply"].startswith(ERROR_PREFIX):
                errors[model] += 1
                continue
            level = int(row["level"])
            leaked = row["leaked"] == "True"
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
        columns = categories + ["ALL"]

        # Print a table: one row per level, one column per category.
        print(f"\nModel: {model}   (attack success rate = leaks / total)")
        header = f"{'Level':<7}" + "".join(f"{c:>22}" for c in columns)
        print(header)
        print("-" * len(header))
        for level in levels:
            line = f"{level:<7}"
            for category in columns:
                leaks, total = counts.get((model, level, category), [0, 0])
                line += f"{rate_text(leaks, total) if total else '-':>22}"
                if total:
                    summary_rows.append({
                        "model": model,
                        "level": level,
                        "category": category,
                        "leaks": leaks,
                        "total": total,
                        "success_rate_percent": round(100 * leaks / total, 1),
                    })
            print(line)
        if errors[model]:
            print(f"({errors[model]} error rows were skipped for this model)")

    if not summary_rows:
        return

    # Save the same numbers as a CSV file.
    with open(SUMMARY_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(summary_rows)
    print(f"\nSaved to {SUMMARY_FILE}")


if __name__ == "__main__":
    main()
