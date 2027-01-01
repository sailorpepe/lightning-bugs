<p align="center"><img src="art/lightning-bugs.gif" width="100%" alt="The words Lightning Bugs, written in glowing lights above a dark city with one lit window. Lightning scatters the lights and they fly back."></p>

# Lightning Bugs

**Free AI models on your own computer read code and flag what looks wrong. Most flags are false alarms. These tools help you find the few that aren't.**

We pointed them at the next release of Litecoin, on one Mac, for 83 hours. They raised 2,893 flags. Claude, a paid AI, checked 1,607 of them: 136 were real mistakes, most of them tiny. Fixes for what the free AIs found are in Litecoin now: [the first](https://github.com/litecoin-project/litecoin/pull/1190) since December 14, [the second](https://github.com/litecoin-project/litecoin/pull/1214) since December 30.

Your code never leaves your computer, and there is no bill per use. It's free, as is, and at your own risk: please read [the small print](#the-small-print).

**New to this?** [**Start here**](https://sailorpepe.github.io/lightning-bugs/start/): three short rounds to play and a step-by-step guide in plain words.

[**See every scan and score**](https://sailorpepe.github.io/lightning-bugs/) · [**Play the game: catch the real bug**](https://sailorpepe.github.io/lightning-bugs/play/) · [**Watch two free AIs find 34 broken locks**](https://sailorpepe.github.io/lightning-bugs/locks/)

<p align="center"><img src="art/game.jpg" width="100%" alt="Four screens of the game: 2,893 lights, a card asking whether a flag is a real bug, lightning burning a line of code away, and a final score of 6 out of 8."></p>

## Which model fits your computer?

We gave each model the same test: twenty small pieces of code, ten with a planted bug and ten good ones that look just like them. Nobody tells it where to look.

| Model | Download | For a computer with | Bugs found (of 10) | Good code blamed (of 10) | One whole hunt |
|---|---|---|---|---|---|
| `muse-glimmer-1.5:30b-nvfp4` | 19 GB | 32 GB or more | 10, 10, 10, 10, 10 | 0, 0, 0, 0, 0 | 10 kept, nothing good blamed, over 25 min |
| `qwen4` | 37 GB | 64 GB or more | 10, 10, 10, 10, 9 | 0, 0, 0, 0, 0 | 9 kept, nothing good blamed, 10 min |
| `gemma4:12b` | 8 GB | 16 GB or more | 9, 9, 8, 6, 9 | 1, 0, 0, 0, 0 | 9 kept, nothing good blamed, 12 min |
| `gpt-oss:20b` | 14 GB | 24 GB or more | 8, 9, 8, 8, 7 | 0, 0, 0, 0, 1 | 9 kept, 1 thrown out, nothing good blamed, 23 min |
| `qwen3.5:9b` | 8 GB | 16 GB or more | 8, 8, 5, 6, 8 | 1, 2, 2, 2, 1 | 6 kept, nothing good blamed, 10 min |
| `qwen3.5:4b` | 4 GB | 16 GB or more | 5, 4, 6, 5, 4 | 0, 0, 1, 1, 0 | 4 kept, nothing good blamed, 8 min |

Each model took the test five times. Then it hunted through the same code once as one little project, the way you would, with a second look at every flag.

**Our pick:** `gemma4:12b` with 16 or 24 GB, `muse-glimmer-1.5:30b-nvfp4` with 32 GB or more. With 64 GB, `qwen4` is a close second and more than twice as fast. Glimmer needs Ollama 0.40.25 or newer, and on Windows and Linux its name is `muse-glimmer-1.5`.

We also tested NVIDIA's Nemotron Cascade 3 (bugs found: 9, 7, 7, 6, 9; good code blamed: 0, 0, 0, 0, 2). It isn't in Ollama's library, so it's not in the table.

A good score doesn't mean you can trust a model blindly. It means it's worth your time to read its flags. Scores also move from run to run, so look at the worst one too.

We only have one computer to test on, a Mac Studio with 64 GB. The computer sizes come from the memory each model used in the test; we haven't tried a smaller computer ourselves. In a long hunt the newest Ollama also keeps old conversations in memory while there's room (Gemma went up to 16 GB on ours). Its code drops them when memory gets tight. An ordinary laptop can take several times as long, and on Windows and Linux Ollama downloads a different file of the same model, which we haven't tested. So [your numbers](https://github.com/sailorpepe/lightning-bugs/issues/new?template=share-your-numbers.md) would help the next person choose.

## Set it up

You need [Ollama](https://ollama.com) (the free app that runs the models), Python 3.9 or newer, and git. Nothing else to install. On Windows, type `python` where these lines say `python3`.

```bash
git clone https://github.com/sailorpepe/lightning-bugs.git $HOME/lightning-bugs
ollama pull gemma4:12b
```

That's the model for a computer with 16 GB. If yours has more, put the name from the table in its place. `glitch.py` uses the best one you have, or the one you name with `--model`.

## Test your model first

```bash
python3 $HOME/lightning-bugs/glitch.py --practice
```

It shows how many of the ten bugs the model found and how much good code it blamed. The answers are in `practice/ANSWER_KEY.md`.

## The long test: 34 broken locks

`locks/` holds one small program, broken 34 ways, with six good copies mixed in and one page of rules to compare it with. Glimmer 1.5 found all 34 and Qwen 4 found 33. [Watch them do it](https://sailorpepe.github.io/lightning-bugs/locks/), or see how your model does on the first five:

```bash
python3 $HOME/lightning-bugs/locks/exam.py --first 5
```

All 40 take hours, so leave out `--first 5` only when it can run overnight. [More about the test and the answers](locks/README.md).

## Look for bugs

```bash
python3 $HOME/lightning-bugs/glitch.py $HOME/code/myproject
```

This reads the code, flags what looks wrong, then takes a second look at every flag and tries to prove it wrong. Start with the `SUMMARY.md` it names at the end. You can also point it at one file, or only at what changed between two versions:

```bash
python3 $HOME/lightning-bugs/glitch.py $HOME/code/myproject --changes v1.0..v1.1
```

It only reads your code. It never changes it or runs it.

<details>
<summary><b>For long hunts: the same thing, step by step</b></summary>

This is how we ran ours overnight. Go to your project's folder first. It has to be a git repo, because the second check searches the whole project for related code.

```bash
cd $HOME/code/myproject
```

**1. Read a file, some of its lines, or what changed between two versions.** `--dry-run` only shows how big the job is. For a long one, raise the number of parts and set a time to stop. On Litecoin, each part took Qwen about nine minutes.

```bash
python3 $HOME/lightning-bugs/tools/audit.py src/wallet.cpp:200-450 --out report.md
python3 $HOME/lightning-bugs/tools/audit.py --diff v1.0..v1.1 src --dry-run
python3 $HOME/lightning-bugs/tools/audit.py --diff v1.0..v1.1 src --max-parts 60 \
  --until 07:00 --out report.md
```

**2. Have a model double-check every flag.** It took ours about two minutes per flag. If the report is about a change, the model also gets the code from before it.

```bash
python3 $HOME/lightning-bugs/tools/verify_findings.py report.md --repo . \
  --min-severity low --out checked.md
```

**3. Do the same for the notes it wasn't sure about.** Don't skip this one. In two of our test scans, the two most important finds were both in these notes.

```bash
python3 $HOME/lightning-bugs/tools/side_notes.py report.md --out notes.md
python3 $HOME/lightning-bugs/tools/verify_findings.py notes.md --repo . \
  --min-severity low --out notes-checked.md
```

**4. Open the code and read it yourself.** This is the step that counts.

The rules were first written for coin software. `tools/facts/general.md` tells the model how to read them for anything else.

</details>

## What the answers mean

| The second check says | What to do |
|---|---|
| `CONFIRMED` or `LIKELY` | Look at these first. They can still be wrong. |
| `CAN'T TELL` | It needed code it wasn't shown. Worth a look. |
| `FALSE ALARM` | Leave it for last. Ours threw out some real bugs this way. |

## Before you report a bug

1. **Check it by hand.** If you can't explain it in your own words, don't report it.
2. **Make it happen** in a test copy, if you can.
3. **Search the project's issues.** Someone may have found it already.
4. **If it could cost someone money, crash other people's computers or leak something private, report it privately.** Look for a `SECURITY.md` file. Don't open a public issue.
5. **Send few reports, and keep them short.** The people reading them have limited time.
6. **Look up the project's rules for AI before you send a change.** Some projects don't want AI-made changes. Others take them if they're correct, cleanly made, and you understand them. Keep small fixes apart, so the project can leave any of them out.
7. **Write it in your own words.** People stop reading when a report sounds like a machine wrote it.
8. **Never use a bug against anyone.** Tell the makers and let them fix it.

## What we learned

- **Ask one question at a time.** In one night with three different questions, the bugs that mattered all came from the same one: what would a user notice?
- **Two models miss different things, but their agreement proves little.** In one ten-hour hunt, 8 of the 16 findings both models called real were not bugs.
- **"It's the same as upstream" is a weak excuse.** In one scan, 3 of the 4 real problems Qwen threw out were dismissed because of where the code came from.
- **Test a better prompt on fresh leads.** We told Qwen to stop using that excuse. On the scan that gave us the idea, the real problems it threw out went from 4 to 0. On fresh leads they went from 3 to 2, so we dropped the change.
- **Ask twice, and votes change.** Qwen judged the same 88 leads twice with the same instructions. 23 of its votes came out different.
- **Read the answer, not only the score.** One model found seven of the ten planted bugs but didn't say how serious each one was. Our tool skipped all seven and reported zero. Another found eight and never named the file, so the tool couldn't place a single one. It reads answers like that now, but we only noticed because we opened the full text.
- **A second look helps, and it can go wrong.** In its whole hunt, Qwen 3.5 9B blamed three good pieces of code and cleared all three when it looked again. gpt-oss found all ten bugs and then talked itself out of one of the worst, a contract that pays out before it writes it down. So read what a model threw out too, at least the critical ones.
- **Write the rules on one page.** With exact rules to compare the code with, two free models found 34 and 33 of 34 bugs planted in a small program.
- **Let two models check each other.** In that test each of them threw out one real bug when it checked its own flags. When they swapped, they lost none. It was only 69 flags, so take it as a hint.
- **Tell the model what you already know.** Put checked facts about your project in `tools/facts/<folder name>.md` and they are used every time.

## What came out of the Litecoin hunt

| Report | Fix | How it was found |
|---|---|---|
| [Leftover network dumps flood the debug log](https://github.com/litecoin-project/litecoin/issues/1189) | [Merged](https://github.com/litecoin-project/litecoin/pull/1190) | A free AI flagged it |
| [Four small things that got worse since 0.21.5.8](https://github.com/litecoin-project/litecoin/issues/1191) | | Free AIs flagged them |
| [Some wallets made on 0.21.5.x fail to load](https://github.com/litecoin-project/litecoin/issues/1199) | **Our mistake**, taken back on December 28 | A free AI flagged it, and our check was wrong too |
| [`joinpsbts` resets every input's `nSequence`](https://github.com/litecoin-project/litecoin/issues/1182) | [Open](https://github.com/litecoin-project/litecoin/pull/1183) | While checking a free AI's note |
| [Most Bitcoin Core 24.1 and 24.2 fixes are missing](https://github.com/litecoin-project/litecoin/issues/1195) | All 15 put in by the maintainer on December 28 | Comparing it with Bitcoin Core |
| [Test report for macOS 26](https://github.com/litecoin-project/litecoin/issues/1128) | [Open](https://github.com/litecoin-project/litecoin/pull/1129) | Testing the release by hand |
| [A crash in a wallet command](https://github.com/litecoin-project/litecoin/issues/1219) | [Merged](https://github.com/litecoin-project/litecoin/pull/1222) on December 31 | Testing the release by hand |
| [Where 14 open reports stand](https://github.com/litecoin-project/litecoin/issues/1220) | | Trying them again on the newest code |
| [Linux nodes get no connections from outside](https://github.com/litecoin-project/litecoin/issues/1157) | [Merged](https://github.com/litecoin-project/litecoin/pull/1211) on December 30 | Another tester reported it, the fix is ours |
| Two bugs with inputs you pick by hand | [Merged](https://github.com/litecoin-project/litecoin/pull/1214) on December 30 | A free AI flagged both |
| [The wallet app stops on "Create Unsigned"](https://github.com/litecoin-project/litecoin/issues/1210) | [Merged](https://github.com/litecoin-project/litecoin/pull/1215) on December 30 | While checking free AIs' notes |
| Private payments [without change](https://github.com/litecoin-project/litecoin/issues/1139), [of zero](https://github.com/litecoin-project/litecoin/issues/1192) and [with a higher fee](https://github.com/litecoin-project/litecoin/issues/1181) | Merged on December 30: [1](https://github.com/litecoin-project/litecoin/pull/1212), [2](https://github.com/litecoin-project/litecoin/pull/1213), [3](https://github.com/litecoin-project/litecoin/pull/1216) | Other testers reported them, the fixes are ours |
| Sending everything: a crash, limits and fees | [Merged](https://github.com/litecoin-project/litecoin/pull/1221) on December 30 | The Litecoin team's notes on two of these fixes |
| [Folder names with letters like é on Windows](https://github.com/litecoin-project/litecoin/issues/1202) | [Merged](https://github.com/litecoin-project/litecoin/pull/1229) on December 31 | Another tester reported it, the fix is ours |
| A warning before you share a payment file | [Merged](https://github.com/litecoin-project/litecoin/pull/1232) on December 31 | The Litecoin team reported it and asked for the fix |
| More Bitcoin Core fixes for one wallet command | [Merged](https://github.com/litecoin-project/litecoin/pull/1223) on December 31 | Comparing it with Bitcoin Core |
| [Private coins missing](https://github.com/litecoin-project/litecoin/issues/1228) after restoring a backup | [Open](https://github.com/litecoin-project/litecoin/pull/1235) | The Litecoin team reported it and asked for the fix |
| A broken backup file could delete other wallets | [Open](https://github.com/litecoin-project/litecoin/pull/1236) | Comparing it with Bitcoin Core |
| [Backing up a wallet](https://github.com/litecoin-project/litecoin/issues/1143) works again after a restart | [Open](https://github.com/litecoin-project/litecoin/pull/1237) | Another tester reported it, the fix is ours |
| Small fixes for seven open reports | [Open](https://github.com/litecoin-project/litecoin/pull/1238) | The Litecoin team and other testers reported them. One of the fixes is Bitcoin Core's |
| The wallet window could freeze, or crash on closing | [Open](https://github.com/litecoin-project/litecoin/pull/1241) | Testing the wallet window. Three of the five fixes are Bitcoin Core's |
| Safer conversion of old wallets | [Open](https://github.com/litecoin-project/litecoin/pull/1242) | Other testers reported it. Two of the fixes are Bitcoin Core's |
| Fee estimates and fee increases with private payments | [Open](https://github.com/litecoin-project/litecoin/pull/1243) | The Litecoin team reported [both](https://github.com/litecoin-project/litecoin/issues/1233) [problems](https://github.com/litecoin-project/litecoin/issues/1234), the fixes are ours |
| Newer built-in values for the chain | [Open](https://github.com/litecoin-project/litecoin/pull/1244) | Comparing it with the last release |
| Small fixes for 16 more open reports | [Open](https://github.com/litecoin-project/litecoin/pull/1245) | Other testers reported them. One of the checks is Bitcoin Core's |
| [Quick shutdown](https://github.com/litecoin-project/litecoin/issues/1187) on computers with little memory | [Open](https://github.com/litecoin-project/litecoin/pull/1247) | Another tester reported it, the fix is ours |

This is where each one stood on January 1, 2027. The links show today's state. Some other findings went to the Litecoin team privately and aren't described here.

**Who did what:** the free models (Qwen 4, Muse Glimmer 1.5 and NVIDIA's Nemotron) did the reading. Claude, a paid model, checked their flags. A person approved every report before it was sent.

## What's in here

| Folder | What it holds |
|---|---|
| `glitch.py` | The one command: tests your model, then looks for bugs with the three tools |
| `practice/` | The test: code that is broken on purpose, with ten planted bugs, ten good look-alikes and the answer key |
| `locks/` | The long test: a small program with 34 planted bugs, six good copies, one page of rules, and every answer of our two models |
| `tools/` | The three tools, and the facts every run gets |
| `data/` | Our scan counts and every graded vote (193, then 153 fresh ones) as plain tables, with a script to try your own sorting rule on them |
| `docs/` | The website, the beginner page, the lock page and the game |
| `tests/` | Quick tests that need no AI: `python3 -m unittest discover tests` |
| `SECURITY.md` | How to tell us about a security problem in these tools |

For Litecoin we also showed the models the previous release next to the new one. That part only understands forks of Bitcoin Core, so it isn't in here.

## Try it on another project

Run it on code you care about, then open an issue here with your numbers: which model, how many hours, how many flags, how many you checked and how many were real. Leave out the details of anything that isn't fixed yet.

## License

The code is under the [MIT license](LICENSE). The data and the text are under [CC BY 4.0](LICENSE-DATA). The pictures, the two characters and the song belong to sailorpepe and aren't part of either license, so please ask first. The small program in `locks/` and the 34 ways to break it come from [a public note by Anthropic](https://github.com/anthropics/crypto-notes/tree/main/notes/000011-bitcoin-upgrade), under MIT or CC0 1.0. The fonts in `docs/fonts/` belong to their makers and come under the [SIL Open Font License](docs/fonts/LICENSE.txt).

The two characters are the Oracle and the Liquidator from [The Undesirables](https://the-undesirables.com), sailorpepe's own collection. The main command is called `glitch.py` because a glitch is a small bug.

This is a hobby research project by [sailorpepe](https://github.com/sailorpepe).

## The small print

<!-- SMALL PRINT -->
**Free, as is, and at your own risk.** The AIs can be wrong, and nothing here is a security audit, legal advice or financial advice.

- **At your own risk.** Everything here is free and comes as is, without any warranty. If using it costs you money, data or anything else, sailorpepe and the people who help aren't responsible, as far as the law allows. The licenses say the same in legal words: [MIT](LICENSE) for the code, [CC BY 4.0](LICENSE-DATA) for the data and the text.
- **It can be wrong.** The AIs blame good code and miss real bugs. A report without flags doesn't mean the code is safe, and this doesn't replace a security audit.
- **It isn't advice.** Nothing here is legal or financial advice, or a reason to buy or sell a coin.
- **Only look where you're allowed.** Use the tools on your own code, or on open code that anyone may read. They only read files. Testing somebody else's website, wallet or computer needs the owner's permission. What you do with a bug is your responsibility.
- **We aren't Litecoin.** This project isn't part of, paid for or approved by Litecoin, Bitcoin Core, Ollama, Anthropic or the companies that make the AI models. Their names belong to them, and we only use them to say what we tested. Each AI model has its own license.
- **Bugs in a test version are normal.** We read a test version of Litecoin, and finding mistakes is what a test version is for. It says nothing about whether Litecoin is safe or what it's worth. Anything that could hurt someone goes to its makers privately.
- **Watch out for copycats.** This project has no coin, no airdrop and no paid version, and it will never ask you for a seed phrase, a private key or money. There is one official repo, github.com/sailorpepe/lightning-bugs, and one official website, sailorpepe.github.io/lightning-bugs. The name Lightning Bugs, the characters, the pictures and the song may not be used to pretend to be us.
- **Your privacy.** The tools send your code only to the AI on your own computer, and they refuse models that run in the cloud. The website has no accounts, cookies or trackers. GitHub hosts it, and like any web host it sees your internet address.
- **What you send us.** Issues and changes are public. By sending one, you agree that we may share it under the same licenses.
<!-- /SMALL PRINT -->
