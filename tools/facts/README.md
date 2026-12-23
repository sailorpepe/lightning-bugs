# Facts sheets

`general.md` goes into every run. To add facts about your own project, make a file here named after its folder: for
`~/code/myproject` that is `myproject.md`. It is picked up by itself.

Keep each fact short, and say where you checked it:

```markdown
- Amounts in `Order.total` are whole cents, never decimals (src/orders/model.py:41).
- `/internal/*` can only be reached from inside the network (deploy/nginx.conf:88).
- `User.email` is always lower case once it is saved (src/accounts/save.py:17).
```

**Only write down what you checked yourself.** A wrong fact teaches the model to walk past a real bug. A good time to add
one is when the same false alarm shows up twice.
