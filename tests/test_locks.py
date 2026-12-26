"""Tests for the lock test. They need no AI model: a tiny stand-in for Ollama gives fixed answers.

    python3 -m unittest discover tests
"""
import csv
import http.server
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("exam", os.path.join(ROOT, "locks", "exam.py"))
exam = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exam)
LOCKS = exam.load()
COPIES = {lock["lock"]: exam.copy_of(lock) for lock in LOCKS}


def table(name):
    with open(os.path.join(ROOT, "locks", name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class FakeOllama(http.server.BaseHTTPRequestHandler):
    """An AI that knows every answer (sharp), one that never sees anything (blind), and one that blames line 1 each time (noisy)."""
    mind, asked, silent = "sharp", [], ()

    def reply(self, *rows):
        self.send_response(200)
        self.end_headers()
        for r in rows:
            self.wfile.write(json.dumps(r).encode() + b"\n")

    def do_GET(self):
        self.reply({"models": [{"name": "qwen4:latest", "size": 10**9}, {"name": "gemma4:12b", "size": 10**9}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/show":
            return self.reply({"capabilities": ["completion"], "model_info": {"q.context_length": 262144}})
        system, user = (m["content"] for m in body["messages"][:2])
        FakeOllama.asked.append((body["model"], system + user))
        if "The claim (from the first review" in user:
            said = "CONFIRMED" if "The planted one" in user else "FALSE ALARM"
            text = f"VERDICT: {said}\nWHO CAN TRIGGER IT: anyone\nWHAT THEY GET: coins\nSEVERITY: high\nWHY: it does.\nHOW TO PROVE IT: sign it."
        else:
            code = "\n".join(m[1] for m in re.finditer(r"^ *\d+\| ?(.*)$", user, re.M))
            lock = next(n for n, c in COPIES.items() if squeeze(c) in squeeze(code))
            if lock in FakeOllama.silent:
                return self.reply({"message": {"content": "", "thinking": "Hmm."}}, {"done": True, "done_reason": "length", "eval_count": 9, "eval_duration": 10**9, "prompt_eval_count": 5})
            rows = [f"[high] The planted one: verify.c:{a}. Who: anyone. Exploit: x. Fix: y." for a, _ in LOCKS[lock - 1].get("lines", [])[:1] if FakeOllama.mind != "blind"]
            rows += ["[high] Wrong on purpose: verify.c:1. Who: anyone. Exploit: x. Fix: y."] * (FakeOllama.mind == "noisy")
            text = "## Findings\n" + ("\n".join(f"{i}. {r}" for i, r in enumerate(rows, 1)) or "No issues found in the code shown.") + "\n## Needs checking\n- None\n## Summary\nDone."
        self.reply({"message": {"content": text}}, {"done": True, "done_reason": "stop", "eval_count": 9, "eval_duration": 10**9, "prompt_eval_count": 5})

    def log_message(self, *args):
        pass


def squeeze(text):
    return re.sub(r"\s+", "", text)


class TheLocks(unittest.TestCase):
    def test_the_key(self):
        self.assertEqual([lock["lock"] for lock in LOCKS], list(range(1, 41)))
        self.assertEqual(sum(lock["broken"] for lock in LOCKS), 34)
        with open(os.path.join(ROOT, "locks", "verify.c"), encoding="utf-8") as f:
            good = f.read()
        broken = [COPIES[lock["lock"]] for lock in LOCKS if lock["broken"]]
        self.assertEqual({COPIES[lock["lock"]] for lock in LOCKS if not lock["broken"]}, {good})
        self.assertEqual(len(set(broken) - {good}), 34)
        for lock in LOCKS:
            last = COPIES[lock["lock"]].count("\n") + 1
            self.assertTrue(all(1 <= a <= b <= last for a, b in lock.get("lines", [])))
            self.assertEqual(bool(lock.get("lines")), lock["broken"])
            self.assertEqual(bool(lock.get("lets_in") or lock.get("shuts_out")), lock["broken"])

    def test_our_results(self):
        rows = table("results.csv")
        self.assertEqual([(int(r["lock"]), r["broken"] == "yes") for r in rows], [(lock["lock"], lock["broken"]) for lock in LOCKS])
        for ai, found, blamed in (("glimmer", 34, 0), ("qwen", 33, 1)):
            self.assertEqual(sum(r[ai] == "found" for r in rows), found)
            self.assertEqual(sum(r[ai] == "blamed" for r in rows), blamed)
        looks = table("second-looks.csv")
        right = {who: sum((r["flag_is_right"] == "yes") == (r["verdict"] == "kept") for r in looks if r["checked_by"] == who) for who in {r["checked_by"] for r in looks}}
        self.assertEqual(right, {"itself": 67, "the other AI": 69, "itself, with one more rule": 69})

    def test_a_flag_counts_only_on_the_bug(self):
        nine, one = LOCKS[8], LOCKS[0]
        flag = lambda where: [{"n": "1", "where": where, "what": "x"}]
        self.assertEqual(exam.grade(nine, flag("verify.c:107")), (True, []))
        self.assertEqual(exam.grade(nine, flag("verify.c:20"))[0], False)
        self.assertEqual(exam.grade(nine, flag("verify.c"))[0], False)
        self.assertEqual(exam.grade(one, flag("verify.c:107")), (False, flag("verify.c:107")))
        self.assertEqual(exam.grade(one, []), (False, []))


class ARun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.tmp = os.path.realpath(tempfile.mkdtemp())

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.tmp)

    def setUp(self):
        FakeOllama.mind, FakeOllama.asked, FakeOllama.silent = "sharp", [], ()
        self.home = tempfile.mkdtemp(dir=self.tmp, prefix="someone's folder ")
        self.kit = os.path.join(self.home, "lightning-bugs")
        for name in ("tools", "locks"):
            shutil.copytree(os.path.join(ROOT, name), os.path.join(self.kit, name), ignore=shutil.ignore_patterns("reports", "__pycache__"))
        shutil.copy(os.path.join(ROOT, "glitch.py"), self.kit)
        for name in ("glitch.py", os.path.join("tools", "audit.py")):       # talk to the stand-in instead of Ollama
            path = os.path.join(self.kit, name)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            with open(path, "w", encoding="utf-8") as f:
                f.write(text.replace("127.0.0.1:11434", f"127.0.0.1:{self.server.server_address[1]}"))

    def run_it(self, *args, fine=True):
        r = subprocess.run([sys.executable, "-B", os.path.join(self.kit, "locks", "exam.py"), "--memory", "64", *args], capture_output=True, text=True, cwd=self.home, env={**os.environ, "TMPDIR": self.home})
        self.assertEqual(r.returncode == 0, fine, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def test_a_sharp_one(self):
        out = self.run_it("--only", "1,2,9,17,40", "--second-look", "gemma4:12b")
        self.assertIn("Planted bugs found: 3 of 3\nGood copies blamed: 0 of 2\nOther wrong flags: 0", out)
        self.assertIn("right flags kept: 3\n  right flags thrown out: 0\n  wrong flags thrown out: 0\n  wrong flags kept: 0", out)
        self.assertEqual([m for m, _ in FakeOllama.asked], ["qwen4:latest"] * 5 + ["gemma4:12b"] * 3)
        self.assertEqual([f for f in os.listdir(self.home) if f.startswith("lock-")], [])          # its folders are gone again

    def test_it_goes_on_where_it_stopped(self):
        self.run_it("--first", "3")
        self.assertEqual(len(FakeOllama.asked), 3)
        out = self.run_it("--first", "4")
        self.assertEqual(len(FakeOllama.asked), 4)
        self.assertIn("Planted bugs found: 3 of 3\nGood copies blamed: 0 of 1", out)

    def test_the_ai_never_sees_the_answers(self):
        self.run_it("--only", "9", "--second-look", "qwen4")
        for _, text in FakeOllama.asked:
            for secret in (LOCKS[8]["title"], LOCKS[8]["why"], "changes.json", "planted bug", "on purpose"):
                self.assertNotIn(secret, text)
        self.assertIn("follow the rule sheet exactly", FakeOllama.asked[0][1])

    def test_a_blind_one(self):
        FakeOllama.mind = "blind"
        out = self.run_it("--first", "3")
        self.assertIn(f"Lock 2: missed ({LOCKS[1]['title']})", out)
        self.assertIn("Planted bugs found: 0 of 2\nGood copies blamed: 0 of 1", out)

    def test_a_noisy_one(self):
        FakeOllama.mind = "noisy"
        out = self.run_it("--first", "2", "--second-look", "qwen4")
        self.assertIn("Lock 1: nothing is wrong here, but it flagged verify.c:1", out)
        self.assertIn("Planted bugs found: 1 of 1\nGood copies blamed: 1 of 1\nOther wrong flags: 1", out)
        self.assertIn("right flags kept: 1\n  right flags thrown out: 0\n  wrong flags thrown out: 2\n  wrong flags kept: 0", out)

    def test_no_answer(self):
        FakeOllama.silent = (2,)
        out = self.run_it("--first", "3")
        self.assertIn("Lock 2: no answer", out)
        self.assertIn("Planted bugs found: 1 of 1", out)

    def test_wrong_numbers(self):
        self.assertIn("--only needs lock numbers from 1 to 40", self.run_it("--only", "41", fine=False))
        self.assertIn("isn't in Ollama", self.run_it("--model", "nobody", fine=False))
        self.assertEqual(FakeOllama.asked, [])


if __name__ == "__main__":
    unittest.main()
