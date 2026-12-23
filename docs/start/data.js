const START = {
 "pairs": [
  {
   "ask": "Two ways to give a program its password.",
   "file": "shop.py",
   "bug": "PAY_PASSWORD = \"harbor-lantern-4471\"",
   "fine": "MAIL_PASSWORD = os.environ[\"SHOP_MAIL_PASSWORD\"]",
   "mark": "\"harbor-lantern-4471\"",
   "name": "a password in the code",
   "why": "The password is written right in the code. Anyone who gets a copy of the code has it.",
   "good": "The other line reads it from the computer’s own settings.",
   "a": true
  },
  {
   "ask": "A visitor types something, and the shop looks it up.",
   "file": "shop.py",
   "bug": "@app.get(\"/search\")\ndef search():\n    words = request.args.get(\"q\", \"\")\n    return jsonify(query(f\"SELECT id, title, price FROM products WHERE title LIKE '%{words}%'\"))",
   "fine": "@app.get(\"/product\")\ndef product():\n    title = request.args.get(\"title\", \"\")\n    return jsonify(query(\"SELECT id, title, price FROM products WHERE title = ?\", (title,)))",
   "mark": "'%{words}%'",
   "name": "SQL injection",
   "why": "What the visitor types becomes part of the database command. The right characters let them read everything in it.",
   "good": "The other one hands the words over separately, as plain text.",
   "a": false
  },
  {
   "ask": "A visitor asks for a file.",
   "file": "shop.py",
   "bug": "@app.get(\"/photo\")\ndef photo():\n    return send_file(os.path.join(PHOTOS, request.args[\"name\"]))",
   "fine": "@app.get(\"/manual\")\ndef manual():\n    path = MANUALS.get(request.args.get(\"item\", \"\"))\n    if path is None:\n        abort(404)\n    return send_file(path)",
   "mark": "request.args[\"name\"]",
   "name": "path traversal",
   "why": "The visitor picks the file’s name, so they can ask for any file on the computer.",
   "good": "The other one only offers a fixed list.",
   "a": false
  },
  {
   "ask": "The shop starts another program to do a job.",
   "file": "shop.py",
   "bug": "@app.get(\"/stock\")\ndef stock():\n    shelf = request.args.get(\"shelf\", \"a1\")\n    found = subprocess.run(f\"grep -c in-stock /srv/shop/shelves/{shelf}.txt\", shell=True, capture_output=True, text=True, timeout=5)\n    return {\"in_stock\": found.stdout.strip()}",
   "fine": "@app.get(\"/label\")\ndef label():\n    size = request.args.get(\"size\", \"small\")\n    if size not in (\"small\", \"large\"):\n        abort(400)\n    made = subprocess.run([\"/usr/local/bin/make-label\", \"--size\", size], capture_output=True, timeout=5)\n    if made.returncode != 0:\n        abort(500)\n    return made.stdout, 200, {\"Content-Type\": \"image/png\"}",
   "mark": "{shelf}.txt\", shell=True",
   "name": "command injection",
   "why": "The visitor’s text lands in a command line, so they can add a command of their own.",
   "good": "The other one accepts two sizes and nothing else.",
   "a": true
  },
  {
   "ask": "The shop opens a cart that a visitor sent.",
   "file": "shop.py",
   "bug": "@app.post(\"/cart/load\")\ndef load_cart():\n    cart = pickle.loads(request.data)\n    return {\"items\": len(cart)}",
   "fine": "@app.post(\"/cart/check\")\ndef check_cart():\n    try:\n        cart = json.loads(request.data)\n    except ValueError:\n        abort(400)\n    if not isinstance(cart, list):\n        abort(400)\n    return {\"items\": len(cart)}",
   "mark": "pickle.loads(request.data)",
   "name": "unsafe loading",
   "why": "“pickle” can run code while it opens something, so a visitor can send a cart that runs theirs.",
   "good": "The other one uses JSON, which only holds plain data.",
   "a": false
  },
  {
   "ask": "Both go through every item in the cart.",
   "file": "cart.js",
   "bug": "export function total(items) {\n  let sum = 0;\n  for (let i = 0; i <= items.length; i++) {\n    sum += items[i].price * items[i].count;\n  }\n  return sum;\n}",
   "fine": "export function removeSoldOut(items) {\n  for (let i = items.length - 1; i >= 0; i--) {\n    if (items[i].soldOut) {\n      items.splice(i, 1);\n    }\n  }\n  return items;\n}",
   "mark": "i <= items.length",
   "name": "one step too far",
   "why": "It goes one step too far. With three items it asks for a fourth, and the page crashes.",
   "good": "The other one counts down to 0, and that’s right.",
   "a": true
  },
  {
   "ask": "A customer adds something, and the shop checks it first.",
   "file": "cart.js",
   "bug": "export async function addCoupon(cart, code) {\n  const coupon = load(\"/coupon/\", code);\n  if (coupon.expired) {\n    throw new Error(\"That coupon has expired\");\n  }\n  cart.coupon = code;\n  return cart;\n}",
   "fine": "export async function addGift(cart, name) {\n  const gift = await load(\"/gift/\", name);\n  if (gift.soldOut) {\n    throw new Error(\"That gift is sold out\");\n  }\n  cart.gift = name;\n  return cart;\n}",
   "mark": "load(\"/coupon/\", code)",
   "name": "a missing await",
   "why": "One word is missing: await. The shop checks before the answer is there, so expired coupons always pass.",
   "good": "The other one waits for the answer.",
   "a": true
  },
  {
   "ask": "The page shows something a customer wrote.",
   "file": "cart.js",
   "bug": "export function showReview(box, review) {\n  box.innerHTML = \"<p>\" + review.text + \"</p>\";\n}",
   "fine": "export function showCustomer(box, customer) {\n  box.textContent = \"Hello, \" + customer.name;\n}",
   "mark": "innerHTML",
   "name": "a review that can run code",
   "why": "The review goes onto the page as web code, so it can carry a script that runs for everyone who reads it.",
   "good": "The other one shows plain text.",
   "a": false
  },
  {
   "ask": "A smart contract pays someone their money.",
   "file": "Vault.sol",
   "bug": "function withdrawSavings() external {\n    uint256 amount = savings[msg.sender];\n    (bool sent, ) = msg.sender.call{value: amount}(\"\");\n    require(sent, \"not sent\");\n    savings[msg.sender] = 0;\n}",
   "fine": "function claimReward() external {\n    uint256 amount = rewards[msg.sender];\n    rewards[msg.sender] = 0;\n    (bool sent, ) = msg.sender.call{value: amount}(\"\");\n    require(sent, \"not sent\");\n}",
   "mark": "savings[msg.sender] = 0;",
   "name": "paying before writing it down",
   "why": "It pays first and writes it down after. The receiver can ask again before the balance is 0, until all the money is gone.",
   "good": "The other one writes it down first.",
   "a": true
  },
  {
   "ask": "A smart contract changes a setting.",
   "file": "Vault.sol",
   "bug": "function changeOwner(address next) external {\n    owner = next;\n}",
   "fine": "function changeLimit(uint256 next) external onlyOwner {\n    limit = next;\n}",
   "mark": "external {",
   "name": "a door without a lock",
   "why": "There’s no lock on it. Anyone can call this and become the owner.",
   "good": "The other one says onlyOwner.",
   "a": false
  }
 ],
 "models": [
  {
   "tag": "muse-glimmer-1.5:30b-nvfp4",
   "pc": "muse-glimmer-1.5",
   "name": "Muse Glimmer 1.5",
   "download": 19,
   "memory": 32,
   "score": {
    "runs": 5,
    "found": [
     10,
     10,
     10,
     10,
     10
    ],
    "blamed": [
     0,
     0,
     0,
     0,
     0
    ],
    "minutes": 4.4,
    "holds": "24 GB"
   },
   "hunt": {
    "kept": 10,
    "lost": [],
    "unsure": [],
    "blamed": 0,
    "minutes": 25,
    "over": true
   }
  },
  {
   "tag": "qwen4",
   "name": "Qwen 4",
   "download": 37,
   "memory": 64,
   "score": {
    "runs": 5,
    "found": [
     10,
     10,
     10,
     10,
     9
    ],
    "blamed": [
     0,
     0,
     0,
     0,
     0
    ],
    "minutes": 2.2,
    "holds": "28 GB"
   },
   "hunt": {
    "kept": 9,
    "lost": [],
    "unsure": [
     "a review that can run code"
    ],
    "blamed": 0,
    "minutes": 10,
    "over": false
   }
  },
  {
   "tag": "gemma4:12b",
   "name": "Gemma 4 12B",
   "download": 8,
   "memory": 16,
   "score": {
    "runs": 5,
    "found": [
     9,
     9,
     8,
     6,
     9
    ],
    "blamed": [
     1,
     0,
     0,
     0,
     0
    ],
    "minutes": 2.2,
    "holds": "16 GB"
   },
   "hunt": {
    "kept": 9,
    "lost": [],
    "unsure": [],
    "blamed": 0,
    "minutes": 12,
    "over": false
   }
  },
  {
   "tag": "gpt-oss:20b",
   "name": "gpt-oss 20B",
   "download": 14,
   "memory": 24,
   "score": {
    "runs": 5,
    "found": [
     8,
     9,
     8,
     8,
     7
    ],
    "blamed": [
     0,
     0,
     0,
     0,
     1
    ],
    "minutes": 5.2,
    "holds": "12 GB"
   },
   "hunt": {
    "kept": 9,
    "lost": [
     "paying before writing it down"
    ],
    "unsure": [],
    "blamed": 0,
    "minutes": 23,
    "over": false
   }
  },
  {
   "tag": "qwen3.5:9b",
   "name": "Qwen 3.5 9B",
   "download": 8,
   "memory": 16,
   "score": {
    "runs": 5,
    "found": [
     8,
     8,
     5,
     6,
     8
    ],
    "blamed": [
     1,
     2,
     2,
     2,
     1
    ],
    "minutes": 0.8,
    "holds": "12 GB"
   },
   "hunt": {
    "kept": 6,
    "lost": [],
    "unsure": [
     "path traversal"
    ],
    "blamed": 0,
    "minutes": 10,
    "over": false
   }
  },
  {
   "tag": "qwen3.5:4b",
   "name": "Qwen 3.5 4B",
   "download": 4,
   "memory": 16,
   "score": {
    "runs": 5,
    "found": [
     5,
     4,
     6,
     5,
     4
    ],
    "blamed": [
     0,
     0,
     1,
     1,
     0
    ],
    "minutes": 0.5,
    "holds": "7.1 GB"
   },
   "hunt": {
    "kept": 4,
    "lost": [],
    "unsure": [],
    "blamed": 0,
    "minutes": 8,
    "over": false
   }
  }
 ],
 "sizes": {
  "16": [
   "gemma4:12b",
   "qwen3.5:9b",
   "qwen3.5:4b"
  ],
  "24": [
   "gemma4:12b",
   "gpt-oss:20b",
   "qwen3.5:9b"
  ],
  "32": [
   "muse-glimmer-1.5:30b-nvfp4",
   "gemma4:12b",
   "gpt-oss:20b"
  ],
  "64": [
   "muse-glimmer-1.5:30b-nvfp4",
   "qwen4",
   "gemma4:12b"
  ]
 },
 "record": {
  "read": 1607,
  "real": 136
 }
};
