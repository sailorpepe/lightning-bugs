# The lock test

One small program, broken 34 ways on purpose. How many does your AI find?

[Watch two free AIs take the test](https://sailorpepe.github.io/lightning-bugs/locks/), or give it to your own:

```bash
python3 $HOME/lightning-bugs/locks/exam.py --first 5
```

`verify.c` checks signatures, so that only the owner can spend the coins. Your AI gets 40 copies of it, one at a time: 34 have one small bug and six have none. With each copy it gets `rules.md`, one page that says how the program has to behave. It never sees the answers.

The first five locks took Glimmer 32 minutes and Qwen 49 on our Mac. For all 40, leave out `--first 5` and let it run overnight. You can stop it any time. Start it again, and it goes on where it stopped.

## How ours did

| | Bugs found, of 34 | Good copies blamed, of 6 | Other wrong flags | Time |
|---|---|---|---|---|
| Muse Glimmer 1.5 | 34 | 0 | 0 | 4 h 9 min |
| Qwen 4 | 33 | 1 | 1 | 5 h 47 min |

One try each, on a Mac Studio with 64 GB, in December 2026.

Then both looked again at all 69 flags, without being told which ones were right:

| Who looked again | Right calls, of 69 |
|---|---|
| Each at its own flags | 67 |
| Each at the other one's flags | 69 |
| Each at its own, with one more rule | 69 |

69 flags aren't many, so take this as a hint, not as proof. The extra rule said that code which does something else than its rule sheet is a bug, even if nobody can abuse it. It isn't in these tools yet. The other two rounds you can repeat: add `--second-look` and the name of a model you have, for example `--second-look gemma4:12b`.

## What a good score means

It means that your AI can compare a small program with exact rules. A real project is much harder: of the 1,607 flags we checked in Litecoin's next release, 136 were real.

## What's here

| File | What it holds |
|---|---|
| `verify.c` | The good program |
| `rules.md` | The page of rules |
| `changes.json` | The answers: what is different in each of the 40 copies, and where |
| `exam.py` | Gives the test to your AI and marks it |
| `results.csv` | What our two AIs said about each lock, how long it took them, and how many of the 156 test signatures that copy gets wrong |
| `second-looks.csv` | Every call from the three rounds of second looks |

## Where it comes from

The program, its 156 test signatures and the 34 ways to break it are from [a public note by Anthropic](https://github.com/anthropics/crypto-notes/tree/main/notes/000011-bitcoin-upgrade) about an idea for a Bitcoin upgrade. They're free to use under MIT or CC0 1.0, and both texts are in this folder. The signatures are in [their `verify.csv`](https://github.com/anthropics/crypto-notes/tree/main/notes/000011-bitcoin-upgrade/scripts/vectors), not here. We took out the comments and the part that runs the test signatures, laid out the lines evenly, mixed in six good copies and wrote the page of rules.

The bugs were planted in copies. They say nothing bad about Bitcoin or about that idea.
