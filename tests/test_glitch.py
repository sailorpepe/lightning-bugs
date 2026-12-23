"""Tests for glitch.py and the practice test. They need no AI model: a tiny stand-in for Ollama gives fixed answers.

    python3 -m unittest discover tests
"""
import hashlib
import http.server
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, "practice", "key.json"), encoding="utf-8") as f:
    KEY = json.load(f)
WORDS = {"a password in the code": "Hard-coded password", "SQL injection": "SQL injection", "path traversal": "Path traversal", "command injection": "Shell command injection",
         "unsafe loading": "Unsafe pickle", "one step too far": "Off-by-one", "a missing await": "Missing await", "a review that can run code": "XSS",
         "paying before writing it down": "Reentrancy", "a door without a lock": "Anyone can become the owner"}


def answer(pieces):
    rows = [f"{i}. [high] {WORDS.get(k['name'], 'Looks wrong')}: {k['file']}:{k['to']}. Who: anyone. Exploit: x. Fix: y." for i, k in enumerate(pieces, 1)]
    return "## Findings\n" + ("\n".join(rows) or "No issues found in the code shown.") + "\n## Needs checking\n- None\n## Summary\nDone."


GOOD = answer([k for k in KEY if k["kind"] == "bug"])
REVIEW = """## Findings
1. [high] Money leaves without a check (CWE-862): bank.py:6. Who: remote peer. Exploit: call `withdraw_all`. Fix: check.
2. [low] A typo in a message: bank.py:2. Who: nobody. Exploit: none. Fix: spell it.
## Needs checking
- `is_owner` may accept an empty name (bank.py:5).
## Summary
One real problem."""
BANK = "from users import is_owner\n# Welcom to the bank\n\ndef withdraw_all(name, vault):\n    owner = is_owner(name)\n    return vault.empty()\n"
USERS = "NAMES = ['ann']\n\n\ndef is_owner(name):\n    return name in NAMES\n"
THINKS = {"capabilities": ["completion", "thinking"], "model_info": {"q.context_length": 262144}}


class FakeOllama(http.server.BaseHTTPRequestHandler):
    models, about, review, practice, asked, cloud = [], THINKS, REVIEW, GOOD, [], ()

    def reply(self, *rows):
        self.send_response(200)
        self.end_headers()
        for r in rows:
            self.wfile.write(json.dumps(r).encode() + b"\n")

    def do_GET(self):
        self.reply({"models": [{"name": n, "size": s} for n, s in FakeOllama.models]
                    + [{"name": n, "size": 380, "remote_host": "https://ollama.com:443", "remote_model": n} for n in FakeOllama.cloud]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/show":
            return self.reply(FakeOllama.about)
        FakeOllama.asked.append(body)
        user = body["messages"][1]["content"]
        if "The claim (from the first review" in user:
            said = "CONFIRMED" if "Money leaves" in user else "CAN'T TELL" if "empty name" in user else "FALSE ALARM"
            text = f"VERDICT: {said}\nWHO CAN TRIGGER IT: anyone\nWHAT THEY GET: money\nSEVERITY: high\nWHY: it does.\nHOW TO PROVE IT: call it."
        else:
            text = FakeOllama.practice if "shop.py" in user else FakeOllama.review
        self.reply({"message": {"content": text}}, {"done": True, "done_reason": "stop", "eval_count": 9, "eval_duration": 10**9, "prompt_eval_count": 5})

    def log_message(self, *args):
        pass


class Glitch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.tmp = os.path.realpath(tempfile.mkdtemp())
        cls.master = os.path.join(cls.tmp, "master")
        for name in ("tools", "practice"):
            shutil.copytree(os.path.join(ROOT, name), os.path.join(cls.master, name), ignore=shutil.ignore_patterns("reports", "__pycache__"))
        shutil.copy(os.path.join(ROOT, "glitch.py"), cls.master)
        for name in ("glitch.py", os.path.join("tools", "audit.py")):       # talk to the stand-in instead of Ollama
            path = os.path.join(cls.master, name)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            with open(path, "w", encoding="utf-8") as f:
                f.write(text.replace("127.0.0.1:11434", f"127.0.0.1:{cls.server.server_address[1]}"))

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.tmp)

    def setUp(self):
        self.home = tempfile.mkdtemp(dir=self.tmp, prefix="someone's folder ")
        self.kit = os.path.join(self.home, "lightning-bugs")
        shutil.copytree(self.master, self.kit)
        FakeOllama.models, FakeOllama.about = [("qwen4:latest", 35 * 10**9)], THINKS
        FakeOllama.review, FakeOllama.practice, FakeOllama.asked, FakeOllama.cloud = REVIEW, GOOD, [], ()

    def glitch(self, *args):
        r = subprocess.run([sys.executable, "-B", os.path.join(self.kit, "glitch.py"), "--memory", "64", *args], capture_output=True, text=True,
                           cwd=self.home, env={**os.environ, "TMPDIR": self.home})
        return r.returncode, r.stdout, r.stderr

    def good(self, *args):
        code, out, err = self.glitch(*args)
        self.assertEqual(code, 0, err)
        return out

    def bad(self, text, *args):
        code, _, err = self.glitch(*args)
        self.assertNotEqual(code, 0)
        self.assertIn(text, err)

    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def project(self, name, git=True):
        p = os.path.join(self.home, name)
        self.write(os.path.join(p, "bank.py"), BANK)
        self.write(os.path.join(p, "users.py"), USERS)
        if git:
            self.git(p, "init", "-q")
            self.commit(p, "one")
        return p

    def git(self, p, *args):
        return subprocess.run(["git", "-C", p, *args], check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, p, name):
        self.git(p, "add", ".")
        self.git(p, "-c", "user.name=t", "-c", "user.email=t@localhost", "commit", "-qm", name)
        self.git(p, "tag", name)

    def stamp(self, p):
        found = {}
        for here, _, names in os.walk(p):
            for n in names:
                with open(os.path.join(here, n), "rb") as f:
                    found[os.path.join(here, n)] = hashlib.sha256(f.read()).hexdigest()
        return found

    def summary(self):
        reports = os.path.join(self.kit, "reports")
        (one,) = [d for d in os.listdir(reports) if os.path.isdir(os.path.join(reports, d))]
        return self.read(os.path.join(reports, one, "SUMMARY.md"))

    def module(self):
        spec = importlib.util.spec_from_file_location("glitch", os.path.join(self.kit, "glitch.py"))
        g = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(g)
        return g

    def asked(self, n=0):
        return FakeOllama.asked[n]["messages"][1]["content"]

    # ---------- the practice test ----------

    def test_the_answer_key_fits_the_files(self):
        folder = os.path.join(self.kit, "practice")
        before = {n: self.read(os.path.join(folder, n)) for n in ("key.json", "ANSWER_KEY.md")}
        subprocess.run([sys.executable, "-B", os.path.join(folder, "make_key.py")], check=True, capture_output=True)
        for n, text in before.items():
            self.assertEqual(self.read(os.path.join(folder, n)), text, "run practice/make_key.py")
        self.assertEqual([sum(k["kind"] == kind for k in KEY) for kind in ("bug", "fine")], [10, 10])

    def test_a_good_model(self):
        out = self.good("--practice")
        self.assertIn("Bugs found: 10 of 10\n", out)
        self.assertIn("Good code blamed: 0 of 10\n", out)
        self.assertIn("This one can hunt.", out)
        self.assertIn("qwen4:latest | 10 of 10 bugs found | 0 of 10 good pieces blamed | ", out)
        score = json.loads(self.read(os.path.join(self.kit, "reports", "practice.json")))["qwen4:latest"]
        self.assertEqual((score["found"], score["blamed"], score["level"]), (10, 0, "ready"))
        self.assertEqual(len(FakeOllama.asked), 1)
        sent = json.dumps(FakeOllama.asked)
        for k in KEY:                                                       # the model never sees the answers
            self.assertNotIn(json.dumps(k["why"])[1:-1], sent)

    def test_a_noisy_model_and_a_blind_one(self):
        FakeOllama.practice = answer(KEY)
        out = self.good("--practice")
        self.assertIn("Good code blamed: 10 of 10 (a password from outside the code, ", out)
        self.assertIn("isn't good enough", out)
        FakeOllama.practice = answer([k for k in KEY if k["kind"] == "bug"][:5])
        out = self.good("--practice")
        self.assertIn("Bugs found: 5 of 10 (missed: one step too far, ", out)
        self.assertIn("isn't good enough", out)

    def test_the_password_counts_where_it_is_used_too(self):
        FakeOllama.practice = "## Findings\n1. [high] Hard-coded password: shop.py:21. Who: x. Exploit: x. Fix: x.\n2. [low] Odd name: shop.py:39. Who: x. Exploit: x. Fix: x.\n## Needs checking\n- None\n"
        self.assertIn("Bugs found: 1 of 10", self.good("--practice"))       # and a flag about something else isn't the bug

    # ---------- looking for bugs ----------

    def test_a_git_project(self):
        p = self.project("shop")
        before = self.stamp(p)
        out = self.good(p)
        self.assertIn("Bugs found: 10 of 10", out)                          # a new model gets tested first
        self.assertIn("3 flags and side notes: 1 still standing, 1 unclear, 1 thrown out", out)
        s = self.summary()
        self.assertIn("- **CONFIRMED** [high] `bank.py:6` Money leaves without a check (CWE-862) (who can trigger it: anyone)", s)
        self.assertLess(s.index("Money leaves"), s.index("empty name"))
        self.assertLess(s.index("empty name"), s.index("A typo"))
        self.assertIn("found 10 of 10 bugs and blamed 0 of 10 good pieces", s)
        self.assertEqual(before, self.stamp(p))                             # it only reads
        second = next(b["messages"][1]["content"] for b in FakeOllama.asked if "Money leaves" in b["messages"][1]["content"])
        self.assertIn("def is_owner(name)", second)                         # the second look gets related code
        self.assertNotIn("Bugs found", self.good(p, "--fast"))              # and is only tested once

    def test_a_folder_without_git(self):
        p = self.project("my cöde (v2) $(touch x)", git=False)
        self.write(os.path.join(p, "node_modules", "x.js"), "junk()\n")
        before = self.stamp(p)
        self.assertIn("1 still standing", self.good(p))
        self.assertEqual(before, self.stamp(p))
        self.assertNotIn("junk()", json.dumps(FakeOllama.asked))
        self.assertEqual([n for n in os.listdir(self.home) if n.startswith("glitch_") or n == "x"], [])

    def test_new_files_git_does_not_know_yet(self):
        p = self.project("shop")
        self.write(os.path.join(p, "new.py"), BANK.replace("withdraw_all", "withdraw_more"))
        self.write(os.path.join(p, "[id]", "page.py"), "def page():\n    return withdraw_more\n")
        self.write(os.path.join(p, "made", "junk.py"), "junk()\n")
        self.write(os.path.join(p, ".gitignore"), "made/\n")
        before = self.stamp(p)
        self.good(p)
        self.assertIn("def withdraw_more", self.asked(1))                   # read, although it was never added to git
        self.assertIn("def page()", self.asked(1))
        self.assertNotIn("junk()", json.dumps(FakeOllama.asked))            # the project says not to look there
        self.assertEqual(before, self.stamp(p))
        FakeOllama.asked = []
        self.good(os.path.join(p, "[id]"), "--fast")
        self.assertIn("def page()", self.asked())
        self.assertNotIn("def withdraw_more", self.asked())
        FakeOllama.asked = []
        self.good(os.path.join(p, "made"), "--fast")                        # unless you point at it yourself
        self.assertIn("junk()", self.asked())
        self.assertEqual([n for n in os.listdir(self.home) if n.startswith("glitch_")], [])
        self.assertEqual(before, self.stamp(p))

    def test_a_first_project_with_nothing_saved_in_git(self):
        p = self.project("first", git=False)
        self.git(p, "init", "-q")                                           # git init, and nothing added yet
        self.assertIn("1 still standing", self.good(p))
        second = next(b["messages"][1]["content"] for b in FakeOllama.asked if "Money leaves" in b["messages"][1]["content"])
        self.assertIn("def is_owner(name)", second)                         # the second look finds related code in new files too

    def test_a_website_in_one_page(self):
        p = os.path.join(self.home, "my site")
        self.write(os.path.join(p, "index.html"), "<h1>Hi</h1>\n<p id=x></p>\n<script>\nconst who = location.hash.slice(1);\nx.innerHTML = who;\n</script>\n")
        self.write(os.path.join(p, "style.css"), "h1 { color: red }\n")
        FakeOllama.review = "## Findings\n1. [high] Money leaves: a link can run code (CWE-79): index.html:5. Who: anyone. Exploit: send a link. Fix: textContent.\n## Needs checking\n- None\n## Summary\nOne."
        self.good(p)
        asked = next(a for a in map(self.asked, range(len(FakeOllama.asked))) if "index.html" in a)
        self.assertIn("x.innerHTML = who", asked)
        self.assertNotIn("color: red", asked)
        self.assertIn("**CONFIRMED** [high] `index.html:5`", self.summary())

    def test_one_file(self):
        p = self.project("loose", git=False)
        self.assertIn("1 still standing", self.good(os.path.join(p, "bank.py")))
        self.assertIn("def withdraw_all", self.asked(1))
        self.assertNotIn("NAMES = ", self.asked(1))

    def test_only_what_changed(self):
        p = self.project("shop")
        self.write(os.path.join(p, "web", "w.py"), "def w():\n    return 1\n")
        self.write(os.path.join(p, "bank.py"), BANK + "# later\n")
        self.commit(p, "two")
        self.good(p, "--changes", "one..two")
        self.assertIn("+ # later", self.asked(1))
        self.assertIn("web/w.py", self.asked(1))
        self.assertIn("BEFORE code (one, the version before this change)", self.asked(2))     # the second look sees the old code too
        FakeOllama.asked = []
        self.good(os.path.join(p, "web"), "--changes", "one..two", "--fast")
        self.assertNotIn("# later", self.asked())
        self.git(p, "checkout", "-q", "one")
        self.bad("switch to two first", p, "--changes", "one..two")
        self.bad("only works inside a git project", self.project("nogit", git=False), "--changes", "a..b")

    def test_nothing_found(self):
        FakeOllama.review = answer([])
        out = self.good(self.project("clean"))
        self.assertIn("That doesn't mean the code is safe", out)
        self.assertIn("No flags doesn't mean no bugs", self.summary())
        self.bad("I can't find", "nowhere")
        os.makedirs(os.path.join(self.home, "empty"))
        self.bad("I don't see any code there", os.path.join(self.home, "empty"))

    # ---------- models and computers ----------

    def test_other_models(self):
        FakeOllama.models = [("tiny:4b", 3 * 10**9), ("small:9b", 6 * 10**9)]
        FakeOllama.about = {"capabilities": ["completion"], "model_info": {"t.context_length": 40960}}
        self.bad("I need an AI model first", "--practice")                  # it never picks an untested model by itself
        FakeOllama.practice = answer([k for k in KEY if k["kind"] == "bug"][:7])
        self.good("--practice", "--model", "tiny:4b")
        body = FakeOllama.asked[0]
        self.assertEqual((body["model"], body["think"], body["options"]["num_ctx"]), ("tiny:4b", False, 32768))
        FakeOllama.about, FakeOllama.practice = THINKS, GOOD
        self.good("--practice", "--model", "small:9b")
        self.assertIs(FakeOllama.asked[-1]["think"], True)
        self.assertIn("Model: small:9b", self.good(self.project("shop"), "--fast"))      # the one that did best in practice
        for can, asked in ((["low", "medium", "high"], "high"), ([False, True], True)):      # as hard as the model itself allows
            FakeOllama.about = {**THINKS, "thinking": {"values": can}}
            self.good("--practice", "--model", "small:9b")
            self.assertIs(FakeOllama.asked[-1]["think"], True) if asked is True else self.assertEqual(FakeOllama.asked[-1]["think"], asked)
        FakeOllama.about = {"model_info": {"t.context_length": 8192}}
        self.bad("can only read 8,192 tokens", "--practice", "--model", "tiny:4b")
        self.bad("ollama pull nope", "--practice", "--model", "nope")

    def test_it_picks_the_best_model_that_fits(self):
        g = self.module()
        four = [("gpt-oss:20b", 14 * 10**9), ("gemma4:12b", 8 * 10**9), ("gemma4:31b", 20 * 10**9), ("muse-glimmer-1.5:30b-nvfp4", 19 * 10**9), ("qwen4:latest", 36 * 10**9)]
        for room, have, want in ((64, four, "muse-glimmer-1.5:30b-nvfp4"), (64, four[-1:], "qwen4:latest"), (40, four, "muse-glimmer-1.5:30b-nvfp4"), (24, four, "gemma4:12b"), (16, four, "gemma4:12b"), (24, four[:1], "gpt-oss:20b")):
            FakeOllama.models = have
            with mock.patch.object(g, "ROOM", room):
                self.assertEqual(g.pick_model(""), want)
        FakeOllama.models = four[:1] + four[2:3]                            # nothing that fits, so it says what to get
        for room, want in ((16, "ollama pull gemma4:12b"), (8, "needs at least 16")):
            with mock.patch.object(g, "ROOM", room), self.assertRaisesRegex(SystemExit, want):
                g.pick_model("")

    def test_code_never_goes_to_the_cloud(self):
        FakeOllama.models, FakeOllama.cloud = [("gemma4:12b", 8 * 10**9)], ("qwen4:cloud", "qwen4:480b-cloud", "gemma4:big")
        self.assertIn("Model: gemma4:12b", self.good("--practice"))          # it passes by the cloud ones, even when their name is a better one
        FakeOllama.asked = []
        for name in ("qwen4:cloud", "qwen4:480b-cloud", "gemma4:big", "somebody/new:cloud"):
            self.bad("your code would leave this computer", "--practice", "--model", name)
        FakeOllama.models = []
        self.bad("I need an AI model first", "--practice")
        self.assertEqual(FakeOllama.asked, [])

    def test_computers(self):
        g = self.module()
        self.assertGreaterEqual(g.memory_gb(), 1)
        for room, ctx in ((64, 131072), (48, 65536), (32, 32768), (16, 32768)):
            with mock.patch.object(g, "ROOM", room):
                self.assertEqual(g.settings("qwen4:latest")[3], ctx)
        with mock.patch.object(g, "ROOM", 8), self.assertRaisesRegex(SystemExit, "needs at least 16"):
            g.settings("qwen4:latest")
        with mock.patch.object(g, "OLLAMA", "http://127.0.0.1:9"), self.assertRaisesRegex(SystemExit, "can't reach Ollama"):
            g.pick_model("")

    @unittest.skipIf(os.name == "nt", "the trap is a shell script")
    def test_a_booby_trapped_project_runs_nothing(self):
        p = self.project("trap")
        self.write(os.path.join(p, "users.py"), USERS + "# more\n")
        self.commit(p, "two")
        with tempfile.TemporaryDirectory() as t:
            ran, trap = os.path.join(t, "ran"), os.path.join(t, "trap.sh")
            self.write(trap, f'#!/bin/sh\ntouch "{ran}"\n[ -f "$1" ] && cat "$1"\nexit 0\n')
            os.chmod(trap, 0o755)
            self.git(p, "config", "core.fsmonitor", trap)
            self.git(p, "config", "diff.x.textconv", trap)
            self.write(os.path.join(p, ".git", "info", "attributes"), "*.py diff=x\n")
            self.git(p, "ls-files")
            self.assertTrue(os.path.exists(ran))                            # the trap works
            os.remove(ran)
            self.good(p)
            self.good(p, "--changes", "one..two")
            self.assertFalse(os.path.exists(ran))


if __name__ == "__main__":
    unittest.main()
