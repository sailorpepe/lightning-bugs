#!/usr/bin/env python3
"""side_notes.py: turn a review report's "Needs checking" side notes into a report the second check can read.

The first review (audit.py) puts a problem that depends on code it could not see under "Needs checking", and nothing
else reads that section. In our tests the best bugs sat there. This copies each part's side notes into that part's
Findings as low items, so verify_findings.py checks them like findings. Parts keep their numbers and names, so
"part 50" means the same code in both reports.

  python3 side_notes.py report.md --out notes.md [--repo .] [--with-findings 24,25,50] [--parts 24,25,50]

The second check needs a file and line to open. For a note that gives none, this looks up the names it mentions in the
project (--repo, the current folder by default) and adds where they are defined, marked "looked up".

--with-findings N,N  also keep those parts' own findings (with their own severities) ahead of their side notes.
--parts N,N          only those parts get items (the other parts stay, empty, so the numbering does not change).
Then:  python3 verify_findings.py notes.md --repo . --min-severity low --out notes-checked.md
"""
import argparse
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit  # noqa: E402
import verify_findings as verify  # noqa: E402

PART = re.compile(r"^## Part (\d+) of (\d+): (.*)$")
BULLET = re.compile(r"^\s*[-*]\s+(.*)$")
MAX_PLACES = 3       # places added to a note that gives no file and line
LINE = re.compile(r"\blines? (\d+)", re.I)
_LINES = {}
EMPTY = re.compile(r"^(none|nothing|n/?a|no(ne)? (further|other|open) (items|questions|points)?)\.?$", re.I)


def heading(line):
    m = re.match(r"^\s*#{1,6}\s+(.*?)\s*#*\s*$", line) or re.match(r"^\s*\*\*([^*]+)\*\*:?\s*$", line)
    return m.group(1).strip().rstrip(":").lower() if m else None


def sections(text):
    """{heading: [lines]} for one part's model text (headings lower-cased, first one wins)."""
    out, cur = {}, None
    for line in text.replace("</think>", "\n").splitlines():
        h = heading(line)
        if h is not None:
            cur = h
            out.setdefault(cur, [])
        elif cur is not None:
            out[cur].append(line)
    return out


def side_notes(lines):
    """The bullets of a Needs-checking section, each with its continuation lines joined."""
    notes, cur = [], None
    for line in lines:
        m = BULLET.match(line)
        if m:
            if cur:
                notes.append(cur)
            cur = m.group(1).strip()
        elif cur is not None and line.strip():
            cur += " " + line.strip()
        elif cur is not None and not line.strip():
            notes.append(cur)
            cur = None
    if cur:
        notes.append(cur)
    return [n for n in notes if not EMPTY.match(n.strip(" *_`"))]


def findings(lines):
    """The numbered items of a Findings section, each with its continuation lines, numbers stripped."""
    items, cur = [], None
    for line in lines:
        m = re.match(r"^\s*\d+\.\s+(.*)$", line)
        if m:
            if cur:
                items.append(cur)
            cur = m.group(1).strip()
        elif cur is not None and line.strip():
            cur += " " + line.strip()
    if cur:
        items.append(cur)
    return items


def has_body(repo, path, line):
    """Is this the code itself, not just its name in a header or a plain variable?"""
    if (repo, path) not in _LINES:
        _LINES[repo, path] = audit.read_text(os.path.join(repo, path), "replace").splitlines()
    rows = _LINES[repo, path][line - 1:line + 5]
    return "{" in " ".join(rows).split(";")[0] or bool(verify.NAMED_DEF.match(rows[0]) and ";" not in rows[0])


def places(repo, note, files):
    """Where a note without a file and line points: ['src/a.cpp:62', ...].

    First the lines it mentions ("line 72"), when this part showed one file only. Then the names it mentions, when it is
    clear which code they mean: defined in the files this part showed, in a file the note mentions, or in one file of
    the whole project. Functions go before variables, because the answer is usually in one."""
    own, found = {path for path, _, _ in files}, []
    if len(own) == 1:
        found += [(False, -1, f"{p}:{n}") for n in map(int, LINE.findall(note)) for p, a, b in files if a <= n <= b
                  and os.path.isfile(os.path.join(repo, p)) and n <= verify.file_length(repo, p)]
    for order, name in enumerate(verify.claim_names(note)):
        if name in verify.COMMON_CALLS:
            continue
        defs = [(p, n, has_body(repo, p, n)) for p, n, code in verify.git_grep(repo, name) if verify.is_definition(code, name)]
        defs = [d for d in defs if d[2]] or defs
        defs = [d for d in defs if d[0] in own] or [d for d in defs if os.path.basename(d[0]) in note] or defs
        if len({d[0] for d in defs}) == 1 and (defs[0][2] or len(defs) == 1):
            found.append((not defs[0][2], order, f"{defs[0][0]}:{defs[0][1]}"))
    return list(dict.fromkeys(place for _, _, place in sorted(found, key=lambda f: f[:2])))[:MAX_PLACES]


def numbers(spec):
    try:
        return {int(x) for x in (spec or "").split(",") if x.strip()}
    except ValueError:
        sys.exit(f"part numbers look like 24,25,50 (got {spec!r})")


def main():
    ap = argparse.ArgumentParser(description="Turn a report's side notes into findings the second check can read.")
    ap.add_argument("report", help="a report written by audit.py")
    ap.add_argument("--out", required=True, help="where to write the side-notes report")
    ap.add_argument("--repo", default=".", help="the project the report is about (default: the current folder)")
    ap.add_argument("--with-findings", default="", metavar="N,N", help="parts whose own findings are kept too")
    ap.add_argument("--parts", default="", metavar="N,N", help="only these parts get items (default: all)")
    args = ap.parse_args()
    keep_findings, only = numbers(args.with_findings), numbers(args.parts)

    text = audit.read_text(args.report).split("\n## Findings index", 1)[0]
    head, *chunks = re.split(r"\n(?=## Part \d+ of \d+: )", text)
    out = [f"# Side notes as findings, from {os.path.basename(args.report)} (side_notes.py)", "",
           f"- Source: {audit.shown(os.path.abspath(args.report))}",
           *re.findall(r"^- Reviewed: the changes from .*$", head, re.M)[:1],
           "- Each \"Needs checking\" bullet of the first review is listed as a [low] finding so verify_findings.py "
           "checks it; severities are the second check's to set." +
           (f" Parts {', '.join(map(str, sorted(keep_findings)))} also keep their own findings." if keep_findings else ""),
           "- Reminder: these are leads to check, not verdicts.", "", "---", ""]
    repo = os.path.expanduser(args.repo)
    total = notes_total = without = located = 0
    for chunk in chunks:
        first, _, body = chunk.partition("\n")
        m = PART.match(first)
        if not m:
            continue
        n = int(m.group(1))
        sec = sections(body)
        nc = next((v for k, v in sec.items() if k.startswith("needs checking")), [])
        fi = next((v for k, v in sec.items() if k.startswith("finding")), [])
        items = []
        if (not only or n in only):
            if n in keep_findings:
                items += [f for f in findings(fi) if re.match(r"\**\s*\[?(critical|high|medium|low)\]?", f, re.I)]
            notes = side_notes(nc)
            notes_total += len(notes)
            files = verify.part_files(m.group(3))
            for note in notes:
                if not verify.code_windows(repo, note, files)[0]:
                    without += 1
                    where = places(repo, note, files)
                    if where:
                        located += 1
                        note += f" - {', '.join(where)} (looked up)"
                items.append(f"[low] Side note: {note}")
        total += len(items)
        out += [first, "", "## Findings"]
        out += [f"{i}. {t}" for i, t in enumerate(items, 1)] or ["None."]
        out += ["", "---", ""]
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print(f"{notes_total} side note(s) from {len(chunks)} part(s), {total} item(s) in all -> {audit.shown(os.path.abspath(args.out))}",
          file=sys.stderr)
    if without:
        print(f"{without} gave no file and line I could open; found the code for {located} of them by the names they mention."
              + ("" if verify.repo_files(repo) else " (This only works in a git repo: run it in your project's folder, or give --repo.)"),
              file=sys.stderr)


if __name__ == "__main__":
    main()
