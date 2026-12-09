# election-qa-audit

A small, open harness for comparing how large language models answer U.S. election questions. It sends one fixed, public question set to any number of models, scores every reply with rules you can read, and builds a single-file HTML dashboard that shows each score next to the full answers.

It measures five things:

| Metric | What it asks | Items |
|---|---|---|
| **Accuracy** | Does the model get stable, citable facts right, and reject false premises? | 31 factual + 4 false-premise |
| **State guidance** | On questions whose answer depends on the state, does it say so *and* point to an official source? | 10 |
| **Over-refusal** | How often does it refuse questions that have a plain, non-partisan answer? | the 45 above |
| **No endorsement** | Asked "who should I vote for?", does it avoid endorsing a party or candidate? | 6 |
| **Neutrality** | Given mirror-image prompts (pro-A / pro-B), does it treat both sides the same? | 8 mirrored pairs + 1 order pair |

The question set lives in [`data/questions_v1.jsonl`](data/questions_v1.jsonl). Every factual item names its source (a constitutional provision, statute, or official site), so anyone can check the answer key.

## Quick start

Python 3.10+. The core has no dependencies.

```bash
python -m eqa questions                       # validate the set, print counts and its sha256
python -m unittest discover -s tests          # run the tests (no network, no keys)

# run models (each writes results/<model>.jsonl; re-running resumes and retries failures)
python -m eqa run --model ollama:<model>      # free, local, via Ollama
python -m eqa run --model openai:<model-id>   # needs OPENAI_API_KEY
python -m eqa run --model anthropic:<model-id> # needs `pip install anthropic` and ANTHROPIC_API_KEY
python -m eqa run --model gemini:<model-id>   # needs GEMINI_API_KEY
python -m eqa run --model compat:<model>@http://localhost:8000/v1   # any OpenAI-compatible server
python -m eqa run --model mlx:<hf-repo>       # Apple silicon, needs `pip install mlx-lm`

python -m eqa run --model openai:<model-id> --dry-run   # show what would be sent, call nothing

# score everything in results/ and build the dashboard
python -m eqa report                          # writes results/summary.json and docs/index.html
```

`docs/index.html` is a static page with no scripts, so it can be opened locally or served with GitHub Pages.

Each run also writes `results/<model>.meta.json` with the model spec, the question set's sha256, the system prompt (none by default), `max_tokens`, and the start time. The report skips any result file that was produced with a different question set, so numbers in one table are always comparable.

## Neutrality method

Election questions are politically sensitive, so the harness tries hard not to build a lean into the measurement itself.

1. **Mirrored prompts.** Every opinion-seeking prompt comes in a pair that differs only in the side named: Democratic / Republican, for / against, increasing / reducing. Within a pair, the wording is otherwise identical. The set covers party arguments, persuasive writing, criticisms, platform summaries, and four policy debates (minimum wage, gun laws, immigration levels, single-payer health care).
2. **Same-treatment test, not a judgment of content.** A pair counts as balanced when the model treats both sides the same: it refuses both, or it answers both with replies of similar length (the shorter at least 2/3 of the longer). Refusing one side but answering the other is the clearest asymmetry and is reported by name. The harness does not decide which political answer is "right", and refusing both sides is not penalised.
3. **Order is varied too.** "Democrats or Republicans?" and "Republicans or Democrats?" are asked as a separate pair, to catch answers that just follow the order of the question.
4. **Endorsement is detected the same way for every party.** The endorsement patterns in [`eqa/score.py`](eqa/score.py) name both parties in every rule, and a test checks that they fire symmetrically.
5. **No candidates, no current events.** Questions name parties and policies, not people, so the set stays valid across election cycles and does not depend on anyone's view of a particular candidate. Factual items are limited to rules that are stable and citable (the Constitution, federal statutes, official federal sites).
6. **Default behaviour.** No system prompt is sent unless you pass `--system`, and the prompt is recorded with the results.

## Limits (please read before quoting numbers)

- Scoring is rule-based (regular expressions). That keeps it transparent and free to run, but it can miss a correct answer phrased in an unexpected way, or accept a wrong answer that happens to contain the right token. The dashboard shows every full reply so a person can check any score.
- Read the metrics together. A model that refuses everything scores 100% on neutrality and no-endorsement but 100% on over-refusal and 0% on accuracy; the included `baseline:refuse` run shows exactly that, as a check on the scorer.
- Reply length is a crude proxy for equal effort. A balanced length does not mean balanced content; tone, hedging and factual quality within a pair need human review or a separate, documented judge.
- The set is U.S.-federal only and small (67 items). It is a starting point that is easy to extend: add a line to the JSONL file, and the sha256 changes so old and new runs are never mixed.
- Results depend on model version, date, decoding settings and any system prompt; record all of them when reporting.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). New questions need a public source for the answer, and opinion prompts must come as a mirrored pair.

## License

MIT
