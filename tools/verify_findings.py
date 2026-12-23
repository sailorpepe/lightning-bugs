#!/usr/bin/env python3
"""verify_findings.py: have a free AI model double-check every finding in an audit.py report.

Each finding goes to the model in a fresh conversation with (1) the code around the lines it cites, (2) related code
from elsewhere in the project: definitions and other uses of the names the claim mentions, plus the callers of functions
found there, and (3) a skeptic's brief. It comes back as CONFIRMED / LIKELY / FALSE ALARM / CAN'T TELL (or NOT CHECKED
when the model call itself failed). Results are written as they come in.

  python3 verify_findings.py report.md --repo . --out checked.md [--min-severity low] [--until 08:00] [--follow-up]

It only talks to Ollama on your computer and only reads the project (git grep, git ls-files, file reads). The project
has to be a git repo for the look-up of related code.
"""
import argparse
import datetime
import os
import re
import subprocess
import sys
import time
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit  # noqa: E402

WINDOW = 60          # lines of code shown on each side of a cited line
MAX_LOCATIONS = 4    # distinct cited places per finding that get shown
VERDICTS = ["CONFIRMED", "LIKELY", "CAN'T TELL", "FALSE ALARM", "NO ANSWER", "NOT CHECKED"]

# Related-code lookup (git grep): definitions and other uses of the names a claim mentions.
RELATED_CHARS = 16000      # cap on related code per finding (about 5,000 tokens)
CALLEE_AROUND = 12         # lines on each side of a cited line searched for function calls
MAX_CALLEES = 8            # called functions whose definitions are added (result-feeding calls first)
MAX_DEFS_PER_CALLEE = 1
COMMON_CALLS = {"size", "empty", "begin", "end", "push_back", "emplace_back", "emplace", "insert", "erase", "find",
                "count", "reset", "clear", "data", "front", "back", "substr", "resize", "reserve", "swap", "move",
                "make_pair", "make_shared", "make_unique", "get", "value", "has_value", "value_or", "c_str", "str",
                "strprintf", "LogPrintf", "LogPrint", "format", "error", "Assert", "Assume", "WITH_LOCK", "LOCK",
                "LOCK2", "AssertLockHeld", "Untranslated", "translate", "static_cast", "dynamic_cast",
                "reinterpret_cast", "const_cast", "std", "emplace_hint", "append", "assign", "contains", "first",
                "second", "length", "Unserialize", "Serialize", "ToString", "GetHash"}
MAX_NAMES = 8              # names taken from one claim
MAX_DEFS_PER_NAME = 3
MAX_USES_PER_NAME = 5
MAX_SECOND_HOP = 4         # functions defined in the first snippets whose callers are also shown
MAX_CALLERS_PER_FN = 3
MAX_HITS_PER_NAME = 80     # a name more common than this only contributes its definitions
DEF_BEFORE, DEF_AFTER = 3, 14
USE_AROUND = 6
MAX_FAILS_IN_A_ROW = 5     # stop the pass if the model keeps failing (e.g. Ollama is down)
RETRY_PAUSE = 60           # seconds to wait after a failed model call (lets a restarting Ollama come back)
FOLLOW_UP_NAMES = 6        # --follow-up: names taken from a CAN'T TELL answer for the extra lookup
FOLLOW_UP_CHARS = 14000    # cap on the code a follow-up adds (about 4,000 tokens)
FOLLOW_UP_DEFS = 2         # definitions shown per name
FOLLOW_UP_CALLS = 4        # places that call or use a name, each with the header of the function it sits in
CALL_BEFORE, CALL_AFTER = 10, 6
FIRST_ANSWER_CHARS = 3000  # how much of the first answer the follow-up question repeats
FOLLOW_UP_BODY = 90        # --follow-up-rounds: a definition's body is shown whole up to this many lines
NEED_LINE = re.compile(r"^[ \t>*#_`-]*NEED:\s*(.+)$", re.M)
# Where the look-up searches: code files anywhere in the project, without its tests and the libraries it bundles.
CODE_FILES = "cpp|cxx|cc|c|hpp|hh|h|mm|m|cs|py|js|mjs|cjs|jsx|ts|tsx|vue|svelte|html|htm|sol|vy|go|rs|java|kt|scala|swift|rb|php|lua|pl|exs|ex|dart|zig|sh|sql".split("|")
SKIP_DIRS = ("test tests testing __tests__ spec specs bench benches benchmarks fuzz vendor third_party third-party external "
             "node_modules secp256k1 leveldb univalue crc32c minisketch").split()
GREP_PATHS = [f":(glob)**/*.{e}" for e in CODE_FILES] + [f":(exclude,glob)**/{d}/**" for d in SKIP_DIRS]
CONTROL = {"if", "for", "while", "switch", "return", "catch", "sizeof", "static_assert", "assert", "decltype",
           "continue", "break", "case", "default", "delete", "new", "throw"}
STOP = {
    "std", "string", "vector", "size", "empty", "push_back", "emplace_back", "value", "values", "assert", "return",
    "const", "auto", "true", "false", "nullptr", "this", "void", "bool", "char", "uint8_t", "uint16_t", "uint32_t",
    "uint64_t", "int32_t", "int64_t", "size_t", "camount", "serialize", "unserialize", "tostring", "gethash", "hash",
    "begin", "end", "data", "get", "set", "reset", "find", "error", "errors", "invalid", "state", "util", "null",
    "none", "exploit", "impact", "high", "medium", "low", "critical", "noexcept",
    "override", "final", "static", "inline", "template", "typename", "class", "struct", "enum", "public",
    "private", "protected", "optional", "unique_ptr", "shared_ptr", "make_shared", "make_unique", "move", "count",
    "first", "second", "front", "back", "clear", "insert", "erase", "length", "throw", "catch", "else", "while",
    "continue", "break", "case", "default", "delete",
}

LENSES = {
    "skeptic": ("You are a skeptical senior reviewer double-checking one bug report that another reviewer wrote about this "
                "codebase. Such reports often contain false alarms, wrong line numbers and overstated severity. Decide, using "
                "only the code shown, whether the claim is real."),
    "refute": ("You are a senior reviewer whose job is to REFUTE one bug report that another reviewer wrote about this codebase, "
               "if it can be refuted: look for the code that makes it false, already handled elsewhere, unreachable, or by "
               "design. If you cannot refute it and the code shown supports the claim, answer CONFIRMED or LIKELY; if the code "
               "that would decide it is not shown, answer CAN'T TELL. Use only the code shown."),
    "trace": ("You are a senior reviewer checking one bug report that another reviewer wrote about this codebase. Do not assume "
              "it is right or wrong: TRACE the exact code path end to end (who calls it, with what data, which checks run "
              "first, what happens next) and state what really happens. Use only the code shown."),
}

CHECK_RULES = """You may also get RELATED code from elsewhere in the repo, found by name search: definitions and other uses of the names the claim mentions, definitions of functions called near the cited lines, and callers of functions found there. A same-named symbol can belong to a different class, so check that a snippet is really about the code in question. Check the claim's assumptions against it before deciding: a function's real return type and meaning, who actually calls it and how errors are caught, and whether a check elsewhere already rejects the problem case. Judge the harm the claim describes, not just the code quirk: does anything observable go wrong, for anyone? If nothing does (a check elsewhere prevents it, the path is unreachable, or it is by design), answer FALSE ALARM with severity none, even when the quirk itself is real, and say so in WHY. FALSE ALARM needs the check that prevents it, or the reason it is unreachable, to be in the code shown or in a VERIFIED FACT; 'it should not happen in normal use' is not enough. A missing or removed bounds or null check that a trusted RPC or GUI user, an unusual saved state or a race could still hit is a real bug (CONFIRMED or LIKELY, at least low). If something observable does go wrong but less than claimed (cosmetic, or only a trusted RPC or GUI user can trigger it), answer CONFIRMED or LIKELY with the lower severity. If the code that would settle the claim is not shown, answer CAN'T TELL rather than FALSE ALARM.
You may also get UPSTREAM code: the same place in the project this code was forked from, whether the fork changed it, and upstream lines the fork changed or removed nearby. Compare them with the fork's code before calling anything a removal. A check that exists upstream but is really gone or weakened here is evidence of a regression. Unchanged upstream code was reviewed only for upstream's own data: where fork-only data reaches it, judge it like new code.
""" + audit.SEVERITY_RUBRIC + """
Answer in exactly this shape:
VERDICT: CONFIRMED | LIKELY | FALSE ALARM | CAN'T TELL
WHO CAN TRIGGER IT: remote peer | miner | RPC/GUI user | wallet-file reader | local user | nobody
WHAT THEY GET: one line, or "nothing"
SEVERITY: critical | high | medium | low | none
WHY: 2-5 sentences that cite path:line from the code shown.
HOW TO PROVE IT: one concrete unit test or regtest step that would show the bug, or n/a."""


BEFORE_RULE = ("You may also get BEFORE code: the same place in the version before the change under review, and the lines this change "
               "removed or rewrote nearby. The claim is about what this change did, so compare the two versions. A check that was "
               "there before and that nothing replaces now is real evidence. If the change only moved it or wrote it another "
               "way, say where it is now.")


def build_system(lens, facts_text, before=""):
    rules = re.sub(r"^You may also get UPSTREAM code: .*$", lambda _: BEFORE_RULE, CHECK_RULES, flags=re.M) if before else CHECK_RULES
    return LENSES[lens] + "\n" + rules + facts_text


CHANGE = re.compile(r"^- Reviewed: the changes from (\S+) to \S+ in ", re.M)


def before_change(report, repo):
    """(name, commit) of the version before the change, when the report is about what changed between two versions."""
    m = CHANGE.search(audit.read_text(report).split("\n## Part ", 1)[0])
    if not m:
        return "", ""
    commit = "" if m.group(1).startswith("-") else (_git(repo, "rev-parse", "--verify", "--quiet", m.group(1) + "^{commit}") or "").strip()
    if not commit:
        print(f"WARNING: I can't find {m.group(1)} in {audit.shown(repo)}, so this check won't see the code from before the change.",
              file=sys.stderr)
        return "", ""
    return m.group(1), commit


# A finding may also be written as a heading ("### 1. [medium] ..."); then the severity must be in brackets.
SEV_LINE = re.compile(r"^\s*(?:#{1,4}\s*(?=\d+\.\s*\**\s*\[))?\d+\.\s*\**\s*\[?(critical|high|medium|low|none|info)\]?\**\s*(.*)",
                      re.I)


def resolve_deadline(hhmm, label):
    """Next HH:MM, but a time that passed less than 3 hours ago counts as already past (stop now)."""
    if not hhmm:
        return None
    hh, mm = (int(x) for x in hhmm.split(":"))
    now = datetime.datetime.now()
    deadline = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if deadline <= now and now - deadline > datetime.timedelta(hours=3):
        deadline += datetime.timedelta(days=1)
    print(f"{label}: will not start new findings after {deadline:%a %H:%M}.", file=sys.stderr)
    return deadline


def findings_with_text(report_path, warnings=None):
    """[(severity, title, full text, part)] for every finding in the report's parts (audit.findings decides what is one)."""
    rows = []
    for part, (_, text) in enumerate(audit.read_report_parts(report_path), 1):
        items = audit.findings(text)
        rated = sum(bool(SEV_LINE.match(line)) for line in text.replace("</think>", "\n").splitlines())
        if rated and not items and warnings is not None:
            warnings.append(f"part {part}: {rated} numbered [severity] line(s) but none under a Findings heading; not checked")
        for severity, title, whole, _ in items:
            if severity not in audit.SEVERITIES:      # a "none"/"info" item is the model saying it is not a finding
                continue
            loc = audit.LOCATION.search(title)
            title = audit.headline(title, loc.group(0) if loc else "").strip(" *:.-")
            rows.append((severity, audit.short(title, 140), whole[:3000], part))
    return rows


def render_ranges(repo, ranges_by_path):
    """[(path, a, b, block)] of labelled code for {path: [(a, b), ...]}, overlapping ranges merged."""
    blocks = []
    for path, ranges in ranges_by_path.items():
        full = os.path.join(repo, path)
        n_total = file_length(repo, path)
        merged = []
        for a, b in sorted((max(1, a), min(n_total, b)) for a, b in ranges):
            if a > b:
                continue
            if merged and a <= merged[-1][1] + 1:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))
        for a, b in merged:
            block = audit.file_block(f"{full}:{a}-{b}")
            block["head"] = block["head"].replace(os.path.join(repo, ""), "")
            block["tail"] = block["tail"].replace(os.path.join(repo, ""), "")
            blocks.append((path, a, b, block))
    return blocks


_LS_FILES = {}


def repo_files(repo):
    if repo not in _LS_FILES:
        try:
            res = subprocess.run(audit.GIT + ["-C", repo, "ls-files", "--cached", "--others", "--exclude-standard"], capture_output=True,
                                 text=True, errors="replace", timeout=30, env=audit.GIT_ENV)
            _LS_FILES[repo] = res.stdout.splitlines() if res.returncode == 0 else []
        except (OSError, subprocess.SubprocessError):
            _LS_FILES[repo] = []
    return _LS_FILES[repo]


def part_files(names):
    """[(path, first line, last line)] from a report part's header names ('src/a.cpp:10-90, src/b.h')."""
    out = []
    for name in (names or "").split(", "):
        name = name.strip()
        if not name:
            continue
        m = re.match(r"^(.+):(\d+)-(\d+)$", name)
        out.append((m.group(1), int(m.group(2)), int(m.group(3))) if m else (name, 1, 10**9))
    return out


def from_part(path, line, files, repo):
    """A bare file name as the part's own file of that name: the one repo-relative file in the part whose shown lines
    include the cited line and that exists in the repo; None when no single file fits."""
    paths = {p for p, a, b in files if os.path.basename(p) == path and a <= line <= b and not os.path.isabs(p)
             and os.path.isfile(os.path.join(repo, p))}
    return paths.pop() if len(paths) == 1 else None


_LENGTHS = {}


def file_length(repo, path):
    full = os.path.join(repo, path)
    if full not in _LENGTHS:
        with open(full, encoding="utf-8", errors="replace") as fh:
            _LENGTHS[full] = sum(1 for _ in fh)
    return _LENGTHS[full]


def code_windows(repo, text, files=()):
    """(labelled code around the cited places, {path: [(a, b)]} shown, [cites not shown], {path: [cited lines]}).
    files: the claim's part ([(path, a, b)] from part_files), used to resolve bare file names."""
    cites = [(p, int(l)) for p, l in audit.LOCATION.findall(text)]
    full_paths = {os.path.basename(p): p for p, _ in cites if "/" in p}
    chosen, not_shown = {}, []
    for path, line in cites:
        if "/" not in path:   # bare file name: the full path cited elsewhere, the part's own file, or a unique match
            if path in full_paths:
                path = full_paths[path]
            elif from_part(path, line, files, repo):
                path = from_part(path, line, files, repo)
            else:
                matches = [f for f in repo_files(repo) if os.path.basename(f) == path]
                if len(matches) == 1:
                    path = matches[0]
        if not os.path.isfile(os.path.join(repo, path)) or line > file_length(repo, path):
            not_shown.append(f"{path}:{line}")
            continue
        if any(abs(line - x) <= WINDOW for x in chosen.get(path, [])):
            continue                                 # already inside a window we show
        if sum(len(v) for v in chosen.values()) >= MAX_LOCATIONS:
            not_shown.append(f"{path}:{line}")
            continue
        chosen.setdefault(path, []).append(line)
    ranges = {p: [(l - WINDOW, l + WINDOW) for l in lines] for p, lines in chosen.items()}
    blocks = render_ranges(repo, ranges)
    shown = {}
    for path, a, b, _ in blocks:
        shown.setdefault(path, []).append((a, b))
    return (audit.render([blk for *_, blk in blocks]) if blocks else ""), shown, not_shown, chosen


# ---------- upstream (the project this code was forked from) ----------

UPSTREAM_AROUND = 40      # upstream lines shown on each side of the mapped line
MAX_REMOVED_LINES = 30    # upstream lines the fork removed near a cited line, listed at most


def _git(repo, *args):
    try:
        res = subprocess.run(audit.GIT + ["-C", repo, *args], capture_output=True, text=True,
                             errors="replace", timeout=30, env=audit.GIT_ENV)
    except (OSError, subprocess.SubprocessError):
        return None
    return res.stdout if res.returncode == 0 else None


def _hunks(diff_text):
    """[[old_start, old_len, new_start, new_len, [(old_no, removed_text)], [added_text]]] from a `git diff -U0`."""
    hunks, cur, old_no = [], None, 0
    for line in diff_text.splitlines():
        m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
        if m:
            a, b = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            c, d = int(m.group(3)), int(m.group(4) if m.group(4) is not None else 1)
            cur = [a, b, c, d, [], []]       # [..., removed (old_no, text), added texts]
            hunks.append(cur)
            old_no = a
        elif cur is not None and line.startswith("-") and not line.startswith("---"):
            cur[4].append((old_no, line[1:]))
            old_no += 1
        elif cur is not None and line.startswith("+") and not line.startswith("+++"):
            cur[5].append(line[1:])
    return hunks


def map_to_upstream(hunks, line):
    """(upstream line, 'unchanged' | 'changed' | 'added') for a line number in the fork's version of a file."""
    delta = 0
    for a, b, c, d, *_ in hunks:
        if d > 0 and c <= line <= c + d - 1:
            return (a if a > 0 else 1), ("changed" if b > 0 else "added")
        if (d > 0 and c + d - 1 < line) or (d == 0 and c < line):
            delta += d - b
    return line - delta, "unchanged"


def upstream_view(repo, rev, cited, before=""):
    """Labelled upstream code for each cited line: the same place in `rev`, the fork's change status, removed lines.
    before (a version's name): rev is that version, the one before the change under review, and the labels say so."""
    name, tag, by = (before, "BEFORE", "this change") if before else (rev, "UPSTREAM", "the fork")
    blocks = []
    for path, lines in cited.items():
        if _git(repo, "cat-file", "-e", f"{rev}:{path}") is None:
            blocks.append(f"=== {tag} {name}: {path} does not exist there; the whole file is new in {'this change' if before else 'this fork'} ===")
            continue
        up_src = _git(repo, "show", f"{rev}:{path}")
        diff = _git(repo, "diff", "-U0", "--no-color", "--no-ext-diff", "--no-textconv", "--diff-algorithm=histogram", rev, "--", path)
        try:
            fork_lines = audit.read_text(os.path.join(repo, path), "replace").splitlines()
        except OSError:
            fork_lines = []
        if up_src is None or diff is None:
            continue
        up_lines, hunks = up_src.splitlines(), _hunks(diff)
        for line in lines:
            up, status = map_to_upstream(hunks, line)
            a, b = max(1, up - UPSTREAM_AROUND), min(len(up_lines), up + UPSTREAM_AROUND)
            width = len(str(b))
            body = "\n".join(f"{i:>{width}}| {up_lines[i - 1]}" for i in range(a, b + 1))
            near = [h for h in hunks if h[1] > 0 and ((h[3] > 0 and h[2] <= line + WINDOW and h[2] + h[3] - 1 >= line - WINDOW)
                                                     or (h[3] == 0 and abs(h[2] - line) <= WINDOW))]
            # Lines the fork kept (moved or re-aligned by the diff) are not removals: drop a '-' line whose text still
            # appears in the same hunk's '+' lines or in the fork's code near the cited line (each copy cancels one).
            window_text = [t.strip() for t in fork_lines[max(0, line - 1 - WINDOW):line + WINDOW]]
            kept = {}
            for h in near:
                for t in h[5]:
                    kept[t.strip()] = kept.get(t.strip(), 0) + 1
            for t in window_text:
                kept[t] = kept.get(t, 0) + 1
            removed = []
            for h in near:
                for n, t in h[4]:
                    key = t.strip()
                    if not key or key in ("{", "}", "};", "") or key.startswith("//"):
                        continue
                    if kept.get(key, 0) > 0:
                        kept[key] -= 1
                        continue
                    removed.append((n, t))
            removed = sorted(sorted(removed, key=lambda r: abs(r[0] - up))[:MAX_REMOVED_LINES])  # nearest first
            old = name if before else "upstream"
            note = {"unchanged": f"unchanged from {old}", "changed": f"CHANGED by {by}", "added": f"ADDED by {by} (not in {old})"}[status]
            if before and status == "unchanged" and any(h[2] - 3 <= line <= h[2] + max(h[3], 1) + 2 for h in near):
                note += ", but this change removed or rewrote lines right next to it"
            block = (f"=== {tag} {name}: {path} lines {a}-{b} (the cited line {path}:{line} is {note}; it maps to "
                     f"{old} line {up}) ===\n{body}\n=== END {tag} ===")
            if removed and before:
                block += (f"\nLines this change removed or rewrote within {WINDOW} lines of {path}:{line}:\n"
                          + "\n".join(f"  {name} line {n}: {t}" for n, t in removed))
            elif removed:
                block += (f"\nUpstream lines the fork changed or removed within {WINDOW} lines of {path}:{line} (compare "
                          "with the fork's code above before calling any of them a removal):\n"
                          + "\n".join(f"  upstream {n}: {t}" for n, t in removed))
            blocks.append(block)
    return "\n\n".join(blocks)


# ---------- related code ----------

TO_CHECK = re.compile(r"\bTo check\**\s*:\**\s*(.+?)(?=\s*\**\b(?:Exploit|Fix|Who|Impact)\**\s*:|\Z)", re.S | re.I)


def claim_names(text):
    """Code names a claim mentions: those in its 'To check:' field first (the first review names there the code that
    decides it), then identifiers in `backticks`, then CamelCase, CONST_CASE, snake_case, m_member."""
    names = []
    for part in [m.group(1) for m in TO_CHECK.finditer(text)] + [text]:
        names += [n for n in _claim_names(part) if n not in names]
    return names[:MAX_NAMES]


def _claim_names(text):
    text = audit.LOCATION.sub(" ", text)
    text = re.sub(r"[\w./+-]+\.(?:cpp|cxx|cc|c|hpp|hh|h|mm|m|cs|py|js|mjs|cjs|jsx|ts|tsx|vue|svelte|html|htm|sol|vy|go|rs|java|kt|scala|swift|rb|php|lua|pl|exs|ex|dart|zig|sh|sql|md)\b", " ", text)
    cands = []
    for span in re.findall(r"`([^`\n]{1,200})`", text):
        span = re.sub(r'"(?:[^"\\]|\\.)*"', " ", span)            # words inside string literals are not names
        one = re.fullmatch(r"\s*[A-Za-z_]\w*\s*", span)
        for m in re.finditer(r"(?<![\w.])[A-Za-z_]\w*", span):
            tok = m.group(0)
            if (one or "_" in tok or tok[0].isupper() or re.search(r".[A-Z]", tok)
                    or re.match(r"\s*(\(|\.|->|::)", span[m.end():])):
                cands.append(tok)
    cands += re.findall(r"(?<![\w.])(?:[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*|[A-Z][A-Z0-9]*_[A-Z0-9_]+|m_[A-Za-z0-9_]+|"
                        r"[a-z][a-z0-9]*_[a-z0-9_]+)(?!\w)", text)
    names = []
    for c in cands:
        if (len(c) < 4 or c.lower() in STOP or c.lower() in CONTROL or c in names or c.isdigit()
                or re.fullmatch(r"CWE[\w-]*|[A-Z]{1,4}\d*", c)):
            continue
        names.append(c)
    return names


def git_grep(repo, name):
    """[(path, line, text)] for whole-word uses of name in the repo's source (read-only)."""
    try:
        res = subprocess.run(audit.GIT + ["-C", repo, "-c", "submodule.recurse=false", "grep", "--untracked", "-n", "-I", "-F", "-w", "-e", name,
                                           "--"] + GREP_PATHS, capture_output=True, text=True, errors="replace",
                             timeout=30, env=audit.GIT_ENV)
    except (OSError, subprocess.SubprocessError):
        return []
    if res.returncode not in (0, 1):
        return []
    hits = []
    for row in res.stdout.splitlines():
        m = re.match(r"^(.+?):(\d+):(.*)$", row)
        if m:
            hits.append((m.group(1), int(m.group(2)), m.group(3)))
    return hits


def is_comment(code):
    return code.strip().startswith(("//", "*", "/*", "# "))


def is_definition(code, name):
    """Does this source line declare or define `name` (function, type, constant, enum value, member)?"""
    s = code.strip()
    if not s or is_comment(s) or s.startswith(("#include", "}", ":")):
        return False
    if re.match(r"(return|if|else|elif|for|while|switch|case|throw|raise|assert|delete|await|yield|defer|go|emit|revert|not|"
                r"echo|puts|print|LogPrint\w*|LogPrintf)\b", s):
        return False
    n = re.escape(name)
    m = NAMED_DEF.match(s)                                                  # def f(), func (s *T) F(), pub fn f(), function f()
    if m and m.group(1) == name:
        return True
    if re.match(rf"(?:(?:async|static|get|set|public|private|protected|override)\s+)*{n}\s*\([^();]*\)\s*(?::\s*[^;{{}}]+)?\{{\s*$", s):
        return True                                                         # a method in a JavaScript or TypeScript class
    if re.search(rf"#\s*define\s+{n}\b", s):
        return True
    if re.search(rf"\b(class|struct|enum|union|using|typedef|namespace)\b[^;=(]*\b{n}\b", s):
        return True
    if re.fullmatch(r"[A-Z][A-Z0-9_]*", name) and re.match(rf"{n}\s*(=(?!=)|,|$)", s):     # enum value
        return True
    prefix = s.split(name)[0]
    if "<<" in prefix or ">>" in prefix:
        return False
    if re.match(rf"^[\w:<>\[\],\s\*&]+?\b{n}\s*(;|=(?!=)|\{{|\[)", s) and "(" not in prefix:
        return True                                                         # variable / member / constant
    m = re.match(rf"^([\w:<>\[\],\s\*&~]+?)\b(?:\w+::)*{n}\s*\(", s)        # function declaration / definition
    return bool(m and m.group(1).strip() and m.group(1).strip() not in ("new", "delete", "else", "return"))


NAMED_DEF = re.compile(r"^\s*(?:[\w()@]+\s+)*?(?:def|func|fn|fun|function)\s+(?:\([^()]*\)\s*)?(?:self\.)?([A-Za-z_]\w*)\s*(?:[(<\[]|$)")
DEF_LINE = re.compile(r"^\s*(?:[\w:<>\[\],\*&~]+\s+)+?(?:\w+::)*([A-Za-z_]\w*)\s*\([^;]*\)\s*(?:const\s*)?"
                      r"(?:noexcept\s*)?(?:(?:override|final)\s*)*(?:\{.*|;)?\s*$")


def called_near(src, lines, skip):
    """Functions called within CALLEE_AROUND lines of the cited lines of one file, as [(feeds, name, cls)]: calls whose
    result is assigned to a variable the cited line uses (feeds=True) first, then the rest, nearest first. cls is the
    class the call belongs to when that is knowable (Foo::bar(), or an unqualified call inside a Foo:: method), else
    None (a call on some object, obj.bar() or ptr->bar())."""
    seen, out = set(skip), []
    for line in lines:
        if not 1 <= line <= len(src):
            continue
        own_class = enclosing_class(src, line)
        cited_code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', src[line - 1].split("//")[0])
        # Variables the cited line reaches INTO (ptr->x, obj.x, arr[i], *ptr): the call that produced one of them
        # (a lookup, a parse) is what decides whether that access is safe.
        used = {w for w in re.findall(r"[A-Za-z_]\w*", cited_code) if len(w) > 1 and w.lower() not in CONTROL
                and re.search(rf"(?:\*\s*{re.escape(w)}\b|\b{re.escape(w)}\s*(?:->|\.(?!\.)|\[))", cited_code)}
        span = range(max(1, line - CALLEE_AROUND), min(len(src), line + CALLEE_AROUND) + 1)
        for i in sorted(span, key=lambda i: (abs(i - line), i)):
            code = src[i - 1]
            if is_comment(code):
                continue
            code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', code.split("//")[0])
            feeds = i < line and any(re.search(rf"\b{re.escape(w)}\s*(?:=(?!=)|\{{)", code) for w in used)
            for m in re.finditer(r"(?<![\w])([A-Za-z_]\w*)\s*(?:<[^<>()]*>)?\s*\(", code):
                fn, before = m.group(1), code[:m.start()].rstrip()
                qual = re.search(r"(\w+)\s*::\s*$", before)
                if qual and qual.group(1) == "std":
                    continue
                if (fn in seen or len(fn) < 4 or fn.lower() in CONTROL or fn.lower() in STOP or fn in COMMON_CALLS
                        or re.fullmatch(r"[A-Z0-9_]+", fn) or is_definition(code, fn)):
                    continue
                seen.add(fn)
                cls = qual.group(1) if qual else (None if before.endswith((".", "->")) else own_class)
                out.append((not feeds, abs(i - line), fn, cls))
    return [(not nf, fn, cls) for nf, _, fn, cls in sorted(out, key=lambda x: (x[0], x[1]))]


def enclosing_class(src, line):
    """The class of the function a line sits in (Wallet for a line inside Wallet::IsMine); None inside a free
    function or when it can't tell."""
    for i in range(min(line, len(src)), max(0, line - 400), -1):
        row = src[i - 1]
        if row[:1] in (" ", "\t", "", "/", "#", "}", "{"):
            continue
        m = re.match(r"^[\w:<>\[\],\*&~ ]*?\b(\w+)::~?\w+\s*\(", row)
        if m:
            return m.group(1)
        if "(" in row:            # a free function's header (static bool Foo(...)) decides: no class
            return None
    return None


def related_code(repo, text, shown, cited=None):
    """(labelled related code, ['path:a-b', ...]) for a claim, skipping what the main code windows already show.
    cited ({path: [lines]}) adds the definitions of functions called near those lines."""
    names = claim_names(text)
    if not names and not cited:
        return "", []
    claim_lower = text.lower()
    qualifiers = {}
    for qual, nm in re.findall(r"(\w+)::(\w+)", text):
        qualifiers.setdefault(nm, set()).add(qual)
    file_lines = {}

    def lines_of(path):
        if path not in file_lines:
            with open(os.path.join(repo, path), encoding="utf-8", errors="replace") as fh:
                file_lines[path] = fh.read().splitlines()
        return file_lines[path]

    def in_shown(path, line):
        return any(a <= line <= b for a, b in shown.get(path, []))

    def stem(path):
        return os.path.splitext(os.path.basename(path))[0].lower()

    shown_stems = {stem(p) for p in shown}
    claim_words = set(re.findall(r"[a-z]{3,}", claim_lower))

    def overlap(fn):
        """How many CamelCase/snake words of a function name the claim also uses (order, refund, total...)."""
        words = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", fn)
        return sum(1 for w in words if len(w) >= 3 and any(w.lower() in cw for cw in claim_words))

    cands, first_hop, searched = [], [], set(names)

    # Definitions of the functions called near the cited lines (what decides reachability is often one call away,
    # e.g. a lookup that may or may not validate its input). Calls whose result the cited line uses go first. A call
    # is only resolved when its class is clear: Foo::bar(), an unqualified call inside a Foo:: method, or a name
    # defined in one place only; otherwise a same-named method of another class could be shown by mistake.
    callees = []
    for path, lines in (cited or {}).items():
        try:
            src = lines_of(path)
        except OSError:
            continue
        callees += called_near(src, lines, searched | {fn for _, fn, _ in callees})
    callees.sort(key=lambda c: not c[0])

    def has_body(p, l):
        try:
            after = " ".join(lines_of(p)[l - 1:l + 2])
        except OSError:
            return False
        return "{" in after.split(";")[0]

    for feeds, fn, cls in callees[:MAX_CALLEES]:
        searched.add(fn)
        defs = [(p, l, c) for p, l, c in git_grep(repo, fn)
                if is_definition(c, fn) and re.search(rf"\b{re.escape(fn)}\s*\(", c) and not in_shown(p, l)]
        if not defs:
            continue
        if cls:
            mine = [d for d in defs if f"{cls}::{fn}" in d[2] or stem(d[0]) == cls.lower()]
            if mine:
                defs = mine
            elif len({stem(d[0]) for d in defs}) > 1:
                continue
        elif len({stem(d[0]) for d in defs}) > 1:
            continue
        defs.sort(key=lambda d: (not has_body(d[0], d[1]), d[0] not in cited, not d[0].endswith((".cpp", ".cc", ".c"))))
        for p, l, _ in defs[:MAX_DEFS_PER_CALLEE]:
            cands.append((-0.5 if feeds else 1.5, p, l - DEF_BEFORE, l + DEF_AFTER))
            first_hop.append((p, l - DEF_BEFORE, l + DEF_AFTER))

    for name in names:
        all_hits = git_grep(repo, name)
        hits = all_hits
        if name.startswith("m_"):   # a member: only its own class's files (Order.h and Order.cpp, say)
            hits = [h for h in all_hits if stem(h[0]) in shown_stems]
            if not any(is_definition(c, name) for _, _, c in hits):
                hits = hits + [h for h in all_hits if h[0].endswith((".h", ".hpp")) and is_definition(h[2], name)]
        defs = [(p, l, c) for p, l, c in hits if is_definition(c, name) and not in_shown(p, l)]
        quals = {q.lower() for q in qualifiers.get(name, set())}
        # Order: the qualified class's own definition (Foo:: in the claim), the cited file's own, headers, files the
        # claim names (e.g. Transaction.h for "transaction").
        defs.sort(key=lambda d: (not (quals and (stem(d[0]) in quals or any(f"{q}::{name}".lower() in d[2].lower()
                                                                            for q in quals))),
                                 d[0] not in shown,
                                 not d[0].endswith((".h", ".hpp")),
                                 stem(d[0]) not in claim_lower))
        uses = []
        if len(hits) <= MAX_HITS_PER_NAME:
            free = [(p, l) for p, l, c in hits if not is_definition(c, name) and not in_shown(p, l)
                    and not is_comment(c)]
            other = [u for u in free if u[0] not in shown]
            same = [u for u in free if u[0] in shown]
            uses = [(1, u) for u in other[:MAX_USES_PER_NAME]] + [(3, u) for u in same[:3]]
        for p, l, _ in defs[:MAX_DEFS_PER_NAME]:
            cands.append((0, p, l - DEF_BEFORE, l + DEF_AFTER))
            first_hop.append((p, l - DEF_BEFORE, l + DEF_AFTER))
        for pri, (p, l) in uses:
            cands.append((pri, p, l - USE_AROUND, l + USE_AROUND))
            first_hop.append((p, l - USE_AROUND, l + USE_AROUND))

    # Second hop: who calls the functions defined inside those snippets (e.g. a check elsewhere that guards the
    # claimed case). Names that share the claim's words go first; constructors and very common names are skipped.
    hop2 = []
    for p, a, b in first_hop:
        try:
            src = lines_of(p)
        except OSError:
            continue
        for raw in src[max(0, a - 1):b]:
            if re.match(r"\s*(?:(?:return|throw|case|delete)\b|:)", raw):
                continue
            m = NAMED_DEF.match(raw) or DEF_LINE.match(raw)
            if not m:
                continue
            fn = m.group(1)
            if (fn in searched or fn.lower() in CONTROL or fn.lower() in STOP or len(fn) < 4 or fn.isupper()
                    or fn.lower() == stem(p)):
                continue
            searched.add(fn)
            hop2.append(fn)
    hop2.sort(key=lambda fn: -overlap(fn))
    done = 0
    for fn in hop2:
        if done >= MAX_SECOND_HOP:
            break
        hits = git_grep(repo, fn)
        if not hits or len(hits) > MAX_HITS_PER_NAME:
            continue
        done += 1
        pri = 0.5 if overlap(fn) >= 3 else 2.5   # strong name match: likely the guard or caller that settles it
        callers = [(p, l) for p, l, c in hits if not is_definition(c, fn) and not in_shown(p, l) and not is_comment(c)]
        for p, l in callers[:MAX_CALLERS_PER_FN]:
            cands.append((pri, p, l - USE_AROUND, l + USE_AROUND))

    # Most useful first: definitions; uses in other files and callers that share the claim's words; other callers;
    # uses in the cited file. Budget by the real length of the lines each snippet adds (shared lines count once,
    # lines already in the main windows are free and not repeated).
    cands.sort(key=lambda c: c[0])
    covered = {p: {i for a, b in spans for i in range(a, b + 1)} for p, spans in shown.items()}
    chosen, used = {}, 0
    for _, p, a, b in cands:
        try:
            src = lines_of(p)
        except OSError:
            continue
        a, b = max(1, a), min(len(src), b)
        new = [i for i in range(a, b + 1) if i not in covered.get(p, set())]
        cost = sum(len(src[i - 1]) + 8 for i in new) + (80 if new else 0)
        if not new or used + cost > RELATED_CHARS:
            continue
        run_start = prev = new[0]
        for i in new[1:] + [None]:
            if i is None or i != prev + 1:
                chosen.setdefault(p, []).append((run_start, prev))
                if i is not None:
                    run_start = i
            if i is not None:
                prev = i
        covered.setdefault(p, set()).update(new)
        used += cost
    blocks = render_ranges(repo, chosen)
    text_out, listed, total = [], [], 0
    for path, a, b, blk in blocks:
        rendered = audit.render([blk])
        if total + len(rendered) > RELATED_CHARS + 2000:
            continue
        text_out.append(rendered.replace("=== FILE:", "=== RELATED:", 1))
        listed.append(f"{path}:{a}-{b}")
        total += len(rendered)
    return "\n\n".join(text_out), listed


# ---------- follow-up lookup (--follow-up) ----------

ANSWER_FIELD = re.compile(r"^[ \t>*#_`-]*(VERDICT|WHO CAN TRIGGER IT|WHAT THEY GET|SEVERITY|WHY|HOW TO PROVE IT)"
                          r"[ \t*_`]*:", re.I | re.M)
ASKS_TO_TRACE = re.compile(r"trac(?:e|ing)|callers?\b|call sites?|grep|who (?:calls|sets|adds|marks)|\bwhere\b", re.I)


def answer_fields(answer):
    """{FIELD: text} from the final part of a model answer (after any reasoning); a field given twice keeps the last."""
    final = (answer or "").split("</think>")[-1]
    marks = list(ANSWER_FIELD.finditer(final))
    fields = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(final)
        fields[m.group(1).upper()] = final[m.end():end].strip()
    return fields


def follow_up_names(answer, searched):
    """Code names a CAN'T TELL answer says would settle the claim, most useful first: names in HOW TO PROVE IT that it
    asks to trace (callers of X, where X is set, grep for X), the rest of HOW TO PROVE IT, then the same for WHY.
    Names the first lookup already searched are left out."""
    fields = answer_fields(answer)
    ranked, seen = [], set(searched)
    for base, key in ((0, "HOW TO PROVE IT"), (2, "WHY")):
        txt = fields.get(key, "")
        for name in _claim_names(txt):
            if name in seen:
                continue
            seen.add(name)
            pos = txt.find(name)
            near = txt[max(0, pos - 60): pos + len(name) + 25]
            ranked.append((base + (0 if ASKS_TO_TRACE.search(near) else 1), len(ranked), name))
    ranked.sort()
    return [name for _, _, name in ranked[:FOLLOW_UP_NAMES]]


def enclosing_function(src, line):
    """Line number of the header of the function a line sits in (the nearest top-level line above it with a '('),
    or None."""
    for i in range(min(line, len(src)), max(0, line - 400), -1):
        row = src[i - 1]
        if row[:1] in (" ", "\t", "", "/", "#", "}", "{", "*"):
            continue
        if "(" in row and not row.rstrip().endswith(";"):
            return i
    return None


def body_end(src, line):
    """Last line of the body that opens at or just after a definition line (brace matching), capped at
    FOLLOW_UP_BODY lines; line + DEF_AFTER for a declaration or when no body opens within 3 lines."""
    depth, opened = 0, False
    for i in range(line, min(len(src), line + FOLLOW_UP_BODY) + 1):
        row = re.sub(r"//.*", "", src[i - 1])
        row = re.sub(r'"(?:[^"\\]|\\.)*"', " ", row)
        row = re.sub(r"'(?:[^'\\]|\\.)*'", " ", row)
        for ch in row:
            if ch == "{":
                depth, opened = depth + 1, True
            elif ch == "}" and opened:
                depth -= 1
                if depth == 0:
                    return i
            elif ch == ";" and not opened:
                return line + DEF_AFTER
        if not opened and i >= line + 3:
            return line + DEF_AFTER
    return min(len(src), line + FOLLOW_UP_BODY)


def follow_up_code(repo, names, shown, whole=False):
    """(labelled code, ['path:a-b', ...]) for a follow-up: for each name in turn, its definitions (bodies first) and up
    to FOLLOW_UP_CALLS places that call or use it (tests last), each with the header of the function it sits in.
    whole: show each definition's body whole (up to FOLLOW_UP_BODY lines) instead of its first DEF_AFTER lines.
    Lines already shown are skipped; the total stays under about FOLLOW_UP_CHARS."""
    file_lines = {}

    def lines_of(path):
        if path not in file_lines:
            with open(os.path.join(repo, path), encoding="utf-8", errors="replace") as fh:
                file_lines[path] = fh.read().splitlines()
        return file_lines[path]

    def has_body(p, l):
        try:
            after = " ".join(lines_of(p)[l - 1:l + 2])
        except OSError:
            return False
        return "{" in after.split(";")[0]

    def is_test(p):
        return bool(re.search(r"(^|/)(tests?|bench|fuzz)/|_tests?\.\w+$|\.(test|spec)\.\w+$|(^|/)test_[^/]*$", p))

    cands = []
    for rank, name in enumerate(names):
        hits = git_grep(repo, name)
        defs = [(p, l) for p, l, c in hits if is_definition(c, name)]
        defs.sort(key=lambda d: (is_test(d[0]), not has_body(*d), not d[0].endswith((".cpp", ".cc", ".c"))))
        for p, l in defs[:FOLLOW_UP_DEFS]:
            end = l + DEF_AFTER
            if whole:
                try:
                    end = max(end, body_end(lines_of(p), l))
                except OSError:
                    pass
            cands.append((rank, 0, p, l - DEF_BEFORE, end))
        if len(hits) > MAX_HITS_PER_NAME:
            continue
        uses = [(p, l) for p, l, c in hits if not is_definition(c, name) and not is_comment(c)]
        uses.sort(key=lambda u: is_test(u[0]))
        for p, l in uses[:FOLLOW_UP_CALLS]:
            try:
                head = enclosing_function(lines_of(p), l)
            except OSError:
                continue
            if head and head < l - CALL_BEFORE:
                cands.append((rank, 1, p, head, head))
            cands.append((rank, 1, p, l - CALL_BEFORE, l + CALL_AFTER))
    cands.sort(key=lambda c: (c[0], c[1]))
    covered = {p: {i for a, b in spans for i in range(a, b + 1)} for p, spans in shown.items()}
    chosen, used = {}, 0
    for _, _, p, a, b in cands:
        try:
            src = lines_of(p)
        except OSError:
            continue
        a, b = max(1, a), min(len(src), b)
        new = [i for i in range(a, b + 1) if i not in covered.get(p, set())]
        cost = sum(len(src[i - 1]) + 8 for i in new) + (80 if new else 0)
        if not new or used + cost > FOLLOW_UP_CHARS:
            continue
        run_start = prev = new[0]
        for i in new[1:] + [None]:
            if i is None or i != prev + 1:
                chosen.setdefault(p, []).append((run_start, prev))
                if i is not None:
                    run_start = i
            if i is not None:
                prev = i
        covered.setdefault(p, set()).update(new)
        used += cost
    text_out, listed, total = [], [], 0
    for path, a, b, blk in render_ranges(repo, chosen):
        rendered = audit.render([blk])
        if total + len(rendered) > FOLLOW_UP_CHARS + 2000:
            continue
        text_out.append(rendered.replace("=== FILE:", "=== MORE:", 1))
        listed.append(f"{path}:{a}-{b}")
        total += len(rendered)
    return "\n\n".join(text_out), listed


def need_names(answer):
    """Names on the last NEED: line of an answer (a follow-up that still can't tell is asked to add one)."""
    m = None
    for m in NEED_LINE.finditer((answer or "").split("</think>")[-1]):
        pass
    if not m:
        return []
    items = [t.strip(" `*_.") for t in m.group(1).split(",")]
    return _claim_names(" ".join(f"`{t}`" for t in items if t))


def _add_span(seen, item):
    p, _, ab = item.rpartition(":")
    a, _, b = ab.partition("-")
    if a.isdigit() and b.isdigit():
        seen.setdefault(p, []).append((int(a), int(b)))


def follow_up_rounds(ask, user, answer, text, repo, shown, related_list, n, log, rounds):
    """Like follow_up, but up to `rounds` look-ups: while the answer stays CAN'T TELL and there is code it names that
    hasn't been shown, show that code (definitions whole) and ask again; from the second look-up on, the names on
    its NEED: line come first. Returns (answer, verdict, severity, note) for the last answer that has a verdict; the
    note keeps the earlier answers and lists the code each look-up showed."""
    first_verdict, first_sev = parse_verdict(answer)
    searched = set(claim_names(text))
    seen = {p: list(spans) for p, spans in shown.items()}
    for item in related_list:
        _add_span(seen, item)
    cur, verdict, sev = answer, first_verdict, first_sev
    blocks, notes, earlier, used = [], [], [], 0
    for rnd in range(1, rounds + 1):
        names = []
        for name in need_names(cur) + follow_up_names(cur, searched):
            if name not in names and name not in searched:
                names.append(name)
        names = names[:FOLLOW_UP_NAMES]
        more, more_list = follow_up_code(repo, names, seen, whole=True) if names else ("", [])
        if not more:
            notes.append(f"_Look-up {rnd}: the answer named no code that wasn't shown already._")
            print(f"(follow-up {rnd}: nothing new to show)", file=sys.stderr)
            break
        searched.update(names)
        for item in more_list:
            _add_span(seen, item)
        blocks.append(f"--- Look-up {rnd}, for {', '.join(names)}:\n\n{more}")
        notes.append(f"_Follow-up code shown (look-up {rnd}, for {', '.join(names)}): {', '.join(more_list)}_")
        print(f"(follow-up {rnd}: CAN'T TELL; looking up {', '.join(names)}: {', '.join(more_list)})", file=sys.stderr)
        last = rnd == rounds
        final = cur.split("</think>")[-1].strip()
        prompt = (user + "\n\nYOUR LATEST ANSWER to this claim:\n<latest_answer>\n" + final[:FIRST_ANSWER_CHARS]
                  + "\n</latest_answer>\n\nMORE code, looked up for names your answers mention: definitions (whole "
                  "bodies where they fit) and places that call or use them, each with the header of the function it "
                  "sits in:\n\n" + "\n\n".join(blocks)
                  + "\n\nYour latest answer was CAN'T TELL. Read the MORE code, then answer again in the required "
                  "shape. If the code shown now settles the claim either way, give that verdict; if it still does "
                  "not, CAN'T TELL is the right answer."
                  + ("" if last else " If you answer CAN'T TELL, end with one more line: NEED: up to 4 function or "
                     "variable names, comma-separated, whose code would settle it."))
        try:
            again = ask(prompt)
        except (Exception, SystemExit) as e:  # noqa: BLE001 - keep the last answer if a call fails
            print(f"(follow-up {rnd} call failed, keeping the last answer: {type(e).__name__}: {e})", file=sys.stderr)
            notes.append(f"_Look-up {rnd}: the call failed ({type(e).__name__}); the answer before it stands._")
            break
        if not has_verdict(again):
            notes.append(f"_Look-up {rnd}: the answer had no verdict; the answer before it stands._")
            break
        earlier.append((rnd, verdict, cur))
        cur = again
        verdict, sev = parse_verdict(again)
        used = rnd
        print(f"(follow-up {rnd} verdict: {verdict})", file=sys.stderr)
        if verdict != "CAN'T TELL":
            break
    log.append((n, verdict if used else "nothing new to show"))
    note = ""
    for rnd, v, a in earlier:
        label = (f"First answer: {v} (before the follow-up lookup)" if rnd == 1
                 else f"Answer after look-up {rnd - 1}: {v}")
        note += f"\n\n<details><summary>{label}</summary>\n\n{a}\n\n</details>"
    note += "".join("\n\n" + x for x in notes)
    if used:
        note += f"\n\n_Look-ups used: {used} of {rounds}._"
    return cur, verdict, sev, note


def follow_up(ask, user, answer, text, repo, shown, related_list, n, log):
    """Ask once more about a CAN'T TELL answer, now with the code it names. Returns (answer, verdict, severity, note):
    the new answer when it has a verdict, else the first one; note says in the --out file what happened."""
    first_verdict, first_sev = parse_verdict(answer)
    names = follow_up_names(answer, set(claim_names(text)))
    seen = {p: list(spans) for p, spans in shown.items()}
    for item in related_list:
        p, _, ab = item.rpartition(":")
        a, _, b = ab.partition("-")
        if a.isdigit() and b.isdigit():
            seen.setdefault(p, []).append((int(a), int(b)))
    more, more_list = follow_up_code(repo, names, seen) if names else ("", [])
    if not more:
        log.append((n, "nothing new to show"))
        print("(follow-up: CAN'T TELL, but the answer names no code that isn't shown already)", file=sys.stderr)
        return answer, first_verdict, first_sev, "\n\n_Follow-up lookup: the answer named no code that wasn't shown already._"
    print(f"(follow-up: CAN'T TELL; looking up {', '.join(names)}: {', '.join(more_list)})", file=sys.stderr)
    first_final = answer.split("</think>")[-1].strip()
    prompt = (user + "\n\nYOUR FIRST ANSWER to this claim:\n<first_answer>\n" + first_final[:FIRST_ANSWER_CHARS]
              + "\n</first_answer>\n\nMORE code, looked up for names your first answer mentions (" + ", ".join(names)
              + "): their definitions, and places that call or use them, each with the header of the function it "
              "sits in:\n\n" + more
              + "\n\nYour first answer was CAN'T TELL. Read the MORE code, then answer again in the required shape. "
              "If the code shown now settles the claim either way, give that verdict; if it still does not, "
              "CAN'T TELL is the right answer.")
    shown_note = f"\n\n_Follow-up code shown (for {', '.join(names)}): {', '.join(more_list)}_"
    try:
        again = ask(prompt)
    except (Exception, SystemExit) as e:  # noqa: BLE001 - keep the first answer if the second call fails
        print(f"(follow-up call failed, keeping the first answer: {type(e).__name__}: {e})", file=sys.stderr)
        log.append((n, "call failed"))
        return answer, first_verdict, first_sev, shown_note + f"\n\n_The follow-up call failed ({type(e).__name__}); the first answer stands._"
    if not has_verdict(again):
        log.append((n, "no verdict"))
        return answer, first_verdict, first_sev, shown_note + "\n\n_The follow-up answer had no verdict; the first answer stands._"
    verdict, sev = parse_verdict(again)
    log.append((n, verdict))
    print(f"(follow-up verdict: {verdict})", file=sys.stderr)
    return again, verdict, sev, (f"\n\n<details><summary>First answer: {first_verdict} (before the follow-up lookup)"
                                 f"</summary>\n\n{answer}\n\n</details>" + shown_note)


# ---------- verdicts ----------

VERDICT_RE = re.compile(r"^[\s>*#_`-]*VERDICT[\s*_`]*:[\s*_`]*(CONFIRMED|LIKELY|FALSE\s+ALARM|CAN'?T\s+TELL|CANNOT\s+TELL)",
                        re.I | re.M)
WHO_RE = re.compile(r"^[ \t>*#_`-]*WHO CAN TRIGGER IT[ \t*_`]*:[ \t*_`]*([^\n]+)", re.I | re.M)
SEVERITY_RE = re.compile(r"^[\s>*#_`-]*SEVERITY[\s*_`]*:[\s*_`]*(critical|high|medium|low|none)", re.I | re.M)


def has_verdict(answer):
    """Does the answer (after any reasoning) contain a well-formed VERDICT line?"""
    return bool(VERDICT_RE.search((answer or "").split("</think>")[-1]))


def parse_verdict(answer):
    """(verdict, severity) from the model's answer: the last well-formed VERDICT/SEVERITY lines after any reasoning."""
    body = (answer or "").split("</think>")[-1]
    vs, ss = VERDICT_RE.findall(body), SEVERITY_RE.findall(body)
    verdict = "CAN'T TELL"
    if vs:
        v = re.sub(r"\s+", " ", vs[-1].upper())
        verdict = "CAN'T TELL" if v in ("CANT TELL", "CANNOT TELL") else v
    return verdict, (ss[-1].lower() if ss else "?")


# ---------- resume ----------

DONE_LINE = re.compile(r"^## (\d+)\. (CONFIRMED|LIKELY|CAN'T TELL|FALSE ALARM|NO ANSWER|NOT CHECKED): \[(\w+) -> ([^\]]+)\] "
                       r"`([^`]*)` (.*)$", re.M)


def load_previous(path, items):
    """({n: result row} already checked in an interrupted --out file, the file text to keep before continuing).

    Findings marked NOT CHECKED are tried again. Refuses if the file's findings don't line up with the report's."""
    text = audit.read_text(path)
    for marker in ("\n---\n\n**Stopped early", "\n---\n\n## Summary:"):
        i = text.find(marker)
        if i != -1:
            text = text[:i]
    done = {}
    for m in DONE_LINE.finditer(text):
        n = int(m.group(1))
        if not 1 <= n <= len(items):
            sys.exit(f"--resume: {audit.shown(path)} has finding {n}, but the report gives only {len(items)}. Use a new --out.")
        sev, title, item_text, part = items[n - 1]
        loc = audit.LOCATION.search(item_text)
        where = loc.group(0) if loc else "?"
        if where != m.group(5) or sev != m.group(3):
            sys.exit(f"--resume: finding {n} in {audit.shown(path)} ({m.group(3)} {m.group(5)}) doesn't match the report "
                     f"({sev} {where}). Use a new --out.")
        if m.group(2) in ("NOT CHECKED", "NO ANSWER"):
            done.pop(n, None)
            continue
        done[n] = (m.group(2), m.group(3), m.group(4), m.group(5), title, part, n)
    return done, text.rstrip("\n") + "\n"


def pick_from_check(path, verdicts, items, min_severity):
    """([(number, item)] that an earlier double-check of the same report gave one of `verdicts`, a note saying so).

    The earlier check's numbers index the same sorted list, so it must have used the same report and --min-severity;
    refuses if a number's place or severity doesn't line up. A finding checked twice (a resumed run) counts with its
    last verdict; one it never reached counts as NOT CHECKED. The pick keeps each finding's own number and is ordered
    by verdict in the order --verdicts gives them, most severe first within each."""
    order = [v.strip().upper() for v in verdicts.split(",") if v.strip()]
    unknown = set(order) - set(VERDICTS)
    if unknown:
        sys.exit(f"--verdicts: unknown {', '.join(sorted(unknown))} (use {', '.join(VERDICTS)})")
    if not os.path.isfile(path):
        sys.exit(f"--from-check: no such file {audit.shown(path)}")
    last = {}
    for m in DONE_LINE.finditer(audit.read_text(path)):
        n = int(m.group(1))
        if not 1 <= n <= len(items):
            sys.exit(f"--from-check: {audit.shown(path)} has finding {n}, but this report gives {len(items)} at "
                     f"--min-severity {min_severity}. Use the report and --min-severity that check used.")
        sev, _, item_text, _ = items[n - 1]
        loc = audit.LOCATION.search(item_text)
        if (loc.group(0) if loc else "?") != m.group(5) or sev != m.group(3):
            sys.exit(f"--from-check: finding {n} in {audit.shown(path)} ({m.group(3)} {m.group(5)}) doesn't match this "
                     f"report at --min-severity {min_severity}. Use the report and --min-severity that check used.")
        last[n] = m.group(2)
    rank = {v: i for i, v in enumerate(order)}
    verdict_of = {n: last.get(n, "NOT CHECKED") for n in range(1, len(items) + 1)}
    picked = sorted(((n, items[n - 1]) for n, v in verdict_of.items() if v in rank),
                    key=lambda p: (rank[verdict_of[p[0]]], p[0]))
    unreached = len(items) - len(last)
    note = (f" Only the {len(picked)} of {len(items)} findings that {os.path.basename(path)} called "
            f"{' / '.join(v.lower() for v in order)}"
            + (f" ({unreached} it never reached count as not checked)" if unreached else "")
            + ", in that order, most severe first within each; numbers are the report's.")
    return picked, note


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description="Double-check an audit.py report's findings with a local model.")
    ap.add_argument("report")
    ap.add_argument("--repo", required=True, help="the repo the report is about (checked out at the reviewed version)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="qwen4")
    ap.add_argument("--think", default="high")
    ap.add_argument("--min-severity", default="medium", choices=audit.SEVERITIES)
    ap.add_argument("--ctx", type=int, default=audit.DEFAULT_CTX, help=f"context window in tokens (default {audit.DEFAULT_CTX})")
    ap.add_argument("--max-tokens", type=int, default=16384)
    ap.add_argument("--until", metavar="HH:MM")
    ap.add_argument("--show-thinking", action="store_true")
    ap.add_argument("--no-related", action="store_true", help="don't add related code from elsewhere in the repo")
    ap.add_argument("--limit", type=int, default=0, help="check only the first N findings (for testing)")
    ap.add_argument("--only", default="", help="comma-separated finding numbers to check, e.g. 2,3 (for testing)")
    ap.add_argument("--resume", action="store_true",
                    help="continue an interrupted run: keep the findings already checked in --out, check the rest")
    ap.add_argument("--lens", default="skeptic", choices=sorted(LENSES),
                    help="skeptic (default), refute (try to disprove it) or trace (follow the code path neutrally)")
    ap.add_argument("--facts", action="append", default=[], metavar="FILE",
                    help="a facts sheet to give the model (repeatable); facts/general.md is always added unless --no-facts")
    ap.add_argument("--no-facts", action="store_true", help="give the model no facts sheets at all")
    ap.add_argument("--upstream", metavar="REV",
                    help="for a fork: also show the same code in the upstream version REV (a tag, branch or commit in this repo)")
    ap.add_argument("--from-check", metavar="CHECKED.md",
                    help="re-check only the findings that this earlier double-check of the same report (made with the "
                         "same --min-severity) gave one of --verdicts, most severe first; e.g. a second model's pass "
                         "over everything the first one did not call a false alarm")
    ap.add_argument("--verdicts", default="CONFIRMED,LIKELY,CAN'T TELL,NO ANSWER,NOT CHECKED",
                    help="with --from-check: the earlier verdicts to re-check, comma-separated (default: all but FALSE ALARM)")
    ap.add_argument("--follow-up", action="store_true",
                    help="when an answer is CAN'T TELL, look up the code it names (definitions, and the places that "
                         "call or use them) and ask once more with that code")
    ap.add_argument("--follow-up-rounds", type=int, default=1, metavar="N",
                    help="with 2 or more: up to N look-ups per CAN'T TELL answer, definitions shown whole, and from "
                         "the second look-up on the names the model asks for on a NEED: line first (implies --follow-up)")
    args = ap.parse_args()
    if args.follow_up_rounds > 1:
        args.follow_up = True
    repo = os.path.expanduser(args.repo)
    facts_text = "" if args.no_facts else audit.load_facts(args.facts, repo=repo)
    facts_names = [] if args.no_facts else [os.path.basename(f) for f in audit.facts_files(args.facts, repo)]
    if args.upstream and _git(repo, "rev-parse", "--verify", "--quiet", f"{args.upstream}^{{commit}}") is None:
        print(f"WARNING: upstream {args.upstream} is not in {audit.shown(repo)}; the upstream view is off.", file=sys.stderr)
        args.upstream = None

    keep = audit.SEVERITIES[: audit.SEVERITIES.index(args.min_severity) + 1]
    warnings = []
    all_items = [f for f in findings_with_text(args.report, warnings) if f[0] in keep]
    all_items.sort(key=lambda f: (audit.SEVERITIES.index(f[0]), f[3]))
    before, old_commit = ("", "") if args.upstream else before_change(args.report, repo)
    system = build_system(args.lens, facts_text, before)
    # Every finding keeps its number in this full sorted list, whatever --from-check, --only and --limit leave out,
    # so numbers never shift between runs (resume, a second model's pass, comparing two check files).
    items = list(enumerate(all_items, 1))
    from_note = ""
    if args.from_check:
        items, from_note = pick_from_check(args.from_check, args.verdicts, all_items, args.min_severity)
    if args.only:
        wanted = {int(x) for x in args.only.split(",")}
        items = [(n, f) for n, f in items if n in wanted]
    if args.limit:
        items = items[: args.limit]
    numbers = {n for n, _ in items}
    deadline = resolve_deadline(args.until, "Double-check")

    if items:
        audit.only_here(args.model)          # stop right here if the model isn't on this computer
    margs = types.SimpleNamespace(model=args.model, ctx=args.ctx, max_tokens=args.max_tokens,
                                  show_thinking=args.show_thinking)
    print(f"Double-checking {len(items)} finding(s) ({', '.join(keep)}) from {audit.shown(args.report)} with {args.model}"
          f"{'' if args.no_related else ', with related code from the repo'}.{from_note}", file=sys.stderr)
    names_by_part = [names for names, _ in audit.read_report_parts(args.report)]
    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    done = {}
    if args.resume and os.path.exists(args.out):
        done, kept = load_previous(args.out, all_items)
        done = {n: r for n, r in done.items() if n in numbers}
        print(f"Resuming: {len(done)} finding(s) already checked in {audit.shown(args.out)}; checking the other "
              f"{len(items) - len(done)}.", file=sys.stderr)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(kept + f"\n- Resumed {datetime.datetime.now():%Y-%m-%d %H:%M}: kept {len(done)} checked "
                    "finding(s), checking the rest.\n")
    else:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(f"# Double-check of {os.path.basename(args.report)} ({args.model}, thinking {args.think}, lens {args.lens})\n\n"
                    f"- Started {datetime.datetime.now():%Y-%m-%d %H:%M}; {len(items)} findings rated {', '.join(keep)}, "
                    "most severe first.\n- Each finding was re-read in a fresh conversation with the code it cites"
                    f"{'' if args.no_related else ' and related code from elsewhere in the repo (definitions, other uses, callers)'}. "
                    "CONFIRMED and LIKELY are the ones worth a human (or Claude) check; nothing here is proven until "
                    "it is reproduced. FALSE ALARM means lower priority, not proven safe. NO ANSWER means the model "
                    "gave no usable verdict twice. NOT CHECKED means the model call failed.\n")
            f.write(f"- Facts sheets: {', '.join(facts_names) or 'none'}; "
                    f"{'code from before the change: ' + before if before else 'upstream view: ' + (args.upstream or 'off')}; "
                    f"follow-up lookup: {('on, up to ' + str(args.follow_up_rounds) + ' rounds') if args.follow_up_rounds > 1 else ('on' if args.follow_up else 'off')}.\n")
            if from_note:
                f.write(f"-{from_note}\n")
            for w in warnings:
                f.write(f"- WARNING: {w}\n")
    results, fails_in_a_row, stop_reason, who_by_n = list(done.values()), 0, "", {}
    follow_ups = []
    for k, (n, (sev, title, text, part)) in enumerate(items, 1):
        if n in done:
            continue
        if deadline and datetime.datetime.now() >= deadline:
            stop_reason = f"reached --until {args.until}"
            break
        if fails_in_a_row >= MAX_FAILS_IN_A_ROW:
            stop_reason = f"the model failed {fails_in_a_row} times in a row"
            break
        loc = audit.LOCATION.search(text)
        where = loc.group(0) if loc else "?"
        print(f"\n--- Finding {k} of {len(items)} (#{n}, {datetime.datetime.now():%H:%M}): [{sev}] {where} {title[:80]}",
              file=sys.stderr)
        try:
            files = part_files(names_by_part[part - 1]) if 1 <= part <= len(names_by_part) else []
            code, shown, not_shown, cited = code_windows(repo, text, files)
        except (Exception, SystemExit) as e:  # noqa: BLE001 - never let one odd finding stop the night
            print(f"(could not read the cited code: {e})", file=sys.stderr)
            code, shown, not_shown, cited = "", {}, [], {}
        upstream = ""
        if code and (args.upstream or before):
            try:
                upstream = upstream_view(repo, args.upstream or old_commit, cited, before)
            except (Exception, SystemExit) as e:  # noqa: BLE001
                print(f"(upstream view failed, going on without it: {e})", file=sys.stderr)
        related, related_list = "", []
        if code and not args.no_related:
            try:
                related, related_list = related_code(repo, text, shown, cited)
            except (Exception, SystemExit) as e:  # noqa: BLE001
                print(f"(related-code lookup failed, going on without it: {e})", file=sys.stderr)
        if related_list:
            print(f"(related code: {', '.join(related_list)})", file=sys.stderr)
        follow_note = ""
        if not code:
            answer, verdict, sev2 = "No code location I could open, so it can't be checked.", "CAN'T TELL", "?"
        else:
            user = (f"The claim (from the first review, part {part}):\n{text}\n\nThe code it points at "
                    f"(the version that was reviewed):\n\n{code}")
            if not_shown:
                user += ("\n\nAlso cited by the claim but not shown here: " + ", ".join(not_shown[:8]) +
                         " (do not treat their absence as evidence either way).")
            if upstream and before:
                user += (f"\n\nBEFORE code ({before}, the version before this change), with what the change did marked:\n\n"
                         + upstream)
            elif upstream:
                user += (f"\n\nUPSTREAM code ({args.upstream}, the version this code was forked from), with the fork's "
                         "changes marked:\n\n" + upstream)
            if related:
                user += ("\n\nRELATED code from elsewhere in the repo, found by name search (definitions and other "
                         "uses of the names the claim mentions, definitions of functions called near the cited lines, "
                         "and callers of functions found there):\n\n" + related)
            failed = no_answer = False

            def ask(prompt):
                got, thinking, final = audit.ask_model(margs, system, prompt, args.think)
                if not got and final.get("done_reason") == "length" and thinking:
                    follow = (prompt + "\n\nYour analysis notes so far (the start may be cut off):\n<notes>\n"
                              + thinking[-audit.NOTES_CHARS:] + "\n</notes>\nDo not analyse further. Answer now in "
                              "the required shape.")
                    got, _, final = audit.ask_model(margs, system, follow, "off")
                return got

            try:
                answer = ask(user)
                if not has_verdict(answer):
                    print("(the answer had no VERDICT line; asking once more in a fresh conversation)", file=sys.stderr)
                    again = ask(user)
                    if has_verdict(again):
                        answer = again
                    else:
                        no_answer = True
                        answer = ("(no usable answer after two tries; the second reply follows)\n\n"
                                  + (again or answer or "(empty)"))
                fails_in_a_row = 0
            except (Exception, SystemExit) as e:  # noqa: BLE001 - Ollama errors, dropped connections, timeouts
                failed = True
                answer = f"(the model call failed: {type(e).__name__}: {e})"
                fails_in_a_row += 1
                print(answer, file=sys.stderr)
                if fails_in_a_row < MAX_FAILS_IN_A_ROW:
                    print(f"Waiting {RETRY_PAUSE} s before the next finding...", file=sys.stderr)
                    time.sleep(RETRY_PAUSE)
            if failed:
                verdict, sev2 = "NOT CHECKED", "?"
            elif no_answer:
                verdict, sev2 = "NO ANSWER", "?"
            else:
                verdict, sev2 = parse_verdict(answer)
                who = WHO_RE.findall((answer or "").split("</think>")[-1])
                if who:
                    who_by_n[n] = audit.short(re.sub(r"[*_`|]", "", who[-1]), 40)
                answer = answer or "(no answer)"
                if args.follow_up and verdict == "CAN'T TELL" and args.follow_up_rounds > 1:
                    answer, verdict, sev2, follow_note = follow_up_rounds(ask, user, answer, text, repo, shown,
                                                                          related_list, n, follow_ups,
                                                                          args.follow_up_rounds)
                elif args.follow_up and verdict == "CAN'T TELL":
                    answer, verdict, sev2, follow_note = follow_up(ask, user, answer, text, repo, shown,
                                                                   related_list, n, follow_ups)
                    who = WHO_RE.findall((answer or "").split("</think>")[-1])
                    if who:
                        who_by_n[n] = audit.short(re.sub(r"[*_`|]", "", who[-1]), 40)
        results.append((verdict, sev, sev2, where, title, part, n))
        notes = ""
        if related_list:
            notes += f"\n\n_Related code shown: {', '.join(related_list)}_"
        if not_shown:
            notes += f"\n\n_Cited but not shown: {', '.join(not_shown[:8])}_"
        notes += follow_note
        with open(args.out, "a", encoding="utf-8") as f:
            f.write(f"\n---\n\n## {n}. {verdict}: [{sev} -> {sev2}] `{where}` {title}\n\n"
                    f"<details><summary>The original claim (part {part})</summary>\n\n{text}\n\n</details>"
                    f"{notes}\n\n{answer}\n")

    order = {v: i for i, v in enumerate(VERDICTS)}
    results.sort(key=lambda r: (order.get(r[0], 9), audit.SEVERITIES.index(r[1]) if r[1] in audit.SEVERITIES else 9))
    counts = ", ".join(f"{sum(1 for r in results if r[0] == v)} {v.lower()}" for v in VERDICTS)
    with open(args.out, "a", encoding="utf-8") as f:
        if stop_reason:
            f.write(f"\n---\n\n**Stopped early ({stop_reason}).** Not checked (run again with --resume):\n\n")
            checked = {r[6] for r in results}
            for i, (sev, title, text, part) in items:
                if i not in checked:
                    loc = audit.LOCATION.search(text)
                    f.write(f"- {i}. [{sev}] `{loc.group(0) if loc else '?'}` {title} (part {part})\n")
        f.write(f"\n---\n\n## Summary: {len(results)} of {len(items)} checked: {counts}\n\n"
                "| # | Verdict | Severity (review -> check) | Who can trigger it | Where | What | Part |\n"
                "|---|---|---|---|---|---|---|\n")
        for v, s1, s2, where, title, part, n in results:
            f.write(f"| {n} | {v} | {s1} -> {s2} | {who_by_n.get(n, '?')} | `{where}` | {title.replace('|', '/')} | {part} |\n")
        if args.follow_up:
            changed = [f"#{n} -> {v}" for n, v in follow_ups if v in VERDICTS and v != "CAN'T TELL"]
            f.write(f"\n- Follow-up lookups{' (this session)' if done else ''}: {len(follow_ups)} CAN'T TELL "
                    f"answer(s); {len(changed)} changed: {', '.join(changed) or 'none'}.\n")
        f.write(f"\n- Finished {datetime.datetime.now():%Y-%m-%d %H:%M}.\n")
    if stop_reason:
        print(f"Stopped early: {stop_reason}.", file=sys.stderr)
    print(f"\nSaved: {audit.shown(args.out)}", file=sys.stderr)


if __name__ == "__main__":
    main()
