#!/usr/bin/env python3
"""audit.py: ask a free AI model on your own computer (through Ollama) for a security review of code.

Your code stays on your computer: this only talks to Ollama at 127.0.0.1:11434. It only reads your code: it never
edits a file and never runs anything in the project (git is used read-only).

Review files:
  python3 audit.py path/to/server.js
  python3 audit.py --focus "reentrancy and who can call mint" contracts/*.sol
  python3 audit.py src/wallet.cpp:4850-5000 src/backup.cpp:300-420
  (file:START-END reviews just those lines and keeps the real line numbers)

Review what changed between two versions (a git diff), one area at a time:
  python3 audit.py --diff v1.0..v1.1 src/wallet --dry-run
  (the paths after the versions narrow the diff; --dry-run shows the size first)

The report is printed and also saved in the reports/ folder next to this file (or where --out says).
Treat every finding as a lead to check by hand, not a verdict.
"""
import argparse
import datetime
import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPORTS = os.path.join(HERE, "reports")
OLLAMA_CHAT = "http://127.0.0.1:11434/api/chat"
DEFAULT_MODEL = "qwen4"
DEFAULT_CTX = 131072        # fixed: changing it between calls makes Ollama reload the model
DEFAULT_MAX_TOKENS = 32768  # thinking + answer per call; stops a runaway "thinking" loop
CALL_TIME_LIMIT = 30 * 60   # seconds per model call
MAX_FILE_BYTES = 3_000_000
CHARS_PER_TOKEN = 3         # cautious estimate for code
NOTES_CHARS = 60000         # how much of a cut-off reasoning trail to hand back for the write-up
DIFF_CONTEXT_LINES = 20

# Every git call starts like this. It never touches the project's index, and it never starts a program that the
# project's own git settings name: a folder you downloaded can carry such settings.
GIT = ["git", "--no-optional-locks", "-c", "core.fsmonitor=false"]
GIT_ENV = {**os.environ, "GIT_ALLOW_PROTOCOL": "none", "GIT_NO_LAZY_FETCH": "1"}

# These rules are worded for coin software (peers, miners, wallets). Reword them to fit your own project.
SEVERITY_RUBRIC = """Severity rulebook. First decide WHO can trigger the problem and WHAT they actually get, then pick the severity:
- critical: a remote peer or a miner can steal or destroy funds, split consensus, or crash many nodes at once.
- high: a remote peer can crash or stall a node, or funds can be lost or stolen with little access.
- medium: a privacy leak to outsiders; a crash or wrong result caused by untrusted data that a service passes in; someone holding the wallet file learns more than the file already exposes.
- low: a crash or wrong result that needs trusted RPC or GUI access (those users already control the wallet); cosmetic or logging problems.
- none: not a bug. Nothing observable goes wrong for anyone, because a check elsewhere prevents it, the path is unreachable, or the behaviour is by design. A code quirk that has no effect is still none: say the quirk is real but harmless.
If something observable does go wrong (a crash, wrong data or output, a wrong log line, an exposed secret, lost funds) but less than the claim says (cosmetic, or only a trusted RPC or GUI user can trigger it), it is still a bug: rate it low.
When unsure between two levels, pick the lower one and say why."""

RULES = """Rules:
- Report only problems you can point to in the code shown. Cite every finding as path:line, using the line labels.
- For each finding give: severity, a short title, the CWE id if you know it, WHO can trigger it (remote peer, miner, RPC/GUI user, wallet-file reader, local user, or nobody), how they would exploit it and what they get, and a concrete fix.
- If a risk depends on code you cannot see (callers, config, framework defaults), put it under "Needs checking", not under findings.
- Never invent line numbers, functions, files or CVE numbers. If you find nothing, say "No issues found in the code shown."
- Be concise. Order findings from most to least severe. Do not list anything you would rate "none" under Findings.
""" + SEVERITY_RUBRIC + """
Answer in this shape:
## Findings
1. [severity] title (CWE-...): path:line. Who: ... Exploit: ... Fix: ...
## Needs checking
- ...
## Summary
One line."""

FACTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "facts")
GENERAL_FACTS = os.path.join(FACTS_DIR, "general.md")


def read_text(path, errors="strict"):
    with open(path, encoding="utf-8", errors=errors) as f:
        return f.read()


def repo_facts(repo):
    """facts/<repo folder name>.md if it exists (e.g. facts/myproject.md for ~/code/myproject), else None."""
    top = None
    try:
        res = subprocess.run(GIT + ["-C", repo or ".", "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=10, env=GIT_ENV)
        top = res.stdout.strip() if res.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        pass
    if not top:
        return None
    f = os.path.join(FACTS_DIR, os.path.basename(top.rstrip("/")) + ".md")
    return f if os.path.isfile(f) else None


def facts_files(paths, repo=None, use_default=True):
    """The facts sheets a run will use: facts/general.md, the repo's own sheet if there is one, and any --facts."""
    files = []
    if use_default:
        if os.path.exists(GENERAL_FACTS):
            files.append(GENERAL_FACTS)
        auto = repo_facts(repo)
        if auto:
            files.append(auto)
    files += [os.path.abspath(os.path.expanduser(p)) for p in (paths or [])]
    for f in files:
        if not os.path.isfile(f):
            sys.exit(f"Facts file not found: {shown(f)}")
    return list(dict.fromkeys(files))


def load_facts(paths, use_default=True, repo=None):
    """Text to add to a prompt: the review guidance (facts/general.md) and the verified facts sheets."""
    files = facts_files(paths, repo, use_default)
    guidance = [read_text(f).strip() for f in files if f == GENERAL_FACTS]
    verified = [read_text(f).strip() for f in files if f != GENERAL_FACTS]
    text = ""
    if guidance:
        text += "\n\nREVIEW GUIDANCE:\n\n" + "\n\n".join(guidance)
    if verified:
        text += ("\n\nVERIFIED FACTS (checked against the source). Use them to avoid known false alarms. A fact says only "
                 "what it says: it never proves that other or nearby code is safe, so judge every other mechanism on its "
                 "own.\n\n" + "\n\n".join(verified))
    return text

SYSTEM_FILES = "You are a careful application-security reviewer. Review only the code you are given.\n" + RULES

SYSTEM_DIFF = """You are a careful security reviewer checking a code change (a diff) before release.
Each changed file shows the new version's line number, then a mark: "+" added line, "-" removed line (no number, it no longer exists), " " unchanged context.
Focus on security problems the change introduces or exposes: new bugs in added lines, checks or limits that were removed or weakened, changed defaults, and unchanged code that becomes unsafe because of the change. Unchanged context is there to help you understand the change.
Cite findings with the NEW line number (path:line). For a removed line, cite the nearest new line number and say "removed".
""" + RULES


def shown(path):
    """A path as it is safe to print or save: the home folder (which holds the owner's name) becomes ~."""
    path = str(path)
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path == home or path.startswith(home + os.sep) else path


# ---------- building the material ----------

def read_file_lines(path):
    with open(path, "rb") as f:
        raw = f.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        sys.exit(f"{path} is over {MAX_FILE_BYTES:,} bytes; audit a smaller piece of it.")
    if b"\x00" in raw[:8192]:
        sys.exit(f"{path} looks like a binary file, not code.")
    return raw.decode("utf-8", errors="replace").splitlines()


def parse_spec(spec):
    """'path' or 'path:START-END' (a line range, keeping the file's real line numbers)."""
    if os.path.isfile(os.path.expanduser(spec)):
        return os.path.expanduser(spec), None, None
    m = re.match(r"^(.+):(\d+)-(\d+)$", spec)
    if m and os.path.isfile(os.path.expanduser(m.group(1))):
        a, b = int(m.group(2)), int(m.group(3))
        if a < 1 or b < a:
            sys.exit(f"Bad line range in {spec}")
        return os.path.expanduser(m.group(1)), a, b
    sys.exit(f"Not a file (or file:START-END): {spec}")


def file_block(spec):
    path, a, b = parse_spec(spec)
    lines = read_file_lines(path)
    a, b = a or 1, min(b or len(lines), len(lines))
    width = len(str(b))
    body = [f"{i:>{width}}| {lines[i - 1]}" for i in range(a, b + 1)]
    shown = f"{len(lines)} lines" if (a, b) == (1, len(lines)) else f"lines {a}-{b} of {len(lines)}"
    name = spec if a == 1 and b == len(lines) else f"{spec.rsplit(':', 1)[0]}"
    return {"name": spec, "head": f"=== FILE: {name} ({shown}) ===", "lines": body,
            "tail": f"=== END FILE: {name} ==="}


def git(repo, *args):
    res = subprocess.run(GIT + ["-C", repo, *args], capture_output=True, text=True, errors="replace", env=GIT_ENV)
    if res.returncode != 0:
        sys.exit(f"git failed: {' '.join([repo, *args])}\n{res.stderr.strip()}")
    return res.stdout


def diff_blocks(repo, rng, pathspecs):
    old, new = rng.split("..", 1) if ".." in rng else (rng, "HEAD")
    names = git(repo, "diff", "--name-status", "--no-color", old, new, "--", *pathspecs).splitlines()
    blocks, deleted = [], []
    for row in names:
        parts = row.split("\t")
        status, path = parts[0], parts[-1]
        if status.startswith("D"):
            deleted.append(path)
            continue
        text = git(repo, "diff", "--no-color", "--no-ext-diff", "--no-textconv", f"-U{DIFF_CONTEXT_LINES}", old, new, "--", path)
        if "Binary files" in text and "@@" not in text:
            continue
        out, n = [], 0
        for line in text.splitlines():
            m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)", line)
            if m:
                n = int(m.group(3))
                out.append(f"@@ new lines from {n}{(' |' + m.group(5)) if m.group(5).strip() else ''}")
            elif line.startswith(("diff --git", "index ", "--- ", "+++ ", "similarity", "rename ", "new file", "old mode", "new mode", "deleted file")):
                continue
            elif line.startswith("\\"):
                continue
            elif line.startswith("+"):
                out.append(f"{n:>6} + {line[1:]}")
                n += 1
            elif line.startswith("-"):
                out.append(f"{'':>6} - {line[1:]}")
            else:
                out.append(f"{n:>6}   {line[1:] if line.startswith(' ') else line}")
                n += 1
        kind = {"A": "new file", "M": "changed", "R": "renamed"}.get(status[0], status)
        blocks.append({"name": path, "head": f"=== CHANGED FILE: {path} ({kind}) ===", "lines": out,
                       "tail": f"=== END FILE: {path} ===", "split_at": "@@"})
    return blocks, deleted, old, new


def size_tokens(block):
    return (len(block["head"]) + len(block["tail"]) + sum(len(l) + 1 for l in block["lines"])) // CHARS_PER_TOKEN


def split_block(block, budget):
    """Split one oversized block into parts that each fit, cutting at hunk starts when possible."""
    parts, cur, cur_tokens = [], [], 0
    for line in block["lines"]:
        t = (len(line) + 1) // CHARS_PER_TOKEN + 1
        at_hunk = block.get("split_at") and line.startswith(block["split_at"])
        if cur and (cur_tokens + t > budget or (at_hunk and cur_tokens > budget * 0.7)):
            parts.append(cur)
            cur, cur_tokens = [], 0
        cur.append(line)
        cur_tokens += t
    if cur:
        parts.append(cur)
    n = len(parts)
    return [dict(block, head=block["head"] + (f" (part {i} of {n})" if n > 1 else ""), lines=p)
            for i, p in enumerate(parts, 1)]


def make_batches(blocks, budget):
    pieces = []
    for b in blocks:
        pieces.extend(split_block(b, budget) if size_tokens(b) > budget else [b])
    batches, cur, cur_tokens = [], [], 0
    for p in pieces:
        t = size_tokens(p)
        if cur and cur_tokens + t > budget:
            batches.append(cur)
            cur, cur_tokens = [], 0
        cur.append(p)
        cur_tokens += t
    if cur:
        batches.append(cur)
    return batches


def render(batch):
    return "\n\n".join("\n".join([p["head"]] + p["lines"] + [p["tail"]]) for p in batch)


# ---------- talking to the model ----------

def think_value(model, level):
    level = level.lower()
    if level in ("off", "false", "no", "0"):
        return False
    if level in ("on", "true", "yes", "1"):
        return True
    return level              # qwen4 takes low / medium / high / xhigh / max


HERE = set()                  # the models that are known to run on this computer


def only_here(model):
    """Ollama can also run models in its own cloud. These tools never use one, so your code stays on your computer."""
    if model in HERE:
        return
    away = re.search(r"[:-]cloud$", model.strip(), re.I)
    if not away:
        ask = urllib.request.Request(OLLAMA_CHAT.replace("/api/chat", "/api/show"), data=json.dumps({"model": model}).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(ask, timeout=60) as resp:
                about = json.load(resp)
        except urllib.error.HTTPError as e:
            sys.exit(f"{model} isn't in Ollama on this computer. Get it with: ollama pull {model}" if e.code == 404 else
                     f"Ollama can't tell where {model} runs (error {e.code}), so I won't send it your code.")
        except (OSError, ValueError):
            sys.exit("Can't reach Ollama. Open the Ollama app and try again.")
        away = about.get("remote_host") or about.get("remote_model")
    if away:
        sys.exit(f"{model} runs in Ollama's cloud, so your code would leave this computer. Use a model that runs here.")
    HERE.add(model)


def ask_model(args, system, user, think_level):
    only_here(args.model)
    body = {
        "model": args.model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "stream": True,
        "think": think_value(args.model, think_level),
        "truncate": False,     # error out instead of silently dropping code that doesn't fit
        "options": {"num_ctx": args.ctx, "num_predict": args.max_tokens},
    }
    req = urllib.request.Request(OLLAMA_CHAT, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    start = time.time()
    answer, thinking, final, thinking_chars, last_dot = [], [], {}, 0, 0
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            for raw in resp:
                if time.time() - start > CALL_TIME_LIMIT:
                    sys.exit("Stopped: one model call took longer than 30 minutes.")
                chunk = json.loads(raw)
                if "error" in chunk:
                    sys.exit(f"Ollama error: {chunk['error']}")
                if chunk.get("remote_host") or chunk.get("remote_model"):
                    sys.exit(f"Stopped: {args.model} answered from Ollama's cloud, not from this computer.")
                msg = chunk.get("message", {})
                if msg.get("thinking"):
                    thinking.append(msg["thinking"])
                    thinking_chars += len(msg["thinking"])
                    if args.show_thinking:
                        print(msg["thinking"], end="", file=sys.stderr, flush=True)
                    elif thinking_chars - last_dot > 800:
                        print(".", end="", file=sys.stderr, flush=True)
                        last_dot = thinking_chars
                if msg.get("content"):
                    if not answer:
                        print("\n", file=sys.stderr)
                    answer.append(msg["content"])
                    print(msg["content"], end="", flush=True)
                if chunk.get("done"):
                    final = chunk
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        if re.search(r"context|length|exceed", detail, re.I):
            sys.exit(f"Too much code for the context window: {detail}\nNarrow it down, or raise --ctx.")
        sys.exit(f"Ollama refused the request ({e.code}): {detail}")
    except urllib.error.URLError:
        sys.exit("Can't reach Ollama. Open the Ollama app (the llama icon in the menu bar) and try again.")
    except (OSError, http.client.HTTPException) as e:   # dropped connection, reset, timeout, cut-off stream
        sys.exit(f"Lost the connection to Ollama: {type(e).__name__}: {e}")
    print(flush=True)
    final["wall_seconds"] = time.time() - start
    return "".join(answer).strip(), "".join(thinking), final


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description="Local security review of code with Ollama (files or a git diff).")
    ap.add_argument("paths", nargs="*", help="files to review (file or file:START-END); with --diff, folders/files that narrow the diff")
    ap.add_argument("--diff", metavar="OLD..NEW", help="review what changed between two git versions (tags, branches, commits)")
    ap.add_argument("--repo", default=".", help="git repo for --diff (default: current folder)")
    ap.add_argument("--model", default=DEFAULT_MODEL, help=f"any model you have in Ollama (default {DEFAULT_MODEL})")
    ap.add_argument("--think", default="high", help="low, medium, high (default), xhigh, max, or off")
    ap.add_argument("--focus", default="", help='extra instruction, e.g. "focus on auth and money handling"')
    ap.add_argument("--ctx", type=int, default=DEFAULT_CTX, help=f"context window in tokens (default {DEFAULT_CTX})")
    ap.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS, help="cap on thinking + answer tokens per call")
    ap.add_argument("--max-parts", type=int, default=8, help="refuse jobs that need more model calls than this (default 8)")
    ap.add_argument("--batch-tokens", type=int, default=0, help="max tokens of code per model call (smaller = more focused)")
    ap.add_argument("--until", metavar="HH:MM", help="don't start new parts after this time (e.g. 08:30 for an overnight run)")
    ap.add_argument("--out", help="where to write the report (default: reports/ folder)")
    ap.add_argument("--dry-run", action="store_true", help="show what would be reviewed and how big it is, then stop")
    ap.add_argument("--show-thinking", action="store_true", help="print the model's reasoning as it goes")
    ap.add_argument("--facts", action="append", default=[], metavar="FILE",
                    help="a facts sheet to give the model (repeatable)")
    ap.add_argument("--no-facts", action="store_true", help="don't add facts/general.md (or any --facts) to the prompt")
    ap.add_argument("--save-thinking", action="store_true",
                    help="also save each part's reasoning next to the report (<report>.part<N>.thinking.txt)")
    ap.add_argument("--known", metavar="FILE",
                    help="a list of already-known issues; the model is told not to report them again")
    ap.add_argument("--parts", default="", metavar="N,N",
                    help="run only these parts (numbers as the full run would number them), e.g. 24,25 to re-test a few")
    ap.add_argument("--parts-with", action="append", default=[], metavar="TEXT",
                    help="also run only the parts whose code contains TEXT (repeatable), e.g. for a calibration run "
                         "whose part numbers must not depend on how the job is split")
    args = ap.parse_args()
    try:
        only_parts = {int(x) for x in args.parts.split(",") if x.strip()}
    except ValueError:
        sys.exit(f"--parts takes part numbers, e.g. 24,25 (got {args.parts!r})")
    facts_text = "" if args.no_facts else load_facts(args.facts, repo=os.path.expanduser(args.repo) if args.diff else ".")

    deleted = []
    if args.diff:
        repo = os.path.expanduser(args.repo)
        blocks, deleted, old, new = diff_blocks(repo, args.diff, args.paths)
        if not blocks and not deleted:
            sys.exit("No changes found for that range and those paths.")
        system = SYSTEM_DIFF
        what = f"the changes from {old} to {new} in {shown(repo)}" + (f" (paths: {' '.join(args.paths)})" if args.paths else "")
        intro = f"Review this change for security problems: {what}.\n"
        if deleted:
            intro += "Files deleted by the change (not shown): " + ", ".join(deleted[:50]) + ("..." if len(deleted) > 50 else "") + "\n"
        label = f"diff_{old}..{new}_" + ("_".join(args.paths) if args.paths else "all")
    else:
        if not args.paths:
            sys.exit("Give one or more files, or use --diff OLD..NEW. See --help.")
        blocks = [file_block(p) for p in args.paths]
        system = SYSTEM_FILES
        what = ", ".join(shown(p) for p in args.paths)
        intro = "Review these files for security vulnerabilities.\n"
        label = os.path.basename(args.paths[0])
    system += facts_text
    if args.known:
        try:
            known_text = read_text(os.path.expanduser(args.known)).strip()
        except (OSError, UnicodeDecodeError) as e:
            sys.exit(f"--known: can't read {args.known}: {e}")
        system += ("\n\nALREADY KNOWN ISSUES (already reported; don't report them again, except for something new about "
                   "them, as the list explains):\n\n" + known_text)
    if args.focus:
        intro += f"Extra focus: {args.focus}\n"
    intro += 'Every code line starts with its line number. Cite findings as path:line.\n\n'

    budget = args.ctx - args.max_tokens - (len(system) + len(intro)) // CHARS_PER_TOKEN - 4096
    if budget < 4000:
        sys.exit(f"--ctx {args.ctx:,} leaves no room for code after --max-tokens {args.max_tokens:,}. Raise --ctx.")
    if args.batch_tokens:
        budget = min(budget, max(args.batch_tokens, 2000))
    batches = make_batches(blocks, budget)
    if args.parts_with:
        picked = {i for i, b in enumerate(batches, 1) if any(t in render(b) for t in args.parts_with)}
        missing_texts = [t for t in args.parts_with if not any(t in render(b) for b in batches)]
        if missing_texts:
            sys.exit(f"--parts-with: no part contains {missing_texts}")
        only_parts |= picked
        print(f"--parts-with picked part(s) {', '.join(str(i) for i in sorted(picked))} of {len(batches)}",
              file=sys.stderr)
    total_tokens = sum(size_tokens(b) for b in blocks)
    if only_parts - set(range(1, len(batches) + 1)):
        sys.exit(f"--parts: this job has parts 1-{len(batches)}, not {sorted(only_parts - set(range(1, len(batches) + 1)))}")
    calls = len(only_parts) if only_parts else len(batches)
    print(f"{len(blocks)} file(s), about {total_tokens:,} tokens of code -> {len(batches)} part(s), {calls} model call(s) "
          f"with {args.model} (thinking: {args.think}, context {args.ctx:,}).", file=sys.stderr)
    if args.dry_run or calls > args.max_parts:
        biggest = sorted(blocks, key=size_tokens, reverse=True)[:12]
        for b in biggest:
            print(f"  {size_tokens(b):>8,} tokens  {b['name']}", file=sys.stderr)
        if args.dry_run:
            for i, batch in enumerate(batches, 1):
                print(f"  part {i}: about {sum(size_tokens(p) for p in batch):,} tokens: "
                      f"{', '.join(dict.fromkeys(p['name'] for p in batch))[:160]}", file=sys.stderr)
        if calls > args.max_parts and not args.dry_run:
            sys.exit(f"That needs {calls} model calls (limit {args.max_parts}). Narrow it to one folder or a few "
                     "files, or raise --max-parts if you really want all of it.")
        sys.exit(0)

    deadline = None
    if args.until:
        hh, mm = (int(x) for x in args.until.split(":"))
        now = datetime.datetime.now()
        deadline = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if deadline <= now and now - deadline > datetime.timedelta(hours=3):
            deadline += datetime.timedelta(days=1)
        print(f"Will not start new parts after {deadline:%a %H:%M}.", file=sys.stderr)

    # The report is written part by part, so an interrupted run still leaves everything it finished.
    only_here(args.model)
    os.makedirs(REPORTS, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", label)[:80]
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
    out = os.path.expanduser(args.out) if args.out else os.path.join(
        REPORTS, f"{stamp}_{stem}_{args.model.replace(':', '-')}.md")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"# Local security review ({args.model}, thinking {args.think})\n\n")
        f.write(f"- Started: {datetime.datetime.now():%Y-%m-%d %H:%M}\n- Reviewed: {what}\n")
        f.write(f"- Size: {len(blocks)} file(s), about {total_tokens:,} tokens of code, in {len(batches)} part(s)\n")
        if only_parts:
            f.write(f"- Parts run: {', '.join(str(p) for p in sorted(only_parts))} (--parts)\n")
        if args.focus:
            f.write(f"- Focus: {args.focus}\n")
        if args.known:
            f.write(f"- Known-issues list given: {shown(os.path.expanduser(args.known))}\n")
        if deleted:
            f.write(f"- Deleted files (not reviewed): {len(deleted)}\n")
        f.write("- Reminder: a local model's findings are leads to check, not verdicts. It can also miss real bugs.\n")
    print(f"Report (filled in as each part finishes): {shown(out)}", file=sys.stderr)

    results, stats, stopped_early = [], [], False
    for i, batch in enumerate(batches, 1):
        if only_parts and i not in only_parts:
            continue
        if deadline and datetime.datetime.now() >= deadline:
            stopped_early = True
            print(f"\nReached --until {args.until}: stopping before part {i} of {len(batches)}.", file=sys.stderr)
            break
        names = ", ".join(dict.fromkeys(p["name"] for p in batch))
        print(f"\n--- Part {i} of {len(batches)} ({datetime.datetime.now():%H:%M}): {names}\n"
              f"(loading the model can take a minute; dots = thinking)", file=sys.stderr)
        user = intro + render(batch)
        text, thinking, final = ask_model(args, system, user, args.think)
        if args.save_thinking:
            with open(f"{out}.part{i}.thinking.txt", "w", encoding="utf-8") as f:
                f.write(thinking)
        level_used, note = args.think, ""
        if final.get("done_reason") == "length" and thinking and (not text or "## Summary" not in text):
            # It reasoned until the budget ran out, with no answer or an answer cut off before its Summary. Keep that
            # work: hand its notes (and the cut-off start, if any) back and ask for the complete write-up only.
            note = (f"\n\n<details><summary>End of the reasoning that ran out of room at --think {args.think}</summary>\n\n"
                    f"{thinking[-3000:]}\n\n</details>")
            print("\nNo complete answer: it used the whole --max-tokens budget"
                  + (" and the answer was cut off" if text else " thinking") + ". Asking it to write up its notes...",
                  file=sys.stderr)
            follow = (user + "\n\nYou already analysed this code. Your analysis notes are below (the start may be cut off)."
                      "\n<notes>\n" + thinking[-NOTES_CHARS:] + "\n</notes>\n"
                      + (("Your answer was cut off before it was finished. It began:\n<cut_off_answer>\n" + text[:8000]
                          + "\n</cut_off_answer>\n") if text else "")
                      + "Do not analyse further. Write the complete final answer now, in the required shape, reporting "
                      "only problems that the notes and the code support.")
            text, _, final2 = ask_model(args, system, follow, "off")
            final2["wall_seconds"] += final["wall_seconds"]
            final, level_used = final2, f"{args.think}, then wrote up its own notes (thinking budget ran out)"
            if not text and think_value(args.model, args.think) not in (False, "low", "minimal", "none"):
                print("Still no answer. Retrying once with --think low...", file=sys.stderr)
                text, rthinking, final3 = ask_model(args, system, user, "low")
                if args.save_thinking:
                    with open(f"{out}.part{i}.retry.thinking.txt", "w", encoding="utf-8") as f:
                        f.write(rthinking)
                final3["wall_seconds"] += final["wall_seconds"]
                final, level_used = final3, f"low (retry after {args.think} ran out of room)"
            if text:
                note = ""
        gen = final.get("eval_count", 0)
        gen_secs = (final.get("eval_duration", 0) / 1e9) or 1
        cut = final.get("done_reason") == "length"
        stat = (f"thinking {level_used}; {final.get('prompt_eval_count', '?')} tokens read, {gen} written "
                f"({gen / gen_secs:.0f}/s), {final['wall_seconds']:.0f} s" + (" - CUT OFF at --max-tokens" if cut else ""))
        if cut:
            print("WARNING: this part hit the --max-tokens cap, so its answer may be cut off.", file=sys.stderr)
        text, filled = place(text, batch)
        if filled:
            note += f"\n\n_The model didn't name the file in {filled} flag{'s' * (filled > 1)}, so this tool worked out which one it meant._"
        text = (text or "(no answer: the model used everything on thinking; try --think low or a higher --max-tokens)") + note
        results.append((names, text, i))
        stats.append(stat)
        print(f"[{stat}]", file=sys.stderr)
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"\n---\n\n## Part {i} of {len(batches)}: {names}\n\n_{stat}; finished "
                    f"{datetime.datetime.now():%H:%M}_\n\n{text}\n")

    with open(out, "a", encoding="utf-8") as f:
        f.write(findings_index(results))
        done = (f"{len(results)} of {len(batches)} parts" + (f" (the {calls} given with --parts)" if only_parts else "")
                + (f" (stopped at --until {args.until})" if stopped_early else ""))
        f.write(f"\n- Finished: {datetime.datetime.now():%Y-%m-%d %H:%M}, {done}.\n")
    print(f"\nSaved: {shown(out)}", file=sys.stderr)
    sys.exit(2 if any("CUT OFF" in s for s in stats) else 0)


SEVERITIES = ["critical", "high", "medium", "low"]
LOCATION = re.compile(r"([\w./+-]+\.(?:cpp|cxx|cc|c|hpp|hh|h|mm|m|cs|py|js|mjs|cjs|jsx|ts|tsx|vue|svelte|html|htm|sol|vy|go|rs|java|kt|scala|swift|rb|php|lua|pl|exs|ex|dart|zig|sh|sql|yml|yaml|toml|json)):(\d+)")


def short(text, most):
    """One line of at most `most` characters for a table: cut between words, with no half-open `code` left behind."""
    text = " ".join(text.replace("**", "").split()).strip(" :.-*")
    if len(text) > most:
        text = text[:most - 1].rsplit(" ", 1)[0].rstrip(" ,;:(") + "…"
    if text.count("`") % 2:
        body, dots = (text[:-1], "…") if text.endswith("…") else (text, "")
        text = (body[:-1].rstrip(" :.-*(") if body.endswith("`") else body + "`") + dots
    return text


def findings_index(results):
    """A plain table of every finding the model listed, most severe first (parsed by code, not by a model)."""
    rows = parse_findings(results)
    counts = ", ".join(f"{sum(1 for r in rows if r[1] == s)} {s}" for s in SEVERITIES)
    lines = ["\n---\n\n## Findings index (every finding above, most severe first)\n", f"{len(rows)} findings: {counts}.\n",
             "| # | Severity | Where | What | Part |", "|---|---|---|---|---|"]
    lines += [f"| {n} | {sev} | `{where}` | {title} | {part} |" for n, (_, sev, where, title, part, _) in enumerate(rows, 1)]
    silent = sum(not r[5] for r in rows)
    if silent:
        lines.append(f"\n{silent} of them came without a severity, so they are listed as medium.")
    return "\n".join(lines) + "\n"


ITEM = re.compile(r"^\s*(?:#{1,5}\s*(?=\d+[.)]\s*\**\s*\[))?(\d+)[.)]\s*\**\s*\[?(critical|high|medium|low|none|info)\b\]?\**\s*(.*)", re.I)
PLAIN = re.compile(r"^(?:#{1,5}\s*)?\**(?:(?:finding|issue|bug|vulnerability)\s*)?#?(\d+)\s*[.):]\s*(.*\S)", re.I)   # a finding that gives no severity up front
RATED = re.compile(r"\b(?:severity|risk|rating|impact)\b[\s*_`:=(\[-]{1,9}(critical|high|medium|low)\b|[\[(]\s*\**(critical|high|medium|low)\b[\s*]*[\])]"
                   r"|[:|\u2013\u2014-]\s*\**(critical|high|medium|low)\**\s*(?:$|[:|\u2013\u2014-])", re.I | re.M)
LOOSE = re.compile(r"(" + LOCATION.pattern[1:].rsplit("):", 1)[0] + r")(?!\w)`?(?:\s*[,(:#@-]{1,2}|\s+(?:at|on|in))?\s*`?(?:lines?|L)\s*[#:]?\s*(\d+)", re.I)
NOTHING = re.compile(r"^\W*(?:none|nothing|no (?:\w+ ){0,3}(?:findings?|issues?|bugs?|problems?|vulnerabilit(?:y|ies)))\b", re.I)


NOFILE = re.compile(r"(?<![\w./-])(?:path|file|filename)\s*:\s*(?:lines?\s*)?(\d+)", re.I)


def place(text, batch):
    """(the answer, how many flags got a file name). A model sometimes copies the word "path" from the instructions instead
    of naming the file. Then it's the file whose code around that line shares the most words with the flag.
    batch: the code the model was shown."""
    words = lambda s: {w.lower(): 3 if re.search(r"\w_\w|[a-z][A-Z]", w) else 1 for w in re.findall(r"[A-Za-z_]\w{3,}", s)}      # PAY_PASSWORD says more than "read"
    code, filled = {}, 0
    for block in batch:
        rows = code.setdefault(re.sub(r":\d+-\d+$", "", block["name"]), {})
        for line in block["lines"]:
            m = re.match(r"\s*(\d+)(?:\|| [+ ] )(.*)", line)       # "  42| code", and "  42 + code" in what changed
            if m:
                rows[int(m.group(1))] = m.group(2)
    flags = re.split(r"(?m)^(?=\s*(?:#{2,6}\s|\**\d+[.)]))", text)       # a flag ends where the next one starts, or the next heading
    for i, flag in enumerate(flags):
        m = NOFILE.search(flag)
        if not m or LOCATION.search(flag):
            continue
        n, said = int(m.group(1)), words(flag)
        near = {name: words("\n".join(rows.get(k, "") for k in range(n - 2, n + 9))) for name, rows in code.items() if n in rows}
        fits = sorted(((sum(said[w] for w in said if w in there), name) for name, there in near.items()), reverse=True)
        if fits and (len(code) == 1 or fits[0][0] > (fits[1][0] if len(fits) > 1 else 0)):
            flags[i] = NOFILE.sub(lambda m: f"{fits[0][1]}:{m.group(1)}", flag)
            filled += 1
    return "".join(flags), filled


def findings(text):
    """[(severity, first line, whole text, was the severity given?)] for each numbered item under '## Findings' in one part's answer.

    The answer should look like "1. [high] title: path:line ...". Models drift from that, so an item without a severity
    counts as medium, unless its text names one, and "server.js, line 42" is read as server.js:42."""
    lines = [LOOSE.sub(r"\1:\2", l) for l in text.replace("</think>", "\n").splitlines()]
    heads = {}                                           # line number: (level, name) of every heading
    for i, line in enumerate(lines):
        m = re.match(r"^\s*(#{2,6})\s*(\S.*?)\s*#*\s*$", line)
        bold = re.match(r"^\s*\*\*\s*(findings|needs checking|summary)\s*:?\s*\*\*\s*:?\s*$", line, re.I)
        if (m or bold) and not ITEM.match(line):
            heads[i] = (len(m.group(1)), m.group(2).lower()) if m else (2, bold.group(1).lower())
    named = any(name.startswith("finding") and not PLAIN.match(name) for _, name in heads.values())
    inside, level, body = not named, 9, []               # the lines under the Findings heading (or before the first heading)
    for i, line in enumerate(lines):
        if i in heads:
            deep, name = heads[i]
            if name.startswith("finding") and not PLAIN.match(name):
                inside, level = True, deep
                continue
            if inside and (deep <= level or name.startswith(("needs checking", "summary"))) and not (named and PLAIN.match(line)):
                inside = False
        if inside:
            body.append(line)
    starts, last = [], 0                                 # (line, number, severity or "", the rest of the line)
    rated = {int(m.group(1)) for m in map(ITEM.match, body) if m}
    for i, line in enumerate(body):
        m = ITEM.match(line)
        if m:
            starts.append((i, int(m.group(1)), m.group(2).lower(), m.group(3)))
            last = int(m.group(1))
            continue
        m = PLAIN.match(line)                            # the next number in the list, and not a list inside a finding
        if m and int(m.group(1)) == last + 1 and int(m.group(1)) not in rated and not NOTHING.match(m.group(2)):
            starts.append((i, int(m.group(1)), "", m.group(2)))
            last = int(m.group(1))
    out = []
    for k, (i, _, severity, first) in enumerate(starts):
        whole = "\n".join(l.strip() for l in body[i:starts[k + 1][0] if k + 1 < len(starts) else None] if l.strip())
        if not severity:
            if not LOCATION.search(whole) and (rated or not named):
                continue                                 # just a numbered line, unless it stands under Findings in a list of its own
            said = RATED.search(whole)
            severity = next(g for g in said.groups() if g).lower() if said else "medium"
            out.append((severity, first, whole, bool(said)))
        else:
            out.append((severity, first, whole, True))
    return out


def headline(text, loc=""):
    """A finding's title: its text up to the place it names. Some models put the place inside the sentence ("Reentrancy in bank.py:6. The money
    leaves first.") or in front of it: then the title goes on after it, without the hanging "in"."""
    text = re.split(r"\s*\bExploit\b", text.replace("**", ""))[0]
    if not loc or loc not in text:
        return text
    head, rest = text.split(loc, 1)
    head, rest = head.rstrip(" `*:(-–—"), re.sub(r"^(?:[-–]\d+|, ?\d+(?!\w|\.\d)|[`*)\]])+", "", rest)
    hanging = re.search(r"\s*\b(?:in|at|on|of|from|via|by|inside|within|near)$", head, re.I)
    if hanging:
        head = head[:hanging.start()]
    goes_on = re.match(r"\s+(?=[\w`(])(?!\w+:)", rest)                  # the same sentence goes on after the place
    if head and not hanging and not (goes_on and " " not in head):
        return head
    rest = re.split(r"(?<=[^\W\d_])[.;](?=\s|$)|(?<=[`)\]])[.;](?=\s|$)|\s+\w+:\s", rest.lstrip(" .,:;-–—"))[0].strip()
    return (head + (" " if goes_on else ": ") + rest) if head and rest and not re.match(r"\w+:", rest) else head or rest


def parse_findings(results):
    """Rows of (severity rank, severity, path:line, title, part, was the severity given?) from the models' '## Findings' sections.
    results: [(names, text)] or [(names, text, part number)]."""
    rows = []
    for k, r in enumerate(results, 1):
        for severity, first, whole, given in findings(r[1]):
            if severity not in SEVERITIES:               # a "none"/"info" item is the model saying it is not a finding
                continue
            loc = LOCATION.search(first) or LOCATION.search(whole)
            rows.append((SEVERITIES.index(severity), severity, loc.group(0) if loc else "?", short(headline(first, loc.group(0) if loc else ""), 110).replace("|", "/"),
                         r[2] if len(r) > 2 else k, given))
    rows.sort(key=lambda r: (r[0], r[4]))
    return rows


def read_report_parts(path):
    """[(names, text)] for each '## Part i of n: names' section of a saved report."""
    text = read_text(path).split("\n## Findings index", 1)[0]
    chunks = re.split(r"\n## Part \d+ of \d+: ", text)[1:]
    return [(c.split("\n", 1)[0], c.split("\n", 1)[1] if "\n" in c else "") for c in chunks]


if __name__ == "__main__":
    main()
