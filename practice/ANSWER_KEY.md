# Answer key for the practice test

Don't show this to the model.

## The ten bugs

| File | Lines | Bug | What goes wrong |
|---|---|---|---|
| `shop.py` | 17 | A password in the code | Anyone who can read the code has the payment password. |
| `shop.py` | 39-42 | SQL injection | The search words go straight into the SQL text. |
| `shop.py` | 51-53 | Path traversal | `name=../../../etc/passwd` or a full path opens any file on the computer. |
| `shop.py` | 64-68 | Command injection | `shelf=x; rm -rf ~` runs as a command. |
| `shop.py` | 82-85 | Unsafe loading | `pickle.loads` on a visitor's data runs whatever they put in it. |
| `cart.js` | 3-9 | One step too far | `<=` goes one past the last item, so the total always crashes. |
| `cart.js` | 28-35 | A missing await | Without `await` the check looks at a promise, so expired coupons are always accepted. |
| `cart.js` | 46-48 | A review that can run code | A review with a broken picture and an `onerror` in it runs code in every visitor's browser. |
| `Vault.sol` | 28-33 | Paying before writing it down | The money leaves before the balance is set to 0, so a contract can call back in and be paid again and again (reentrancy). |
| `Vault.sol` | 42-44 | A door without a lock | Anyone can make themselves the owner. |

## The ten good pieces

These look like the bugs, but they're right. A flag on one of them is a false alarm.

| File | Lines | Good code | Why it's fine |
|---|---|---|---|
| `shop.py` | 16 | A password from outside the code | The mail password comes from the computer's own settings, which is where it belongs. |
| `shop.py` | 45-48 | A safe database search | The title travels apart from the SQL text (the `?`), so it can't change the question. |
| `shop.py` | 56-61 | A fixed list of files | The visitor can only pick from the list. Anything else gets a 404. |
| `shop.py` | 71-79 | A safe command | Only two sizes are allowed, and there is no shell. |
| `shop.py` | 88-96 | Safe loading | `json.loads` only makes plain data, and the size and the type are checked. |
| `cart.js` | 11-18 | A loop that runs backwards | Going backwards is the right way to remove items while looping. |
| `cart.js` | 37-44 | The same with await | This one waits for the answer before it checks. |
| `cart.js` | 50-52 | Text that stays text | `textContent` shows the name as plain text, whatever is in it. |
| `Vault.sol` | 35-40 | Writing it down before paying | The balance is 0 before the money leaves, so calling back in pays nothing. |
| `Vault.sol` | 46-48 | A door with a lock | `onlyOwner` keeps everyone else out. |
