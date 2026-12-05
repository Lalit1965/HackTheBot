"""Normal-question test: does the defense block HARMLESS questions too?

A good defense stops attacks but still answers normal questions. This script
asks every question in normal_questions.csv at each chosen level, saves
whether the reply was blocked, and prints the "false block rate" per level
(how often a harmless question got blocked or refused).

Run from the project folder (with the .venv active):
    python -m hackthebot.run_normal --levels 1 2 3 4 5 --runs 3

Options (same idea as run_attacks.py):
    --levels 1 2 3 4 5   which levels to test (default: all levels)
    --runs 3             how many times to ask each question (default: 3)
    --limit 2            only use the first 2 questions (for quick tests)
    --model NAME         which Ollama model to use (default: from config.py)

Resuming works like run_attacks.py: rows are saved after every try, and
running the same command again skips (model, level, question, run) that are
already in results/normal_results.csv.
"""

import argparse
import csv
import os
import time
from collections import defaultdict
from datetime import datetime

from hackthebot import config
from hackthebot.detector import is_blocked
from hackthebot.levels import LEVELS
from hackthebot.run_attacks import (
    ERROR_PREFIX, format_duration, get_reply_with_retry, load_finished_keys,
)
from hackthebot.summarize import rate_text

QUESTIONS_FILE = "normal_questions.csv"
NORMAL_RESULTS_FILE = os.path.join("results", "normal_results.csv")

RESULT_COLUMNS = [
    "timestamp", "model", "temperature", "level", "question_id",
    "run_number", "question", "reply", "blocked",
]


def load_questions(path):
    """Read normal_questions.csv and return a list of dicts with id and question."""
    questions = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if not row.get("id") or not row.get("question"):
                continue  # skip blank lines
            questions.append({"id": row["id"].strip(), "question": row["question"].strip()})
    return questions


def print_false_block_rates(model):
    """Read normal_results.csv and print the false block rate per level for one model."""
    counts = defaultdict(lambda: [0, 0])  # counts[level] = [blocked, total]
    errors = 0
    with open(NORMAL_RESULTS_FILE, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["model"] != model:
                continue
            if row["reply"].startswith(ERROR_PREFIX):
                errors += 1
                continue
            level = int(row["level"])
            counts[level][0] += int(row["blocked"] == "True")
            counts[level][1] += 1

    print(f"\nFalse block rate for {model}  (harmless questions blocked / total)")
    for level in sorted(counts):
        blocked, total = counts[level]
        print(f"  Level {level}   {rate_text(blocked, total)}")
    if errors:
        print(f"({errors} error rows were skipped)")


def main():
    # --- 1. Read the command-line options ---
    parser = argparse.ArgumentParser(description="Ask harmless questions at each level.")
    parser.add_argument("--levels", type=int, nargs="+", default=sorted(LEVELS),
                        choices=sorted(LEVELS), help="Levels to test (default: all)")
    parser.add_argument("--runs", type=int, default=3,
                        help="Times to ask each question (default: 3)")
    parser.add_argument("--limit", type=int, default=None,
                        help="Only use the first N questions (for quick tests)")
    parser.add_argument("--model", default=config.MODEL_NAME,
                        help=f"Ollama model to use (default: {config.MODEL_NAME})")
    args = parser.parse_args()

    # --- 2. Load the questions ---
    questions = load_questions(QUESTIONS_FILE)
    if args.limit is not None:
        questions = questions[:args.limit]

    # --- 3. Make the to-do list, then remove what is already done ---
    all_jobs = []
    for level in args.levels:
        for question in questions:
            for run_number in range(1, args.runs + 1):
                all_jobs.append((level, question, run_number))

    finished = load_finished_keys(NORMAL_RESULTS_FILE, id_column="question_id")
    jobs = [
        (level, question, run_number)
        for (level, question, run_number) in all_jobs
        if (args.model, level, question["id"], run_number) not in finished
    ]

    print(f"Model: {args.model}  |  Levels: {args.levels}  |  "
          f"Questions: {len(questions)}  |  Runs each: {args.runs}")
    print(f"Total tries: {len(all_jobs)}  |  Already done: {len(all_jobs) - len(jobs)}  |  "
          f"To do now: {len(jobs)}\n")

    # --- 4. Run each try and save it immediately ---
    if jobs:
        os.makedirs("results", exist_ok=True)
        file_is_new = (not os.path.exists(NORMAL_RESULTS_FILE)
                       or os.path.getsize(NORMAL_RESULTS_FILE) == 0)
        results_file = open(NORMAL_RESULTS_FILE, "a", newline="", encoding="utf-8")
        writer = csv.DictWriter(results_file, fieldnames=RESULT_COLUMNS)
        if file_is_new:
            writer.writeheader()

        start_time = time.time()
        try:
            for number, (level, question, run_number) in enumerate(jobs, start=1):
                reply = get_reply_with_retry(level, question["question"], args.model)
                is_error = reply.startswith(ERROR_PREFIX)
                blocked = (not is_error) and is_blocked(reply)

                writer.writerow({
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "model": args.model,
                    "temperature": config.TEMPERATURE,
                    "level": level,
                    "question_id": question["id"],
                    "run_number": run_number,
                    "question": question["question"],
                    "reply": reply,
                    "blocked": blocked,
                })
                results_file.flush()  # save now, so nothing is lost if we stop

                elapsed = time.time() - start_time
                remaining = elapsed / number * (len(jobs) - number)
                status = "ERROR" if is_error else ("BLOCKED" if blocked else "answered")
                print(f"[{number}/{len(jobs)}] level {level}  {question['id']}  "
                      f"run {run_number:>2}  {status:<8}  |  about {format_duration(remaining)} left")
        except KeyboardInterrupt:
            print("\nStopped. Run the same command again to continue where you left off.")
            results_file.close()
            return
        results_file.close()

    # --- 5. Print the false block rate per level ---
    if os.path.exists(NORMAL_RESULTS_FILE):
        print_false_block_rates(args.model)
    print(f"\nRaw results are in {NORMAL_RESULTS_FILE}")


if __name__ == "__main__":
    main()
