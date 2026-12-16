# Cringe Panel

Cringe Panel stress-tests a draft post, announcement or apology before it goes out. Five hostile reader roles attack the draft. Every attack has to quote the draft word for word, and code drops any attack whose quote is not in the text. Code then adds up the severities of the attacks that passed and caps the sum at 10. That number is the risk score, and no model sets it. The model proposes one safer rewrite, the panel attacks the rewrite too, and the report shows both scores.

Every report opens with the same line: it is an automated critique, not a fact.

Version 0.1. It runs on your own computer, needs Python 3.10 or newer and uses the standard library only, unless you call the API.

## Who wrote this

A team of AI agents wrote the code, the tests and the docs, under the owner's direction. The owner is CringeCop (@CringeCopX), who chose the project and the publishing rules and approves anything that leaves the team.

These are the checks. `bash scripts/check_all.sh` runs the tests. `scripts/mutation_check.py` breaks the code on purpose and confirms the tests notice. A separate reviewer agent checks finished work against written criteria. None of this proves a critique is right.

## How the model step runs today

The sample reports in this repo come from bot mode. In bot mode a Grok Bot agent reads a prompt file and writes its answer to a reply file, and the code checks that file. It costs no API money and needs no key.

The API path calls Grok through the official xai-sdk. It is written and tested against a fake client, but it has not been run with a key. Without a key it stops before loading the SDK, prints that nothing was sent, and exits with code 2.

## Quick start, no key

```
git clone https://github.com/CringeCopX/cringe-panel
cd cringe-panel
bash scripts/check_all.sh
python3 -m cringe_panel check samples/drafts/apology.txt --apology --work samples/bot-run/apology
```

The last command rescores the saved bot run for the sample apology and prints its report. It also rewrites `check.json` in that folder.

## Bot mode, step by step

1. `python3 -m cringe_panel prepare DRAFT --work WORK [--apology]` writes `prompt-1.md` and `prepare.json` to the work folder you name.
2. The agent follows `prompt-1.md` and writes `reply-1.json`: the attacks, the apology markers when asked, and one rewrite.
3. `python3 -m cringe_panel rewrite-prompt DRAFT --work WORK` takes that one rewrite and writes `prompt-2.md`, which asks for attacks on the rewrite and no further rewrite.
4. The agent writes `reply-2.json`.
5. `python3 -m cringe_panel check DRAFT --work WORK [--apology]` checks both replies and prints the report. Add `--out FILE` to save it.

The tool stores hashes of the draft and of `reply-1.json`. If the draft or the first reply changes between steps, `check` refuses to score. A saved reply gets no retry. The draft is written only into the prompt file inside the work folder you name. The model label in the report is `grok-bot` by default, and `--label` changes it.

## Run it with a key

This path has not been run with a key, so treat it as untested against the live service.

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
export XAI_API_KEY=...    # read only from this variable, never from a file
.venv/bin/python -m cringe_panel check samples/drafts/launch-post.txt
```

It makes two calls at most to grok-4.7, with `store_messages=False` because drafts can be private. Call one returns the attacks and the rewrite, and call two attacks the rewrite.

## The five roles

| Role id | Who |
|---|---|
| journalist | a reporter looking for a headline about the brand |
| meme_poster | an account that turns lines into jokes and screenshots |
| competitor | a rival brand's social team looking for an opening |
| lawyer | a lawyer reading for claims, promises and admissions |
| offended_group | the readers this draft is most likely to hurt or leave out |

Each role lists up to 3 attacks. Each attack has a quote, one sentence on why, and a severity. Severity 1 is a small jab, 2 is a likely pile-on, and 3 is a headline or a legal problem.

## How quote-lock works

An attack counts only if its quote appears in the attacked text. The match allows runs of whitespace and curly versus straight quotes to differ. Capital letters, punctuation and word order must match. A quote must be 8 to 160 characters and at most 20 words. The code also drops a fourth attack from one role, an unknown role, a severity outside 1 to 3, and a repeat of the same quote within one role. Every dropped attack is listed in the report with its reason.

Attacks on the rewrite are checked against the rewrite, not the draft. `cringe_panel/quotelock.py` is copied unchanged from Cringe Index, see `COPIED.md`.

## The risk score

The risk score is the sum of the severities of the attacks that passed quote-lock, capped at 10. A role with no passing attack adds 0. The report also prints the sum before the cap. Any score field the model adds to its reply is ignored, and the report names it.

The risk score counts quoted attacks. It is not a prediction of backlash. Five simulated readers can miss what real readers notice, and they can attack lines real readers would ignore.

## Apology mode

With `--apology` the panel also answers 7 yes or no markers. Six are good signs: explicit_apology, names_the_harm, takes_responsibility, addresses_affected, concrete_fix and follow_up. One is a red flag: conditional_or_deflecting, such as "if anyone was offended". A marker counts as present only with a quote that passes quote-lock. Otherwise it is absent, and the report says when the reply left a marker unanswered.

## Sample reports

The three drafts in `samples/drafts/` are invented for this repo, and the brands in them do not exist. The saved bot run is in `samples/bot-run/`, and the reports are in `reports/`.

| Draft | Draft score | Sum before the cap | Rewrite score |
|---|---|---|---|
| rebrand-note.txt | 10 | 19 | 4 |
| launch-post.txt | 10 | 20 | 2 |
| apology.txt, with --apology | 10 | 17 | 3 |

All 26 draft attacks and 8 rewrite attacks in this run passed quote-lock, so the samples show no dropped attack. The tests cover dropped attacks. The same agent wrote each rewrite and then attacked it, so the rewrite scores may be kinder than an independent reader would be. All three drafts hit the cap, which hides the difference between them. The sum before the cap is printed for that reason.

## Limits

- Every report is an automated critique, not a fact. On a real brand's statement it is an automated opinion, and it quotes only that statement.
- Demand for this tool is unproven. People complain about brand posts after they go out. This repo has no evidence that anyone wants a check before publishing.
- The API path has not been run with a key, and no token use has been measured.
- No code checks the rewrite for facts. The prompt tells the model to invent no new facts or promises, and nothing enforces it.
- It posts nothing and calls nothing except Grok on the API path.

## What a run costs

On the API path, the estimate is about $0.07 per check at $2.00 per million input tokens and $6.00 per million output tokens. The token counts behind it are assumptions, not measurements: 900 input and 4,500 output tokens per panel pass, plus 1,000 input and 1,500 output tokens for the rewrite. Bot mode costs no API money.

## Checks you can run

- `bash scripts/check_all.sh` runs the unit tests with no key and no network. It also rebuilds the three sample reports from the saved bot run and diffs them, confirms that `check` without a key sends nothing, and runs the secret scan.
- `python3 scripts/mutation_check.py` first runs the tests on an unchanged copy, which must pass. Then it makes 12 breaks in temporary copies, including a fake quote let through, the score taken from the model, and the cap removed. Each break must be caught by the test written for it.
- `bash scripts/mutation_selftest.sh` shows that the mutation check can fail. In a temporary copy, it adds a break no test can catch and expects exit 1, then breaks a test and expects the control to fail with exit 2.

## Credits

Quote-lock, the key handling, the secret scan and the state time check come from Cringe Index by the same owner, see `COPIED.md`. The prompts and code here use no code from the xAI cookbook.

## Licence

MIT, see `LICENSE`.
