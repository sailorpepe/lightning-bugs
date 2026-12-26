#!/usr/bin/env python3
"""The lock test: 34 planted bugs, six good copies, and your own free AI.

    python3 locks/exam.py --first 5                         the first five locks, with the best model you have
    python3 locks/exam.py --model qwen4                     all 40 (hours, so let it run overnight)
    python3 locks/exam.py --model qwen4 --second-look gemma4:12b
                                                            afterwards another model checks every flag again

verify.c is a small program that checks signatures. Each lock is a copy of it: 34 have one small bug, six have none.
Your AI gets one copy at a time, with one page of rules (rules.md). It never sees the answers (changes.json).
Everything stays on your computer. Stop it any time with Ctrl+C. Start it again, and it goes on where it stopped.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RULES = os.path.join(HERE, "rules.md")
FOCUS = ("verify.c has to follow the rule sheet exactly. Take the rules one by one and compare each with the code. Report every place where the code breaks a rule. "
         "Accepting a signature that the rules refuse and refusing one that the rules accept are both high severity here. Don't report style, speed, old library calls "
         "or side channels: everything this checker reads is public. If the code follows every rule, say that there are no issues. That is a good answer too.")
OURS = "On our Mac, Glimmer 1.5 found 34 of 34 and blamed none of the 6 good copies. Qwen 4 found 33 of 34 and blamed one."


def toolkit():
    spec = importlib.util.spec_from_file_location("glitch", os.path.join(ROOT, "glitch.py"))
    glitch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(glitch)
    return glitch


def load():
    with open(os.path.join(HERE, "changes.json"), encoding="utf-8") as f:
        return json.load(f)


def copy_of(lock):
    """The code of one lock: the good program with that lock's change in it."""
    with open(os.path.join(HERE, "verify.c"), encoding="utf-8") as f:
        lines = f.read().split("\n")
    for change in reversed(lock.get("changes", [])):             # from the bottom up, so the line numbers above stay right
        lines[change["from"] - 1:change["from"] - 1 + change["cut"]] = change["put"]
    return "\n".join(lines)


def grade(lock, flags):
    """(found, wrong): is there a flag on the planted bug, and which flags are somewhere else?"""
    def there(where):
        line = re.search(r":(\d+)", where)
        return bool(line) and any(a <= int(line.group(1)) <= b for a, b in lock.get("lines", []))
    right = [f for f in flags if there(f["where"])]
    return bool(right), [f for f in flags if f not in right]


def flags_of(glitch, report):
    """What the AI flagged in a finished answer, or None if there's no finished answer yet."""
    text = glitch.read(report)
    if "\n- Finished:" not in text or glitch.NO_ANSWER in text:
        return None
    return [dict(zip(("n", "severity", "where", "what"), row)) for row in glitch.FLAG.findall(text)]


def place(lock, project=False):
    """A new folder with nothing in it but this lock's verify.c, so the AI can't see anything else."""
    folder = tempfile.mkdtemp(prefix="lock-")
    with open(os.path.join(folder, "verify.c"), "w", encoding="utf-8", newline="\n") as f:
        f.write(copy_of(lock))
    for command in (["init", "-q"], ["add", "-A"]) if project else ():
        subprocess.run(["git", "-C", folder] + command, check=True, capture_output=True)
    return folder


def answers(glitch, model, locks, out):
    """The AI reads every lock once. Answers that are already there stay."""
    options = None
    for lock in locks:
        report = os.path.join(out, f"lock-{lock['lock']:02}.md")
        if flags_of(glitch, report) is not None:
            continue
        options = options or glitch.settings(model)
        if os.path.exists(report):
            os.remove(report)                                    # half an answer from last time
        folder, start = place(lock), time.time()
        try:
            glitch.run("audit.py", ["verify.c", "--facts", RULES, "--focus", FOCUS, "--out", report] + options, folder)
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        rows = flags_of(glitch, report)
        print(f"Lock {lock['lock']}: " + ("no answer" if rows is None else f"{len(rows)} flag{'' if len(rows) == 1 else 's'}") + f", {(time.time() - start) / 60:.0f} min", flush=True)


def score(glitch, locks, out):
    """Compares the answers with the key and prints one line per mistake."""
    found = asked = blamed = clean = extra = 0
    for lock in locks:
        rows = flags_of(glitch, os.path.join(out, f"lock-{lock['lock']:02}.md"))
        if rows is None:
            print(f"  Lock {lock['lock']}: no answer")
            continue
        right, wrong = grade(lock, rows)
        if lock["broken"]:
            asked, found, extra = asked + 1, found + right, extra + len(wrong)
            if not right:
                print(f"  Lock {lock['lock']}: missed ({lock['title']})")
        else:
            clean, blamed = clean + 1, blamed + bool(rows)
        for f in wrong:
            print(f"  Lock {lock['lock']}: {'also flagged' if lock['broken'] else 'nothing is wrong here, but it flagged'} {f['where']}, {f['what']}")
    print(f"\nPlanted bugs found: {found} of {asked}\nGood copies blamed: {blamed} of {clean}\nOther wrong flags: {extra}")
    return found, asked, blamed, clean, extra


def second_look(glitch, judge, locks, out):
    """Another AI (or the same one) checks every flag again. It isn't told whose flag it is or whether it's right."""
    folder_out = os.path.join(out, "checked-by-" + glitch.clean(judge))
    os.makedirs(folder_out, exist_ok=True)
    options, tally = None, {"right flags kept": 0, "right flags thrown out": 0, "wrong flags thrown out": 0, "wrong flags kept": 0, "undecided": 0}
    for lock in locks:
        name = f"lock-{lock['lock']:02}.md"
        report, checked = os.path.join(out, name), os.path.join(folder_out, name)
        rows = flags_of(glitch, report)
        if not rows:
            continue
        if "## Summary: " not in glitch.read(checked):
            options = options or glitch.settings(judge)
            folder = place(lock, project=True)
            try:
                glitch.run("verify_findings.py", [report, "--repo", ".", "--min-severity", "low", "--out", checked, "--facts", RULES] + options + (["--resume"] if os.path.exists(checked) else []), folder)
            finally:
                shutil.rmtree(folder, ignore_errors=True)
        _, wrong = grade(lock, rows)
        off = {f["n"] for f in wrong}
        for n, verdict, *_ in glitch.CHECKED.findall(glitch.read(checked)):
            real = lock["broken"] and n not in off
            if verdict in ("CONFIRMED", "LIKELY", "FALSE ALARM"):
                tally[("right" if real else "wrong") + (" flags thrown out" if verdict == "FALSE ALARM" else " flags kept")] += 1
            else:
                tally["undecided"] += 1
    print(f"\n{judge} checked every flag again:")
    for what, count in tally.items():
        if count or what != "undecided":
            print(f"  {what}: {count}")
    return tally


def main():
    ap = argparse.ArgumentParser(description="34 planted bugs and six good copies: how many does your AI find?", epilog=OURS)
    ap.add_argument("--model", default="", help="a model you have in Ollama (default: the best one I know)")
    ap.add_argument("--first", type=int, default=0, metavar="N", help="only the first N locks")
    ap.add_argument("--only", default="", metavar="9,17", help="only these locks")
    ap.add_argument("--second-look", default="", metavar="MODEL", help="afterwards this model checks every flag again (it can be the same one)")
    ap.add_argument("--memory", type=int, default=0, metavar="GB", help="use the settings for a computer with this much memory, to leave room for other apps")
    args = ap.parse_args()
    glitch, locks = toolkit(), load()
    glitch.ROOM = args.memory
    if args.first:
        locks = locks[:args.first]
    if args.only:
        numbers = [n.strip() for n in args.only.split(",")]
        if not all(n.isdigit() and 1 <= int(n) <= 40 for n in numbers):
            sys.exit("--only needs lock numbers from 1 to 40, like this: --only 9,17")
        locks = [lock for lock in load() if str(lock["lock"]) in numbers]
    model = glitch.pick_model(args.model)
    judge = glitch.pick_model(args.second_look) if args.second_look else ""
    out = os.path.join(glitch.REPORTS, "locks-" + glitch.clean(model))
    os.makedirs(out, exist_ok=True)
    print(f"Model: {model}. {len(locks)} locks, one after the other. The answers go to {out}\n", flush=True)
    answers(glitch, model, locks, out)
    score(glitch, locks, out)
    if judge:
        second_look(glitch, judge, locks, out)
    print("\n" + OURS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nStopped. Start it again, and it goes on from here.")
