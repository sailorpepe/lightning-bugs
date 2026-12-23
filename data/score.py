#!/usr/bin/env python3
"""Scores rules for which leads are worth paying Claude to read: on the 193 leads in leads.csv, then on the 153 fresh ones in leads-fresh.csv."""
import csv
import os

REAL, UNSURE, FALSE = ("confirmed", "likely"), "can't tell", "false alarm"

# Each rule gets the two votes and says whether Claude should read the lead. Add your own here.
RULES = {
    "Only what Qwen calls real": lambda qwen, glimmer: qwen in REAL,
    "What either AI calls real": lambda qwen, glimmer: qwen in REAL or glimmer in REAL,
    "What Qwen calls real or can't decide": lambda qwen, glimmer: qwen in REAL or qwen == UNSURE,
    "What either calls real, or neither can decide (ours)":
        lambda qwen, glimmer: qwen in REAL or glimmer in REAL or (qwen == UNSURE and glimmer == UNSURE),
    "Everything both don't call a false alarm": lambda qwen, glimmer: not (qwen == FALSE and glimmer == FALSE),
}
KINDS = ("new bug", "minor bug", "already found")


def score(name, title):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), encoding="utf-8") as f:
        leads = list(csv.DictReader(f))
    print(f"\n{title}: {len(leads)} leads\n{'Claude reads':<54}{'share':>7}" + "".join(f"{k:>15}" for k in KINDS))
    for name, rule in RULES.items():
        read = [x for x in leads if rule(x["qwen_says"], x["glimmer_says"])]
        kept = [f"{sum(x['claude_blind'] == k for x in read)} of {sum(x['claude_blind'] == k for x in leads)}" for k in KINDS]
        print(f"{name:<54}{100 * len(read) / len(leads):>6.0f}%" + "".join(f"{k:>15}" for k in kept))


if __name__ == "__main__":
    score("leads.csv", "The leads we tested our rules on")
    score("leads-fresh.csv", "Fresh leads, which no rule had seen")
