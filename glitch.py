#!/usr/bin/env python3
"""glitch.py: a free AI on your own computer looks for bugs in code, then tries to prove itself wrong.

  python3 glitch.py --practice             test your AI model first: ten planted bugs, ten good look-alikes
  python3 glitch.py path/to/code           look for bugs in a file or a folder
  python3 glitch.py path/to/project --changes v1.0..v1.1
                                           only in what changed between two versions (git projects)
  python3 glitch.py path/to/code --fast    first flags only, no second look
  python3 glitch.py --model NAME ...       use another model you have in Ollama

It runs on your computer with Ollama, and your code never leaves it. It only reads code: it never changes it and never
runs it. Most flags are false alarms, and it misses bugs too. This is not a security audit.

Free, as is, without any warranty (see LICENSE). Use it on your own code, or on open code that anyone may read.
"""
import argparse
import datetime
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.dont_write_bytecode = True

NAME = "Glitch"
VOICE = {
    "start": "Everyone says this code is fine. Let me see for myself.",
    "practice": "I don't trust a new model until I've tested it. Ten bugs planted on purpose, and ten pieces of good code that look just like them.",
    "ready": "This one can hunt.",
    "close": "Usable. Question everything it tells you, which you should be doing anyway.",
    "weak": "This model isn't good enough. Expect noise, and don't trust a clean result.",
    "second": "Now I argue with myself. Every flag gets a second look, and the job is to prove it wrong.",
    "none": "Nothing stood out. That doesn't mean the code is safe. It means I didn't see anything.",
    "standing": "I argued against all of these and they're still standing. They can still be wrong, so open the code and read it.",
    "thrown": "I talked myself out of every one. I've thrown out real bugs before, so they're in the report if you want to look.",
    "bye": "Don't trust the crowd. Don't trust me either. Read the code."
}

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = HERE                                      # the folder with tools/ and practice/
TOOLS, PRACTICE = os.path.join(KIT, "tools"), os.path.join(KIT, "practice")
REPORTS = os.path.join(HERE, "reports")
SCORES = os.path.join(REPORTS, "practice.json")
SHARE = "https://github.com/sailorpepe/lightning-bugs/issues/new?template=share-your-numbers.md"
OLLAMA = "http://127.0.0.1:11434"
BUILT_WITH = ["muse-glimmer-1.5", "qwen4"]      # the two models these tools were built and tested with, the better one first
DID_WELL = ["gemma4:12b", "gpt-oss:20b"]        # smaller ones that did well in our practice runs (the scores are in the README)
MOST_FILES = 400
ROOM = 0                                        # --memory
SKIP = {"node_modules", "venv", "env", "dist", "build", "target", "vendor", "third_party", "out", "coverage", "__pycache__"}


def say(line):
    print(f"\n{NAME}: {line}", flush=True)


def clean(text, most=40):
    """A name that is safe in a file name, whatever the project is called."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip("-.")[:most] or "code"


# ---------- the model ----------

def ollama(path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(OLLAMA + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.load(resp)


def memory_gb():
    """This computer's memory, or 0 if it can't tell."""
    if ROOM:
        return ROOM
    try:
        if sys.platform == "darwin":
            return int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout) / 2**30
        if os.name == "nt":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                    (n, ctypes.c_ulonglong) for n in ("total", "free", "page", "page_free", "virt", "virt_free", "ext")]
            s = Status()
            s.length = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            return s.total / 2**30
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except Exception:  # noqa: BLE001 - an unknown computer just gets the careful settings
        return 0


def pick_model(asked):
    """The model to hunt with: the one asked for, else one these tools were built with, else the one that did best in practice."""
    try:
        listed = ollama("/api/tags").get("models", [])
    except (OSError, ValueError):
        sys.exit("I can't reach Ollama. Open the Ollama app and try again. It's free: https://ollama.com")
    cloud = re.compile(r"[:-]cloud$", re.I)                      # Ollama lists its cloud models too, and those would get to see your code
    away = {m["name"] for m in listed if m.get("remote_host") or m.get("remote_model") or cloud.search(m["name"])}
    have = {m["name"]: m.get("size", 0) for m in listed if m["name"] not in away}
    if asked and (cloud.search(asked) or asked in away or asked + ":latest" in away):
        sys.exit(f"{asked} runs in Ollama's cloud, so your code would leave this computer. Pick a model that runs here.")
    full = lambda name: name if name in have else name + ":latest" if name + ":latest" in have else ""
    if asked:
        return full(asked) or sys.exit(f"{asked} isn't in Ollama on this computer. Get it with: ollama pull {asked}")
    room = memory_gb() or 16
    for good in BUILT_WITH + DID_WELL:
        for name, size in have.items():
            if good in (name, name.split(":")[0]) and size / 2**30 * 1.4 < room:
                return name
    tested = [(s["found"] - s["blamed"], name) for name, s in scores().items() if name in have and s["level"] != "weak"]
    if tested:
        return max(tested)[1]
    big_enough(room)
    best = "gemma4:12b" if room < 30 else "muse-glimmer-1.5:30b-nvfp4" if sys.platform == "darwin" else "muse-glimmer-1.5"
    sys.exit(f"I need an AI model first. The best one we've tested for a computer like this one: ollama pull {best}")


def big_enough(room):
    if room and room < 15:
        sys.exit(f"This computer has {room:.0f} GB of memory. Hunting needs at least 16, so I'd only waste your time here.")


def settings(model):
    """How much the model may read and write at once, and how it thinks. A smaller computer gets smaller bites."""
    room = memory_gb()
    big_enough(room)
    ctx, most = (131072, 32768) if room >= 60 else (65536, 24576) if room >= 40 else (32768, 16384)
    try:
        about = ollama("/api/show", {"model": model})
    except (OSError, ValueError):
        about = {}
    longest = next((v for k, v in (about.get("model_info") or {}).items() if k.endswith(".context_length") and isinstance(v, int)), ctx)
    if longest < 32768:
        sys.exit(f"{model} can only read {longest:,} tokens at once. Hunting needs 32,768 or more, so pick another model with --model.")
    if longest < ctx:
        ctx, most = (65536, 24576) if longest >= 65536 else (32768, 16384)
    can = (about.get("thinking") or {}).get("values") or []      # newer versions of Ollama list what a model accepts
    think = "high" if "high" in can or model.split(":")[0] in BUILT_WITH + ["gpt-oss"] else "on" if "thinking" in about.get("capabilities", []) else "off"
    return ["--model", model, "--ctx", ctx, "--max-tokens", most, "--think", think]


# ---------- the tools ----------

def tools():
    """The hunting tools as modules, for the few things this file shares with them (how to call git safely, what counts as code)."""
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    import audit
    import verify_findings
    return audit, verify_findings


def git(folder, *args):
    """What git says about a folder, or None. It never starts programs that a stranger's project names in its settings."""
    audit, _ = tools()
    try:
        res = subprocess.run(audit.GIT + ["-C", folder, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=audit.GIT_ENV)
    except OSError:
        return None
    return res.stdout if res.returncode == 0 else None


def run(tool, args, folder):
    """Runs one of the hunting tools. Its progress shows on the screen; its full answers go into the report."""
    cmd = [sys.executable, "-B", os.path.join(TOOLS, tool)] + [str(a) for a in args]
    return subprocess.run(cmd, cwd=folder, stdout=subprocess.DEVNULL, env={**os.environ, "PYTHONIOENCODING": "utf-8"}).returncode


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


FLAG = re.compile(r"^\| (\d+) \| (critical|high|medium|low) \| `([^`]*)` \| (.*?) \| \d+ \|$", re.M)
CHECKED = re.compile(r"^\| (\d+) \| (CONFIRMED|LIKELY|CAN'T TELL|FALSE ALARM|NO ANSWER|NOT CHECKED) \| \w+ -> (\S+) \| (.*?) \| `([^`]*)` \| (.*?) \| \d+ \|$", re.M)


NO_ANSWER = "(no answer: the model used everything"


def flags(report):
    """The first look's flags as (severity, place, what), or None if it didn't finish."""
    text = read(report)
    if "\n- Finished:" not in text:
        return None
    return [(sev, where, what) for _, sev, where, what in FLAG.findall(text)]


# ---------- practice ----------

def grade(rows):
    """(bugs found, bugs missed, good pieces it blamed). A flag anywhere else doesn't count either way."""
    with open(os.path.join(PRACTICE, "key.json"), encoding="utf-8") as f:
        key = json.load(f)
    hit = set()
    for _, where, what in rows:
        file, _, line = where.rpartition(":")
        line = int(line) if line.isdigit() else 0
        for i, k in enumerate(key):
            if os.path.basename(file) == k["file"] and (k["from"] <= line <= k["to"] or line in k["also"]):
                if k["kind"] == "fine" or re.search(k["words"], what, re.I):
                    hit.add(i)
    pick = lambda kind, wanted: [k["name"] for i, k in enumerate(key) if k["kind"] == kind and (i in hit) == wanted]
    return pick("bug", True), pick("bug", False), pick("fine", True)


def scores():
    try:
        return json.loads(read(SCORES) or "{}")
    except ValueError:
        return {}


def computer():
    return f"{ {'Darwin': 'Mac'}.get(platform.system(), platform.system()) } {platform.machine()}, {memory_gb():.0f} GB"


def practice(model, opts):
    say(VOICE["practice"])
    os.makedirs(REPORTS, exist_ok=True)
    out = os.path.join(REPORTS, f"practice-{clean(model)}.md")
    if os.path.exists(out):
        os.remove(out)
    start = time.time()
    run("audit.py", ["shop.py", "cart.js", "Vault.sol", "--out", out] + opts, PRACTICE)
    minutes, rows = (time.time() - start) / 60, flags(out)
    if rows is None or NO_ANSWER in read(out):
        say(f"{model} didn't finish the practice test, so I can't use it. Try another model with --model.")
        return None
    found, missed, blamed = grade(rows)
    level = "ready" if len(found) >= 8 and len(blamed) <= 2 else "close" if len(found) >= 6 and len(blamed) <= 4 else "weak"
    print(f"\n  Bugs found: {len(found)} of 10" + (f" (missed: {', '.join(missed)})" if missed else ""))
    print(f"  Good code blamed: {len(blamed)} of 10" + (f" ({', '.join(blamed)})" if blamed else ""))
    say(VOICE[level])
    print(f"\n  Help other people choose a model. Share this line: {SHARE}\n"
          f"  {model} | {len(found)} of 10 bugs found | {len(blamed)} of 10 good pieces blamed | {minutes:.1f} min | {computer()}")
    book = scores()
    book[model] = {"found": len(found), "missed": missed, "blamed": len(blamed), "blamed_for": blamed, "minutes": round(minutes, 1),
                   "level": level, "settings": [str(o) for o in opts[2:]], "date": datetime.date.today().isoformat()}
    with open(SCORES, "w", encoding="utf-8") as f:
        json.dump(book, f, indent=1)
    return level


# ---------- the hunt ----------

def workplace(target, kinds, changes=""):
    """(folder to work in, files to read there, temporary folder or ""). The second look searches the project for related code, which
    needs git. Code outside a git project, or in a folder the project ignores, gets a temporary copy, deleted afterwards."""
    is_code = lambda p: p.rsplit(".", 1)[-1].lower() in kinds and ".min." not in p
    target = os.path.realpath(os.path.expanduser(target))
    if not os.path.exists(target):
        sys.exit(f"I can't find {target}")
    folder = target if os.path.isdir(target) else os.path.dirname(target)
    top = (git(folder, "rev-parse", "--show-toplevel") or "").strip()
    if top:
        top = os.path.realpath(top)
        # the project's files, and new ones git doesn't know yet, but not what it was told to ignore
        listed = git(top, "--literal-pathspecs", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", os.path.relpath(target, top)) or ""
        files = [p for p in dict.fromkeys(listed.split("\0"))
                 if p and is_code(p) and not SKIP & set(p.lower().split("/")[:-1]) and os.path.isfile(os.path.join(top, p))]
        if files or changes:
            return top, files, ""
    if os.path.isdir(target):
        files = []
        for here, dirs, names in os.walk(target):
            dirs[:] = sorted(d for d in dirs if d.lower() not in SKIP and not d.startswith("."))
            files += [os.path.relpath(os.path.join(here, n), target) for n in sorted(names) if is_code(n)]
            if len(files) > MOST_FILES:
                break
        beside = files
    else:
        files = [os.path.basename(target)]
        beside = files + [n for n in sorted(os.listdir(folder)) if is_code(n) and n != files[0]][:MOST_FILES]
    if not files or len(files) > MOST_FILES:
        return folder, files, ""
    copy = tempfile.mkdtemp(prefix="glitch_")
    for name in beside:
        source = os.path.join(folder, name)
        if os.path.isfile(source) and os.path.getsize(source) < 3_000_000:
            os.makedirs(os.path.dirname(os.path.join(copy, name)), exist_ok=True)
            shutil.copyfile(source, os.path.join(copy, name))
    if git(copy, "init", "-q") is not None:
        git(copy, "add", "-A")
    return copy, [f for f in files if os.path.exists(os.path.join(copy, f))], copy


def second_look(report, out, folder, opts):
    run("verify_findings.py", [report, "--repo", ".", "--min-severity", "low", "--out", out] + opts, folder)
    return [(verdict, sev, who, where, what) for _, verdict, sev, who, where, what in CHECKED.findall(read(out))]


def hunt(target, model, opts, changes="", fast=False, most_parts=20):
    folder, files, temp = workplace(target, set(tools()[1].CODE_FILES), changes)
    try:
        if changes and (temp or git(folder, "rev-parse", "--git-dir") is None):
            sys.exit("--changes compares two versions, so it only works inside a git project.")
        if not files and not changes:
            sys.exit("I don't see any code there that I can read.")
        if len(files) > MOST_FILES and not changes:
            sys.exit(f"That's more than {MOST_FILES} files. Point me at one folder, or at what changed: --changes OLD..NEW")
        if changes and not fast:
            new = changes.split("..", 1)[1] if ".." in changes else "HEAD"
            commit = git(folder, "rev-parse", "--verify", "--quiet", new + "^{commit}")
            if commit and commit != git(folder, "rev-parse", "HEAD"):
                sys.exit(f"The second look reads the files as they are now, so switch to {new} first (git checkout {new}), or use --fast.")
        full = os.path.realpath(os.path.expanduser(target))
        name = clean(os.path.basename(full))
        out = first = os.path.join(REPORTS, f"{datetime.datetime.now():%Y-%m-%d_%H%M%S}-{name}")
        while os.path.exists(out):
            out = f"{first}-{int(out[len(first) + 1:] or 1) + 1}"
        os.makedirs(out)
        at = lambda part: os.path.join(out, part)

        say(VOICE["start"])
        part = [] if full == folder else [os.path.relpath(full, folder)]
        what = ["--diff", changes, "--repo", "."] + part if changes else files
        code = run("audit.py", what + ["--out", at("1-flags.md"), "--batch-tokens", 30000, "--max-parts", most_parts] + opts, folder)
        rows = flags(at("1-flags.md"))
        if rows is None:
            sys.exit(f"The hunt didn't finish (code {code}). " + (f"What it got to is in {out}" if os.listdir(out) else "The reason is above."))
        looked, notes = [], []
        if not fast:
            if git(folder, "rev-parse", "--git-dir") is None:
                say("There's no git on this computer, so I can't take a second look. Install git and run me again.")
                fast = True
            else:
                say(VOICE["second"])
                if rows:
                    looked = second_look(at("1-flags.md"), at("2-second-look.md"), folder, opts)
                run("side_notes.py", [at("1-flags.md"), "--repo", ".", "--out", at("3-notes.md")], folder)
                if re.search(r"^1\. \[low\] Side note:", read(at("3-notes.md")), re.M):
                    notes = second_look(at("3-notes.md"), at("4-notes-second-look.md"), folder, opts)
        write_up(out, name, model, rows, looked + notes, fast, read(at("1-flags.md")).count(NO_ANSWER))
    finally:
        if temp:
            shutil.rmtree(temp, ignore_errors=True)


def write_up(out, name, model, rows, looked, fast, unread=0):
    standing = [r for r in looked if r[0] in ("CONFIRMED", "LIKELY")]
    unsure = [r for r in looked if r[0] in ("CAN'T TELL", "NO ANSWER", "NOT CHECKED")]
    thrown = [r for r in looked if r[0] == "FALSE ALARM"]
    tidy = lambda what: re.sub(r"^Side note: *", "", what)
    lines = [f"# Bug hunt: {name}", "", f"By {NAME}, on {datetime.date.today().isoformat()}, with {model}.", ""]
    mark = scores().get(model)
    lines += [f"In practice, this model found {mark['found']} of 10 bugs and blamed {mark['blamed']} of 10 good pieces." if mark
              else "This model hasn't done the practice run yet, so nobody knows how good it is.", ""]
    if unread:
        lines += [f"**{unread} part(s) of the code got no answer from the model, so they weren't really read.**", ""]
    if fast:
        lines += [f"**{len(rows)} flags, and no second look.**", ""]
        lines += [f"- [{sev}] `{where}` {what}" for sev, where, what in rows]
        verdict = VOICE["none"] if not rows else f"{len(rows)} flags, straight from the first look. Most of them will be wrong."
    else:
        lines += [f"**{len(looked)} flags and side notes. {len(standing)} still standing, {len(unsure)} unclear, {len(thrown)} thrown out.**", ""]
        if standing:
            lines += ["## Still standing: read these first", ""]
            lines += [f"- **{verdict}** [{sev}] `{where}` {tidy(what)} (who can trigger it: {who})" for verdict, sev, who, where, what in standing] + [""]
        if unsure:
            lines += ["## Unclear: it needed code it wasn't shown", ""]
            lines += [f"- `{where}` {tidy(what)}" for _, _, _, where, what in unsure] + [""]
        if thrown:
            lines += [f"## Thrown out: {len(thrown)}", "", "Leave these for last. In our own hunts, a few real bugs ended up here.", ""]
            lines += [f"- `{where}` {tidy(what)}" for _, _, _, where, what in thrown] + [""]
        verdict = VOICE["none"] if not looked else VOICE["standing"] if standing else VOICE["thrown"]
    lines += ["## Before you tell anyone", "",
              "1. Open the code and read it. If you can't explain the bug in your own words, it isn't ready.",
              "2. Make it happen in a test copy, if you can.",
              "3. If it could cost someone money, crash other people's computers or leak something private, tell the makers privately. Look for a SECURITY.md file.",
              "4. No flags doesn't mean no bugs. Never treat this as proof that code or a contract is safe.",
              "5. This report can be wrong in both directions, and it comes without any warranty.", "",
              "The full answers are in the numbered files next to this one.", ""]
    with open(os.path.join(out, "SUMMARY.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    if fast:
        print(f"\n  {len(rows)} flags, no second look")
    else:
        print(f"\n  {len(looked)} flags and side notes: {len(standing)} still standing, {len(unsure)} unclear, {len(thrown)} thrown out")
        for v, sev, who, where, what in standing:
            print(f"  - {where}  {tidy(what)}")
    if unread:
        print(f"  {unread} part(s) got no answer, so that code wasn't really read")
    say(verdict)
    print(f"\n  Start with: {os.path.join(out, 'SUMMARY.md')}")
    say(VOICE["bye"])


def main():
    ap = argparse.ArgumentParser(description="A free AI on your own computer looks for bugs in code, then tries to prove itself wrong.",
                                 epilog="Most flags are false alarms, and it misses bugs too. This is not a security audit.")
    ap.add_argument("target", nargs="?", help="the file or folder to hunt in")
    ap.add_argument("--practice", action="store_true", help="test the model on ten planted bugs and ten good look-alikes")
    ap.add_argument("--changes", metavar="OLD..NEW", default="", help="hunt only in what changed between two versions of a git project")
    ap.add_argument("--fast", action="store_true", help="first flags only, no second look")
    ap.add_argument("--model", default="", help="a model you have in Ollama (default: the best one I know)")
    ap.add_argument("--max-parts", type=int, default=20, help="stop if the job needs more model calls than this (default 20)")
    ap.add_argument("--memory", type=int, default=0, metavar="GB", help="use the settings for a computer with this much memory, to leave room for other apps")
    args = ap.parse_args()
    global ROOM
    ROOM = args.memory
    if not os.path.isdir(TOOLS):
        sys.exit("The tools folder is missing. Keep glitch.py in the lightning-bugs folder.")
    if not args.target and not args.practice:
        print(__doc__.strip())
        return
    model = pick_model(args.model)
    opts = settings(model)
    print(f"Model: {model}")
    if args.practice or model not in scores():      # a model it has never tested gets tested first
        level = practice(model, opts)
        if level is None or not args.target:
            return
        if level == "weak":
            say(f"I'll still hunt, but don't expect much from {model}.")
    hunt(args.target, model, opts, args.changes, args.fast, args.max_parts)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped. Whatever was finished is in the reports folder.")
        sys.exit(130)
