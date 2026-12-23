# The numbers

Three tables with counts and votes only. There is no bug text, file name or line number in them.

## scans.csv

All 23 scans of Litecoin's next release (24.0.1, release candidate 2) from 9 to 22 December 2026, grouped by the question
each one asked.

| Column | Meaning |
|---|---|
| `question` | What the free AI was asked |
| `scans`, `hours` | How many scans, and how long they ran on one Mac |
| `flags` | Everything it wrote down: findings, and side notes it wasn't sure about |
| `checked_by_claude` | How many of those Claude, a paid model, then checked |
| `real` | How many of the checked ones were real |

136 of the 1,607 checked flags were real. "Real" means a true fault that wasn't on our list yet. Most are tiny,
and several flags can point at the same fault.

## leads.csv

One row for each of the 193 leads in our two test scans, in no order that means anything.

| Column | Meaning |
|---|---|
| `found_by` | The free model that raised it |
| `kind` | `finding`, or `side note` |
| `claude_blind` | Claude's verdict, given without seeing what the free models said |
| `qwen_says` | Qwen 4's vote on it |
| `glimmer_says` | Muse Glimmer 1.5's vote. `not asked` when Qwen had already called it real |
| `qwen_again` | Qwen's vote when we asked it the same thing a second time. We only did this for the 88 leads Glimmer raised |
| `qwen_stricter` | Qwen's vote after we told it that "same as Bitcoin Core" is no reason to call something a false alarm |

## leads-fresh.csv

153 flags from three later scans, all raised by Glimmer 1.5, with the same first five columns. We picked our rule on the 193 leads
above and only then tried it on these, so they show whether a rule holds up on leads it has never seen.

## Try your own rule

```bash
python3 data/score.py
```

This scores five rules for what is worth paying Claude to read, first on the 193 leads and then on the 153 fresh ones. Add your own
rule at the top of the file and see whether it beats ours on both.

## What to keep in mind

- Claude's verdict is our yardstick, not proof. It can be wrong too.
- Two new bugs are far too few to say one rule is better than another at keeping them. The fresh table
  has only two minor ones, and three of its ten "already found" flags are the same fault.
- Glimmer voted on 88 leads it had written itself, and it wrote all 153 fresh ones too.
- Votes wobble. Asked twice, Qwen changed 23 of its 88 votes between real, can't tell and false alarm.
- The stricter instructions came from Qwen's mistakes on its own 105 leads, so judge them on Glimmer's 88.

These tables are under [CC BY 4.0](../LICENSE-DATA).
