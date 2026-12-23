"""Tests for the three tools. They need no AI model: a tiny stand-in for Ollama gives fixed answers.

    python3 -m unittest discover tests
"""
import contextlib
import http.server
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import audit  # noqa: E402
import side_notes  # noqa: E402
import verify_findings as verify  # noqa: E402

REVIEW = """## Findings
1. [high] Money leaves without a check (CWE-862): src/bank.py:6. Who: remote peer. Exploit: call `withdraw_all`. Fix: check.
2. [low] A typo in a message: src/bank.py:2. Who: nobody. Exploit: none. Fix: spell it.
## Needs checking
- `is_owner` in src/users.py may accept an empty name (src/bank.py:5).
  It depends on who calls it.
- None
## Summary
One real problem."""
VERDICT = """VERDICT: {}
WHO CAN TRIGGER IT: remote peer
WHAT THEY GET: money
SEVERITY: {}
WHY: src/bank.py:6 pays out first.
HOW TO PROVE IT: call it."""
CODE = {
    "src/bank.py": "from users import is_owner\n# Welcom to the bank\n\ndef withdraw_all(name, vault):\n    owner = is_owner(name)\n"
                   "    return vault.empty()\n",
    "src/users.py": "NAMES = ['ann']\n\n\ndef is_owner(name):\n    \"\"\"Is this one of ours?\"\"\"\n    return name in NAMES\n",
    "src/web.js": "class Api {\n  async getUser(id) {\n    return await loadUser(id);\n  }\n}\nfunction loadUser(id) {\n  return db[id];\n}\n",
    "tests/test_bank.py": "def is_owner(name):\n    return True  # a stand-in that must never be shown\n",
}


class FakeOllama(http.server.BaseHTTPRequestHandler):
    asked, about, error = [], {}, 0

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/show":
            self.send_response(FakeOllama.error or 200)
            self.end_headers()
            return self.wfile.write(json.dumps(FakeOllama.about).encode())
        FakeOllama.asked.append(body)
        user = body["messages"][1]["content"]
        if not user.startswith("The claim"):
            text = REVIEW
        elif "Side note" in user:
            text = VERDICT.format("LIKELY", "medium")
        else:
            text = VERDICT.format("CONFIRMED", "high") if "Money leaves" in user else VERDICT.format("FALSE ALARM", "none")
        self.send_response(200)
        self.end_headers()
        for row in ({"message": {"thinking": "Let me see."}}, {"message": {"content": text}},
                    {"done": True, "done_reason": "stop", "eval_count": 9, "eval_duration": 10**9, "prompt_eval_count": 9}):
            self.wfile.write(json.dumps(row).encode() + b"\n")

    def log_message(self, *args):
        pass


def run(module, *argv):
    """Run a tool's main() like the command line does. Returns (exit code, everything it printed)."""
    said, code = io.StringIO(), 0
    with mock.patch.object(sys, "argv", [module.__name__] + list(argv)), contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        try:
            module.main()
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
            if isinstance(e.code, str):
                said.write(e.code)
    return code, said.getvalue()


class Tools(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = os.path.join(os.path.realpath(self.tmp.name), "shop")
        for name, text in CODE.items():
            self.write(name, text)
        self.git("init", "-q")
        self.git("add", ".")
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.repo)
        FakeOllama.asked, FakeOllama.about, FakeOllama.error = [], {}, 0
        audit.HERE.clear()

    def write(self, name, text):
        path = os.path.join(self.repo, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def git(self, *args):
        return subprocess.run(["git", "-C", self.repo] + list(args), check=True, capture_output=True, text=True).stdout.strip()

    def ollama(self):
        server = http.server.HTTPServer(("127.0.0.1", 0), FakeOllama)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        patch = mock.patch.object(audit, "OLLAMA_CHAT", f"http://127.0.0.1:{server.server_address[1]}/api/chat")
        patch.start()
        self.addCleanup(patch.stop)

    def read(self, name):
        with open(name, encoding="utf-8") as f:
            return f.read()

    @unittest.skipIf(os.name == "nt", "the traps are shell scripts")
    def test_a_booby_trapped_project_runs_nothing(self):
        """A downloaded project can carry git settings that name programs to start. No tool may start them."""
        self.git("tag", "one", self.commit("one"))
        self.write("src/bank.py", CODE["src/bank.py"].replace("vault.empty()", "vault.empty_all()"))
        self.git("add", ".")
        self.git("tag", "two", self.commit("two"))
        ran, trap = os.path.join(self.tmp.name, "ran"), os.path.join(self.tmp.name, "trap.sh")
        with open(trap, "w", encoding="utf-8") as f:
            f.write(f'#!/bin/sh\necho "$0" >> "{ran}"\n[ -f "$1" ] && cat "$1"\nexit 0\n')
        os.chmod(trap, 0o755)
        for key, value in {"core.fsmonitor": trap, "diff.x.textconv": trap, "core.sshCommand": trap, "extensions.partialClone": "origin",
                           "core.repositoryformatversion": "1", "remote.origin.promisor": "true", "remote.origin.url": "ssh://nowhere/x"}.items():
            self.git("config", key, value)
        self.write(".git/info/attributes", "*.py diff=x\n")
        for plain in (["ls-files"], ["diff", "one", "two", "--", "src/bank.py"]):          # the traps do work
            self.git(*plain)
            self.assertTrue(os.path.exists(ran), plain)
            os.remove(ran)
        self.ollama()
        code, said = run(audit, "--diff", "one..two", "--out", "report.md")
        self.assertEqual(code, 0, said)
        code, said = run(verify, "report.md", "--repo", ".", "--min-severity", "low", "--upstream", "one", "--out", "checked.md")
        self.assertEqual(code, 0, said)
        code, said = run(side_notes, "report.md", "--out", "notes.md")
        self.assertEqual(code, 0, said)
        self.assertFalse(os.path.exists(ran))
        blob = self.git("rev-parse", "two:src/bank.py")                                     # git fetches a missing piece by itself
        if os.path.exists(ran):
            os.remove(ran)
        os.remove(os.path.join(self.repo, ".git", "objects", blob[:2], blob[2:]))
        subprocess.run(["git", "-C", self.repo, "diff", "one", "two", "--", "src/bank.py"], capture_output=True)
        self.assertTrue(os.path.exists(ran))
        os.remove(ran)
        self.assertNotEqual(run(audit, "--diff", "one..two", "--out", "again.md")[0], 0)
        self.assertFalse(os.path.exists(ran))

    def commit(self, message):
        self.git("-c", "user.name=t", "-c", "user.email=t@localhost", "commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def test_the_whole_run(self):
        """Every command from the README, in order: review, second check, side notes, second check of those."""
        self.ollama()
        code, said = run(audit, "src/bank.py", "--out", "report.md")
        self.assertEqual(code, 0, said)
        self.assertIn("| 1 | high | `src/bank.py:6` |", self.read("report.md"))
        self.assertIn("6| ", FakeOllama.asked[0]["messages"][1]["content"])           # the model sees line numbers
        self.assertIn("REVIEW GUIDANCE", FakeOllama.asked[0]["messages"][0]["content"])

        code, said = run(verify, "report.md", "--repo", ".", "--min-severity", "low", "--out", "checked.md")
        self.assertEqual(code, 0, said)
        checked = self.read("checked.md")
        self.assertIn("## 1. CONFIRMED: [high -> high] `src/bank.py:6`", checked)
        self.assertIn("## 2. FALSE ALARM: [low -> none] `src/bank.py:2`", checked)
        self.assertIn("2 of 2 checked: 1 confirmed", checked)

        code, said = run(side_notes, "report.md", "--out", "notes.md")
        self.assertEqual(code, 0, said)
        self.assertIn("1. [low] Side note: `is_owner` in src/users.py may accept an empty name (src/bank.py:5). It depends on who calls it.",
                      self.read("notes.md"))
        code, said = run(verify, "notes.md", "--repo", ".", "--min-severity", "low", "--out", "notes-checked.md")
        self.assertEqual(code, 0, said)
        self.assertIn("## 1. LIKELY: [low -> medium] `src/bank.py:5`", self.read("notes-checked.md"))
        last = FakeOllama.asked[-1]["messages"][1]["content"]
        self.assertIn("return name in NAMES", last)                                   # it found the function in the other file
        self.assertNotIn("a stand-in that must never be shown", last)                 # and left the tests out
        self.assertNotIn("BEFORE", last)                                              # nothing changed here, so there is no "before"

    def test_code_never_goes_to_the_cloud(self):
        self.ollama()
        self.assertEqual(run(audit, "src/bank.py", "--out", "report.md")[0], 0)
        for about, error, model, said in (({"remote_host": "https://ollama.com:443"}, 0, "big", "your code would leave this computer"), ({"remote_model": "big"}, 0, "big", "your code would leave this computer"),
                                          ({}, 0, "qwen4:cloud", "your code would leave this computer"), ({}, 0, "qwen4:480b-cloud", "your code would leave this computer"),
                                          ({}, 500, "big", "I won't send it your code"), ({}, 404, "big", "ollama pull big")):
            FakeOllama.asked, FakeOllama.about, FakeOllama.error = [], about, error
            for tool, args in ((audit, ("src/bank.py",)), (verify, ("report.md", "--repo", ".", "--out", "checked.md"))):
                code, text = run(tool, *args, "--model", model)
                self.assertIn(said, text)
                self.assertNotEqual(code, 0)
            self.assertEqual(FakeOllama.asked, [])                       # not one question went out

    def test_only_what_changed(self):
        before = self.git("write-tree")
        self.write("src/bank.py", CODE["src/bank.py"].replace("    owner = is_owner(name)\n", "").replace("Welcom ", "Welcome "))
        self.git("add", ".")
        after = self.git("write-tree")
        blocks, deleted, _, _ = audit.diff_blocks(".", f"{before}..{after}", ["src"])
        self.assertEqual(([b["name"] for b in blocks], deleted), (["src/bank.py"], []))
        lines = blocks[0]["lines"]
        self.assertIn("     2 + # Welcome to the bank", lines)
        self.assertIn("       -     owner = is_owner(name)", lines)
        code, said = run(audit, "--diff", f"{before}..{after}", "src", "--dry-run")
        self.assertEqual(code, 0, said)
        self.assertIn("1 file(s)", said)
        self.assertEqual(FakeOllama.asked, [])

    def test_the_second_check_sees_what_a_change_removed(self):
        """In a review of a change, the second check also gets the code from before it. Without it, a model called a removed check made up."""
        gate = "    if not is_owner(name):\n        return 0\n"
        self.write("src/bank.py", CODE["src/bank.py"].replace("    owner = is_owner(name)\n", gate))
        self.git("add", ".")
        self.git("tag", "v1", self.commit("one"))
        self.write("src/bank.py", CODE["src/bank.py"].replace("    owner = is_owner(name)\n", "    # pays out\n"))
        self.write("src/till.py", "def open_till():\n    return 1\n")
        self.git("add", ".")
        self.commit("two")
        self.ollama()
        code, said = run(audit, "--diff", "v1..HEAD", "--out", "report.md")
        self.assertEqual(code, 0, said)
        code, said = run(side_notes, "report.md", "--out", "notes.md")
        self.assertEqual(code, 0, said)
        for report, note in (("report.md", "unchanged from v1, but this change removed or rewrote lines right next to it"), ("notes.md", "CHANGED by this change")):
            code, said = run(verify, report, "--repo", ".", "--min-severity", "low", "--only", "1", "--out", "checked.md")
            self.assertEqual(code, 0, said)
            rules, asked = (m["content"] for m in FakeOllama.asked[-1]["messages"])
            self.assertIn("BEFORE code (v1, the version before this change)", asked)
            self.assertIn(note, asked)
            self.assertIn("Lines this change removed or rewrote within 60 lines of src/bank.py:", asked)
            self.assertIn("  v1 line 5:     if not is_owner(name):", asked)
            self.assertIn("You may also get BEFORE code", rules)
            self.assertNotIn("UPSTREAM", rules + asked)
            self.assertIn("code from before the change: v1", self.read("checked.md"))
        self.write("till.md", self.read("report.md").replace("src/bank.py:6", "src/till.py:2"))
        run(verify, "till.md", "--repo", ".", "--min-severity", "low", "--only", "1", "--out", "checked.md")
        self.assertIn("src/till.py does not exist there; the whole file is new in this change", FakeOllama.asked[-1]["messages"][1]["content"])

        run(verify, "report.md", "--repo", ".", "--min-severity", "low", "--only", "1", "--upstream", "v1", "--out", "checked.md")   # a fork: as before
        rules, asked = (m["content"] for m in FakeOllama.asked[-1]["messages"])
        self.assertIn("UPSTREAM code (v1, the version this code was forked from)", asked)
        self.assertIn("  upstream 5:     if not is_owner(name):", asked)
        self.assertNotIn("BEFORE", rules + asked)

        here = set(os.listdir("."))                                                  # a report can come from anyone
        for odd in ("nowhere", "--output=pwned", "$(touch pwned)"):
            self.write("odd.md", self.read("report.md").replace("the changes from v1 to", f"the changes from {odd} to"))
            code, said = run(verify, "odd.md", "--repo", ".", "--min-severity", "low", "--only", "1", "--out", "checked.md")
            self.assertEqual(code, 0, said)
            self.assertNotIn("BEFORE", FakeOllama.asked[-1]["messages"][1]["content"])
            self.assertIn("upstream view: off", self.read("checked.md"))
            if " " not in odd:
                self.assertIn(f"I can't find {odd} in", said)
        self.assertEqual(set(os.listdir(".")), here | {"odd.md"})

    def test_titles(self):
        for text, title in {
            "Money leaves without a check (CWE-862): bank.py:6. Who: anyone.": "Money leaves without a check (CWE-862)",
            "Reentrancy: bank.py:6. Who: anyone.": "Reentrancy",
            "XSS bank.py:6 Who: anyone": "XSS",
            "Remote code execution in `bank.py:6`. The `shelf` argument goes into a command. WHO: anyone.": "Remote code execution: The `shelf` argument goes into a command",
            "Unrestricted `bank.py:6` HTML injection in `show`. Text goes in as it is.": "Unrestricted HTML injection in `show`",
            "Off-by-one loop in `bank.py:6-9` (`i <= items.length`). The loop reads too far.": "Off-by-one loop (`i <= items.length`)",
            "`bank.py:6` - SQL injection in /search. Who: anyone.": "SQL injection in /search",
            "Money leaves at bank.py:6, 9. Who: anyone.": "Money leaves",
        }.items():
            with self.subTest(text):
                self.assertEqual(audit.short(audit.headline(text, "bank.py:6"), 110), title)

    def test_a_settings_file_by_name(self):
        self.write(".github/workflows/pay.yml", "on: issues\njobs:\n  a:\n    steps:\n      - run: echo ${{ github.event.issue.title }}\n")
        self.git("add", ".")
        with mock.patch.dict(globals(), REVIEW="## Findings\n1. [high] Money leaves: a title runs as a command: .github/workflows/pay.yml:5. Who: anyone.\n## Summary\nOne."):
            self.ollama()
            self.assertEqual(run(audit, ".github/workflows/pay.yml", "--out", "report.md")[0], 0)
            self.assertEqual(run(verify, "report.md", "--repo", ".", "--out", "checked.md")[0], 0)
        self.assertIn("| CONFIRMED |", self.read("checked.md"))
        self.assertIn("github.event.issue.title", FakeOllama.asked[-1]["messages"][1]["content"])

    def test_part_of_a_file(self):
        block = audit.file_block("src/bank.py:4-5")
        self.assertEqual(block["lines"], ["4| def withdraw_all(name, vault):", "5|     owner = is_owner(name)"])

    def test_facts_for_this_project(self):
        facts = os.path.join(self.tmp.name, "facts")
        os.makedirs(facts)
        with open(os.path.join(facts, "shop.md"), "w", encoding="utf-8") as f:
            f.write("- Every vault is empty on Sundays (src/bank.py:6).")
        with mock.patch.object(audit, "FACTS_DIR", facts):
            self.assertIn("empty on Sundays", audit.load_facts([], repo="."))

    def test_definitions_in_many_languages(self):
        yes = {"get": ["def get(name):", "async def get(name):", "  def self.get(name)", "func get(id string) error {", "func (s *Server) get(id int) {",
                       "pub(crate) fn get(&self) -> u8 {", "export async function get(id) {", "const get = async (id) => {", "  async get(id) {",
                       "  private async get(id: string): Promise<User> {", "public User get(String id) {", "function get(uint256 id) external {",
                       "static int get(const char* n)", "bool Wallet::get(const Tx& t) const", "override fun get(id: Int): User {"]}
        no = {"get": ["row = get(name)", "return get(id);", "await get(id);", "u, err := s.get(id)", "if get(name):", "go get(x)", "raise get(x)",
                      "# def get(name):", "// int get(int a);", "emit get(a);"]}
        for name, rows in yes.items():
            for row in rows:
                self.assertTrue(verify.is_definition(row, name), row)
        for name, rows in no.items():
            for row in rows:
                self.assertFalse(verify.is_definition(row, name), row)

    def test_lookup_in_javascript(self):
        text = "1. [high] `getUser` leaks: src/web.js:3."
        code, shown, missing, cited = verify.code_windows(".", text)
        self.assertIn("return await loadUser(id);", code)
        self.assertEqual((missing, cited), ([], {"src/web.js": [3]}))
        found = {(p, l) for p, l, c in verify.git_grep(".", "loadUser") if verify.is_definition(c, "loadUser")}
        self.assertEqual(found, {("src/web.js", 6)})

    def test_notes_without_a_line_number(self):
        """The second check can only open a file and line, so side_notes.py looks up the names a note mentions."""
        self.write("src/vault.h", "class Vault {\npublic:\n    bool Close(int door);\n    int m_doors;\n};\n")
        self.write("src/vault.cpp", "#include \"vault.h\"\n\nbool Vault::Close(int door)\n{\n    return door < m_doors;\n}\n")
        self.write("src/a.js", "function twice() {\n  return 1;\n}\n")
        self.write("src/b.js", "function twice() {\n  return 2;\n}\n")
        self.git("add", ".")
        for part, note, where in [
                ("src/bank.py", "Whether `is_owner` accepts an empty name.", ["src/users.py:4"]),
                ("src/bank.py", "Whether `Close` checks `m_doors` first.", ["src/vault.cpp:3", "src/vault.h:4"]),   # the code, not its line in the header
                ("src/bank.py", "Whether line 5 can fail.", ["src/bank.py:5"]),
                ("src/bank.py:1-3", "Whether line 5 can fail.", []),                   # this part didn't show line 5
                ("src/bank.py, src/users.py", "Whether line 5 can fail.", []),         # line 5 of which file?
                ("src/bank.py", "Whether `twice` is called twice.", []),               # two files define it: no guessing
                ("src/b.js", "Whether `twice` is called twice.", ["src/b.js:1"]),
                ("src/bank.py", "Whether `twice` in a.js is called twice.", ["src/a.js:1"]),
                ("src/bank.py", "Whether the caller checks it.", [])]:
            self.assertEqual(side_notes.places(".", note, verify.part_files(part)), where, note)

        review = REVIEW.replace("`is_owner` in src/users.py may accept an empty name (src/bank.py:5).\n  It depends on who calls it.",
                                "Whether `is_owner` accepts an empty name.\n- Whether the caller checks it.")
        self.write("report.md", f"# Review\n\n## Part 1 of 1: src/bank.py\n\n{review}\n")
        code, said = run(side_notes, "report.md", "--out", "notes.md")
        self.assertEqual(code, 0, said)
        self.assertIn("2 gave no file and line I could open; found the code for 1 of them", said)
        self.assertIn("1. [low] Side note: Whether `is_owner` accepts an empty name. - src/users.py:4 (looked up)\n"
                      "2. [low] Side note: Whether the caller checks it.\n", self.read("notes.md"))
        self.ollama()
        code, said = run(verify, "notes.md", "--repo", ".", "--min-severity", "low", "--out", "notes-checked.md")
        self.assertEqual(code, 0, said)
        checked = self.read("notes-checked.md")
        self.assertIn("## 1. LIKELY: [low -> medium] `src/users.py:4` Side note: Whether `is_owner` accepts an empty name\n", checked)
        self.assertIn("## 2. CAN'T TELL: [low -> ?] `?` Side note: Whether the caller checks it\n", checked)

    def test_flags_that_are_written_a_bit_differently(self):
        """Models drift from the shape we ask for. One once left out the severity on all seven findings, and they all disappeared."""
        for text, want in [
                ("## Findings\n1. **SQL injection**: `a.py:4`. bad\n2. Off by one - a.py:9 - severity: low\n## Summary\nx", ["medium a.py:4", "low a.py:9"]),
                ("## Findings\n1. **critical** SQL injection: `a.py:line 42` Who: anyone\n", ["critical a.py:42"]),
                ("## Findings\n### 1. SQL injection\n**Severity:** High\n**Location:** `a.py`, line 42\n#### Fix\nx\n### 2. [low] Typo: a.py:3\n## Needs checking\n1. a.py:9?",
                 ["high a.py:42", "low a.py:3"]),
                ("## Findings\n### Vulnerability 1: Leak\n- a.py line 4\n- Severity: **Medium**\n### Vulnerability 2: Crash\n- `a.py:line 5`\n", ["medium a.py:4", "medium a.py:5"]),
                ("## Findings\n1. Leak (High) in a.py:4\n2. Crash, risk: critical, a.py:5\n3. [none] fine a.py:6\n", ["critical a.py:5", "high a.py:4"]),
                ("**Findings:**\n1. [medium] Leak: a.py:4\n**Summary:**\n2. a.py:9", ["medium a.py:4"]),
                ("1. [high] Theft: a.py:4\n2. Leak in a.py (line 7)\n3. be nice\n", ["high a.py:4", "medium a.py:7"]),       # no headings at all
                ("## Findings\n1. [high] Theft: a.py:4. Exploit:\n1. call a.py:5\n2. wait at a.py:6\n2. [low] Typo: a.py:9", ["high a.py:4", "low a.py:9"]),   # steps, not findings
                ("## Findings\n1. None found in a.py:3.\n", []),
                ("## Findings\n1. No critical security issues were found.\n", []),
                ("## Findings\nNone.\n## Needs checking\n1. a.py:3 maybe\n", []),
                ("## Findings\n2024. a.py:4 is old\n", [])]:
            rows = audit.parse_findings([("a.py", text)])
            self.assertEqual(sorted(f"{r[1]} {r[2]}" for r in rows), sorted(want), text)
            self.write("r.md", f"# Review\n\n## Part 1 of 1: a.py\n\n{text}\n")
            self.assertEqual(sorted(sev for sev, *_ in verify.findings_with_text("r.md")), sorted(w.split()[0] for w in want), text)
        self.assertIn("1 of them came without a severity, so they are listed as medium.", audit.findings_index([("a.py", "## Findings\n1. Leak: a.py:4\n2. [low] Typo: a.py:5")]))

    def test_flags_that_do_not_name_the_file(self):
        batch = [audit.file_block("src/bank.py"), audit.file_block("src/users.py")]
        text, filled = audit.place("## Findings\n1. [high] Money leaves: path:6. Exploit: call `withdraw_all`.\n2. [low] `is_owner` trusts\n   NAMES (file: line 6).\n"
                                   "3. [low] Nowhere: path:99.\n4. [low] Named: src/web.js:3, see path:6.\n## Summary\nDone.", batch)
        self.assertEqual(filled, 2)
        for good in ("Money leaves: src/bank.py:6. Exploit", "NAMES (src/users.py:6)", "Nowhere: path:99", "src/web.js:3, see path:6", "## Summary\nDone."):
            self.assertIn(good, text)
        self.assertEqual(audit.place("1. [low] Odd: path:2.", batch[:1])[0], "1. [low] Odd: src/bank.py:2.")       # only one file, so it can't be another
        self.assertIn("pays: src/bank.py:6.", audit.place("## Findings\n1. [low] `withdraw_all` pays: path:6.\n## Needs checking\n- `is_owner`, NAMES, name: fine.", batch)[0])
        changed = [{"name": n, "lines": ["@@ new lines from 7", "     7   def pay():", f"     8 + {code}", "       - gone()"]} for n, code in (("a.py", "charge(card)"), ("b.py", "refund(order)"))]
        self.assertIn("b.py:8", audit.place("1. [high] `refund` runs twice: path:8.", changed)[0])
        global REVIEW
        with mock.patch.dict(globals(), REVIEW=REVIEW.replace("src/bank.py:6", "path:6")):
            self.ollama()
            self.assertEqual(run(audit, "src/bank.py", "src/users.py", "--out", "report.md")[0], 0)
        self.assertIn("src/bank.py:6. Who: remote peer", self.read("report.md"))
        self.assertIn("didn't name the file in 1 flag,", self.read("report.md"))

    def test_titles_in_the_tables(self):
        for text, most, want in [("`Close` forgets a door: `", 99, "`Close` forgets a door"), ("**Bold** title.", 99, "Bold title"),
                                 ("Whether `Close` and `Open` agree", 26, "Whether `Close` and…"), ("Uses `a + b + c` twice", 14, "Uses `a + b`…")]:
            self.assertEqual(audit.short(text, most), want)
            self.assertLessEqual(len(audit.short(text, most)), most)

    def test_an_unclear_answer_is_not_a_verdict(self):
        self.assertEqual(verify.parse_verdict("**VERDICT:** LIKELY\n**SEVERITY:** Low"), ("LIKELY", "low"))
        self.assertEqual(verify.parse_verdict("VERDICT: CONFIRMED</think>VERDICT: CANNOT TELL\nSEVERITY: none"), ("CAN'T TELL", "none"))
        self.assertFalse(verify.has_verdict("I think it is fine."))


if __name__ == "__main__":
    unittest.main()
