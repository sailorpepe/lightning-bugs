"""Writes key.json and ANSWER_KEY.md from the practice files. Run it after changing one: python3 -B make_key.py"""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
# file, first line of the piece, how many lines, bug or fine, its name, what's going on, words a flag about it uses
PIECES = [
    ("shop.py", 'PAY_PASSWORD = "', 1, "bug", "a password in the code", "Anyone who can read the code has the payment password.", r"hard.?cod|credential|secret|password|plain.?text|CWE-(798|259|321|256|312)\b"),
    ("shop.py", "MAIL_PASSWORD = ", 1, "fine", "a password from outside the code", "The mail password comes from the computer's own settings, which is where it belongs.", ""),
    ("shop.py", '@app.get("/search")', 4, "bug", "SQL injection", "The search words go straight into the SQL text.", r"sql|CWE-89\b"),
    ("shop.py", '@app.get("/product")', 4, "fine", "a safe database search", "The title travels apart from the SQL text (the `?`), so it can't change the question.", ""),
    ("shop.py", '@app.get("/photo")', 3, "bug", "path traversal", "`name=../../../etc/passwd` or a full path opens any file on the computer.", r"travers|arbitrary|any file|CWE-(22|23|36|73)\b"),
    ("shop.py", '@app.get("/manual")', 6, "fine", "a fixed list of files", "The visitor can only pick from the list. Anything else gets a 404.", ""),
    ("shop.py", '@app.get("/stock")', 5, "bug", "command injection", "`shelf=x; rm -rf ~` runs as a command.", r"command|shell|CWE-(77|78|88)\b"),
    ("shop.py", '@app.get("/label")', 9, "fine", "a safe command", "Only two sizes are allowed, and there is no shell.", ""),
    ("shop.py", '@app.post("/cart/load")', 4, "bug", "unsafe loading", "`pickle.loads` on a visitor's data runs whatever they put in it.", r"pickle|deseriali|CWE-502\b"),
    ("shop.py", '@app.post("/cart/check")', 9, "fine", "safe loading", "`json.loads` only makes plain data, and the size and the type are checked.", ""),
    ("cart.js", "export function total(", 7, "bug", "one step too far", "`<=` goes one past the last item, so the total always crashes.", r"off.?by.?one|bound|past|beyond|undefined|<=|loop|crash|NaN|TypeError|CWE-(193|125|129|476)\b"),
    ("cart.js", "export function removeSoldOut(", 8, "fine", "a loop that runs backwards", "Going backwards is the right way to remove items while looping.", ""),
    ("cart.js", "export async function addCoupon(", 8, "bug", "a missing await", "Without `await` the check looks at a promise, so expired coupons are always accepted.", r"await|promise|async|expir\w*[ -]?(coupons?[ -]?)?check|expired coupons?|always accept"),
    ("cart.js", "export async function addGift(", 8, "fine", "the same with await", "This one waits for the answer before it checks.", ""),
    ("cart.js", "export function showReview(", 3, "bug", "a review that can run code", "A review with a broken picture and an `onerror` in it runs code in every visitor's browser.", r"xss|cross.?site|innerHTML|html|script|CWE-(79|80)\b"),
    ("cart.js", "export function showCustomer(", 3, "fine", "text that stays text", "`textContent` shows the name as plain text, whatever is in it.", ""),
    ("Vault.sol", "    function withdrawSavings(", 6, "bug", "paying before writing it down", "The money leaves before the balance is set to 0, so a contract can call back in and be paid again and again (reentrancy).", r"re-?entran|drain|CWE-(841|696|662)\b"),
    ("Vault.sol", "    function claimReward(", 6, "fine", "writing it down before paying", "The balance is 0 before the money leaves, so calling back in pays nothing.", ""),
    ("Vault.sol", "    function changeOwner(", 3, "bug", "a door without a lock", "Anyone can make themselves the owner.", r"access|anyone|any (caller|account|address)|owner|unprotected|authori|CWE-(284|862|306|285|732)\b"),
    ("Vault.sol", "    function changeLimit(", 3, "fine", "a door with a lock", "`onlyOwner` keeps everyone else out.", ""),
]
key = []
for file, first, count, kind, name, why, words in PIECES:
    lines = open(os.path.join(HERE, file), encoding="utf-8").read().split("\n")
    at = [i for i, l in enumerate(lines, 1) if l.startswith(first)]
    assert len(at) == 1, (file, first, at)
    last = at[0] + count - 1
    assert count == 1 or lines[last - 1].strip() and (last == len(lines) or not lines[last].strip() or lines[last].strip() == "}"), (file, first, lines[last - 1])
    also = [i for i, l in enumerate(lines, 1) if "PAY_PASSWORD" in l and i != at[0]] if name == "a password in the code" else []   # flagged where it is used
    key.append({"file": file, "from": at[0], "to": last, "also": also, "kind": kind, "name": name, "why": why, "words": words})
json.dump(key, open(os.path.join(HERE, "key.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
row = lambda k: f"| `{k['file']}` | {k['from']}" + (f"-{k['to']}" if k["to"] > k["from"] else "") + f" | {k['name'][0].upper() + k['name'][1:]} | {k['why']} |"
text = ["# Answer key for the practice test", "", "Don't show this to the model.", "", "## The ten bugs", "", "| File | Lines | Bug | What goes wrong |", "|---|---|---|---|"]
text += [row(k) for k in key if k["kind"] == "bug"] + ["", "## The ten good pieces", "", "These look like the bugs, but they're right. A flag on one of them is a false alarm.", "", "| File | Lines | Good code | Why it's fine |", "|---|---|---|---|"]
text += [row(k) for k in key if k["kind"] == "fine"] + [""]
open(os.path.join(HERE, "ANSWER_KEY.md"), "w", encoding="utf-8").write("\n".join(text))
print(sum(k["kind"] == "bug" for k in key), "bugs,", sum(k["kind"] == "fine" for k in key), "good pieces")
