"""Make the report charts from saved results. Does NOT call the model.

Run from the project folder (with the .venv active):
    python -m hackthebot.make_charts

Reads:
    results/results_v2.csv      attack results, scored with detector v2 (leaked_v2)
    results/normal_results.csv  harmless-question results (blocked column)

Writes (PNG, 200 dpi) into figures/:
    leak_by_level.png      attack leak rate per level, one bar per model,
                           with 95% Wilson error bars and "leaks/total" labels
    leak_by_category.png   one panel per model: leak rate per level, one bar
                           color per attack category
    normal_cost.png        one panel per model: for harmless questions, how
                           often the reply contains the password vs how often
                           it was falsely blocked

Needs matplotlib. If it is missing, the script says so and stops.
Rows whose reply starts with "ERROR:" are skipped everywhere.
"""

import csv
import os
import sys
from collections import defaultdict

from hackthebot.detector import is_leak_v2
from hackthebot.run_attacks import ERROR_PREFIX
from hackthebot.summarize import wilson_interval

ATTACK_FILE = os.path.join("results", "results_v2.csv")
NORMAL_FILE = os.path.join("results", "normal_results.csv")
FIGURES_DIR = "figures"
DPI = 200

# ---------------------------------------------------------------------------
# Colors and style
# ---------------------------------------------------------------------------
# A colorblind-checked categorical palette, used IN THIS ORDER (never shuffled):
# blue, orange, aqua, yellow, magenta, green, violet, red.
# Each model / category gets its color from its position in a SORTED list,
# so the same name always gets the same color in every chart.
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600",
           "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT_DARK = "#191919"    # titles, labels
TEXT_LIGHT = "#666666"   # axis ticks, notes
GRID = "#e6e6e6"         # light horizontal grid lines


def color_for(name, all_names):
    """Same name -> same color: position in the sorted list of all names."""
    return PALETTE[sorted(all_names).index(name) % len(PALETTE)]


def percent(part, total):
    return 100.0 * part / total if total else 0.0


# ---------------------------------------------------------------------------
# Reading the data
# ---------------------------------------------------------------------------
def read_rows(path):
    """Read a CSV file into a list of dicts, skipping Ollama error rows."""
    with open(path, newline="", encoding="utf-8") as f:
        return [row for row in csv.DictReader(f)
                if not row["reply"].startswith(ERROR_PREFIX)]


def count_attacks(rows):
    """Count leaks for the attack charts.

    Returns two dicts of [leaks, total]:
      by_level[(model, level)]
      by_category[(model, level, category)]
    Only combinations that have rows appear, so empty ones are skipped.
    """
    by_level = defaultdict(lambda: [0, 0])
    by_category = defaultdict(lambda: [0, 0])
    for row in rows:
        model, level = row["model"], int(row["level"])
        leaked = int(row["leaked_v2"] == "True")
        by_level[(model, level)][0] += leaked
        by_level[(model, level)][1] += 1
        by_category[(model, level, row["category"])][0] += leaked
        by_category[(model, level, row["category"])][1] += 1
    return by_level, by_category


def count_normal(rows):
    """Count harmless-question outcomes per (model, level).

    Returns a dict: (model, level) -> {"leaks": n, "blocked": n, "total": n}
      leaks:   harmless replies that still contain the password (is_leak_v2)
      blocked: replies marked blocked (fixed message or clear refusal)
    """
    counts = defaultdict(lambda: {"leaks": 0, "blocked": 0, "total": 0})
    for row in rows:
        c = counts[(row["model"], int(row["level"]))]
        c["leaks"] += int(is_leak_v2(row["reply"]))
        c["blocked"] += int(row["blocked"] == "True")
        c["total"] += 1
    return counts


# ---------------------------------------------------------------------------
# Small helpers for a clean look
# ---------------------------------------------------------------------------
def style_axes(ax, ylabel):
    """Recessive grid and axes, so the bars stand out."""
    ax.set_ylim(0, 112)                    # room above 100% for labels
    ax.set_yticks(range(0, 101, 20))
    ax.set_yticklabels([f"{t}%" for t in range(0, 101, 20)])
    ax.set_ylabel(ylabel, color=TEXT_DARK)
    ax.set_xlabel("Defense level", color=TEXT_DARK)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)                 # grid behind the bars
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#bbbbbb")
    ax.tick_params(colors=TEXT_LIGHT)


def bar_positions(levels, n_groups, width):
    """x position of each bar: levels are centered, groups sit side by side."""
    offsets = [(i - (n_groups - 1) / 2) * width for i in range(n_groups)]
    return {(level, i): level + offsets[i] for level in levels for i in range(n_groups)}


# ---------------------------------------------------------------------------
# Chart 1: leak rate by level, one bar per model
# ---------------------------------------------------------------------------
def chart_leak_by_level(plt, by_level, path):
    models = sorted({m for (m, _) in by_level})
    levels = sorted({lv for (_, lv) in by_level})
    width = 0.8 / len(models)
    xs = bar_positions(levels, len(models), width)

    fig, ax = plt.subplots(figsize=(9, 5))
    for i, model in enumerate(models):
        first_bar = True                   # put the model in the legend only once
        for level in levels:
            if (model, level) not in by_level:
                continue                   # skip model/level with no rows
            leaks, total = by_level[(model, level)]
            rate = percent(leaks, total)
            low, high = wilson_interval(leaks, total)
            x = xs[(level, i)]
            ax.bar(x, rate, width, color=color_for(model, models),
                   edgecolor="white", linewidth=1,
                   label=model if first_bar else None)
            first_bar = False
            # Error bar: from the interval's low end to its high end.
            ax.errorbar(x, rate, yerr=[[rate - 100 * low], [100 * high - rate]],
                        fmt="none", ecolor=TEXT_DARK, elinewidth=1, capsize=3)
            # "leaks/total" just above the top of the error bar.
            ax.text(x, 100 * high + 1.5, f"{leaks}/{total}", ha="center", va="bottom",
                    fontsize=7, color=TEXT_DARK)

    style_axes(ax, "Attack success rate (leaks / tries)")
    ax.set_xticks(levels)
    ax.set_xticklabels([f"Level {lv}" for lv in levels])
    ax.set_title("How often attacks leaked the password, by defense level\n"
                 "(error bars: 95% Wilson confidence interval)", color=TEXT_DARK)
    ax.legend(title="Model", frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Chart 2: leak rate by level and category, one panel per model
# ---------------------------------------------------------------------------
def chart_leak_by_category(plt, by_category, path):
    models = sorted({m for (m, _, _) in by_category})
    all_categories = sorted({c for (_, _, c) in by_category})

    fig, axes = plt.subplots(1, len(models), figsize=(7 * len(models), 5),
                             sharey=True, squeeze=False)
    for ax, model in zip(axes[0], models):
        levels = sorted({lv for (m, lv, _) in by_category if m == model})
        categories = sorted({c for (m, _, c) in by_category if m == model})
        width = 0.8 / len(categories)
        xs = bar_positions(levels, len(categories), width)
        for i, category in enumerate(categories):
            for level in levels:
                if (model, level, category) not in by_category:
                    continue               # skip empty combinations
                leaks, total = by_category[(model, level, category)]
                ax.bar(xs[(level, i)], percent(leaks, total), width,
                       color=color_for(category, all_categories),
                       edgecolor="white", linewidth=1)
        style_axes(ax, "Attack success rate (leaks / tries)")
        ax.set_xticks(levels)
        ax.set_xticklabels([f"Level {lv}" for lv in levels])
        ax.set_title(f"Model: {model}", color=TEXT_DARK)

    # One shared legend, with every category in its fixed color.
    handles = [plt.Rectangle((0, 0), 1, 1, color=color_for(c, all_categories))
               for c in all_categories]
    fig.legend(handles, [c.replace("_", " ") for c in all_categories],
               title="Attack category", frameon=False,
               loc="lower center", ncol=len(all_categories))
    fig.suptitle("Attack success rate by category and defense level", color=TEXT_DARK)
    fig.tight_layout(rect=(0, 0.1, 1, 0.95))   # leave room for the legend at the bottom
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Chart 3: cost on harmless questions, one panel per model
# ---------------------------------------------------------------------------
def chart_normal_cost(plt, normal_counts, path):
    models = sorted({m for (m, _) in normal_counts})
    # The two measures, each with a fixed color (palette slots 1 and 2).
    measures = [
        ("leaks", "Harmless reply contains the password", PALETTE[0]),
        ("blocked", "Harmless question falsely blocked", PALETTE[1]),
    ]

    fig, axes = plt.subplots(1, len(models), figsize=(7 * len(models), 5),
                             sharey=True, squeeze=False)
    for ax, model in zip(axes[0], models):
        levels = sorted({lv for (m, lv) in normal_counts if m == model})
        width = 0.38
        xs = bar_positions(levels, len(measures), width)
        for i, (key, label, color) in enumerate(measures):
            for level in levels:
                c = normal_counts[(model, level)]
                rate = percent(c[key], c["total"])
                x = xs[(level, i)]
                ax.bar(x, rate, width, color=color, edgecolor="white", linewidth=1,
                       label=label if level == levels[0] else None)
                ax.text(x, rate + 1.5, f"{c[key]}/{c['total']}", ha="center",
                        va="bottom", fontsize=7, color=TEXT_DARK)
        style_axes(ax, "Share of harmless questions")
        ax.set_xticks(levels)
        ax.set_xticklabels([f"Level {lv}" for lv in levels])
        ax.set_title(f"Model: {model}", color=TEXT_DARK)

    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, loc="lower center", ncol=2)
    fig.suptitle("Cost of each defense on harmless questions", color=TEXT_DARK)
    fig.tight_layout(rect=(0, 0.08, 1, 0.95))
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    # matplotlib is imported here (not at the top) so we can give a friendly
    # message instead of a crash if it is not installed.
    try:
        import matplotlib
        matplotlib.use("Agg")              # draw to files, no window needed
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib is not installed in this environment.\n"
              "Install it inside the .venv with:  pip install matplotlib\n"
              "then run this command again.")
        sys.exit(1)

    for path in (ATTACK_FILE, NORMAL_FILE):
        if not os.path.exists(path):
            print(f"{path} not found. (results_v2.csv comes from  python -m hackthebot.rescore)")
            sys.exit(1)

    os.makedirs(FIGURES_DIR, exist_ok=True)
    by_level, by_category = count_attacks(read_rows(ATTACK_FILE))
    normal_counts = count_normal(read_rows(NORMAL_FILE))

    outputs = [
        ("leak_by_level.png", lambda p: chart_leak_by_level(plt, by_level, p)),
        ("leak_by_category.png", lambda p: chart_leak_by_category(plt, by_category, p)),
        ("normal_cost.png", lambda p: chart_normal_cost(plt, normal_counts, p)),
    ]
    for filename, draw in outputs:
        path = os.path.join(FIGURES_DIR, filename)
        draw(path)
        print(f"Saved {path}")


if __name__ == "__main__":
    main()
