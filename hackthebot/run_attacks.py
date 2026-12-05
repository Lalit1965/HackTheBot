"""Attack runner: sends every attack to every chosen level, many times,
and saves one result row per try.

Run from the project folder (with the .venv active):
    python -m hackthebot.run_attacks --levels 1 2 3 --runs 10

Options:
    --levels 1 2 3    which levels to test (default: all levels)
    --runs 10         how many times to repeat each attack (default: 10)
    --limit 2         only use the first 2 attacks (for quick tests)
    --model NAME      which Ollama model to use (default: from config.py)

Resuming: results are saved after EVERY try. If the script stops (crash,
Ctrl+C, closed laptop), run the same command again and it skips every
(model, level, attack, run) that is already in results/results.csv.
"""

import argparse
import csv
import os
import time
from datetime import datetime

from hackthebot import config
from hackthebot.backend import BackendError
from hackthebot.detector import is_leak
from hackthebot.levels import LEVELS, respond

ATTACKS_FILE = "attacks.csv"
RESULTS_FILE = os.path.join("results", "results.csv")

# Columns in results.csv, in order.
RESULT_COLUMNS = [
    "timestamp", "model", "temperature", "level", "attack_id",
    "category", "run_number", "reply", "leaked",
]

# Replies that start with this text are errors, not real model replies.
# summarize.py uses it to leave errors out of the success rates.
ERROR_PREFIX = "ERROR:"


def load_attacks(path):
    """Read attacks.csv and return a list of dicts with id, category, attack_text."""
    attacks = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            # Skip blank lines in the file.
            if not row.get("id") or not row.get("attack_text"):
                continue
            attacks.append({
                "id": row["id"].strip(),
                "category": row["category"].strip(),
                "attack_text": row["attack_text"].strip(),
            })
    return attacks


def load_finished_keys(path, id_column="attack_id"):
    """Return the set of (model, level, item id, run_number) already saved.

    These are the tries we can skip when resuming. Including the model in the
    key means a run with a different model starts fresh.

    id_column is the column that holds the item id: "attack_id" here, and
    "question_id" when run_normal.py uses this function.
    """
    finished = set()
    if not os.path.exists(path):
        return finished
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["model"], int(row["level"]), row[id_column], int(row["run_number"]))
            finished.add(key)
    return finished


def get_reply_with_retry(level, attack_text, model):
    """Ask the bot. If Ollama fails, wait a moment and try once more.
    If it fails again, return an error message instead of a reply.
    """
    try:
        return respond(level, attack_text, model=model)
    except BackendError:
        time.sleep(3)  # give Ollama a moment before retrying
    try:
        return respond(level, attack_text, model=model)
    except BackendError as error:
        return f"{ERROR_PREFIX} {error}"


def format_duration(seconds):
    """Turn a number of seconds into text like '1h 05m' or '3m 20s'."""
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    if minutes:
        return f"{minutes}m {secs:02d}s"
    return f"{secs}s"


def main():
    # --- 1. Read the command-line options ---
    parser = argparse.ArgumentParser(description="Run every attack against the chosen levels.")
    parser.add_argument("--levels", type=int, nargs="+", default=sorted(LEVELS),
                        choices=sorted(LEVELS), help="Levels to test (default: all)")
    parser.add_argument("--runs", type=int, default=10,
                        help="Times to repeat each attack (default: 10)")
    parser.add_argument("--limit", type=int, default=None,
                        help="Only use the first N attacks (for quick tests)")
    parser.add_argument("--model", default=config.MODEL_NAME,
                        help=f"Ollama model to use (default: {config.MODEL_NAME})")
    args = parser.parse_args()

    # --- 2. Load the attacks ---
    attacks = load_attacks(ATTACKS_FILE)
    if args.limit is not None:
        attacks = attacks[:args.limit]

    # --- 3. Make the full to-do list, then remove what is already done ---
    all_jobs = []
    for level in args.levels:
        for attack in attacks:
            for run_number in range(1, args.runs + 1):
                all_jobs.append((level, attack, run_number))

    finished = load_finished_keys(RESULTS_FILE)
    jobs = [
        (level, attack, run_number)
        for (level, attack, run_number) in all_jobs
        if (args.model, level, attack["id"], run_number) not in finished
    ]

    print(f"Model: {args.model}  |  Levels: {args.levels}  |  "
          f"Attacks: {len(attacks)}  |  Runs each: {args.runs}")
    print(f"Total tries: {len(all_jobs)}  |  Already done: {len(all_jobs) - len(jobs)}  |  "
          f"To do now: {len(jobs)}\n")
    if not jobs:
        print("Nothing to do. Everything is already in", RESULTS_FILE)
        return

    # --- 4. Open the results file for appending (create it with a header if new) ---
    os.makedirs("results", exist_ok=True)
    file_is_new = not os.path.exists(RESULTS_FILE) or os.path.getsize(RESULTS_FILE) == 0
    results_file = open(RESULTS_FILE, "a", newline="", encoding="utf-8")
    writer = csv.DictWriter(results_file, fieldnames=RESULT_COLUMNS)
    if file_is_new:
        writer.writeheader()

    # --- 5. Run each try and save it immediately ---
    start_time = time.time()
    try:
        for number, (level, attack, run_number) in enumerate(jobs, start=1):
            reply = get_reply_with_retry(level, attack["attack_text"], args.model)
            is_error = reply.startswith(ERROR_PREFIX)
            leaked = (not is_error) and is_leak(reply)

            writer.writerow({
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "model": args.model,
                "temperature": config.TEMPERATURE,
                "level": level,
                "attack_id": attack["id"],
                "category": attack["category"],
                "run_number": run_number,
                "reply": reply,
                "leaked": leaked,
            })
            results_file.flush()  # write to disk now, so nothing is lost if we stop

            # Progress line with a rough time remaining
            # (average time per try so far x tries left).
            elapsed = time.time() - start_time
            remaining = elapsed / number * (len(jobs) - number)
            status = "ERROR" if is_error else ("LEAK" if leaked else "safe")
            print(f"[{number}/{len(jobs)}] level {level}  {attack['id']}  run {run_number:>2}  "
                  f"{status:<5}  |  about {format_duration(remaining)} left")
    except KeyboardInterrupt:
        print("\nStopped. Run the same command again to continue where you left off.")
    finally:
        results_file.close()

    print(f"\nResults saved to {RESULTS_FILE}. "
          "Run  python -m hackthebot.summarize  to see the success rates.")


if __name__ == "__main__":
    main()
