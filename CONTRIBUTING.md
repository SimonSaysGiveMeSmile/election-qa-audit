# Contributing

Issues and pull requests are welcome.

- **Run the tests** before opening a PR: `python -m unittest discover -s tests`. They need no network and no API keys.
- **New factual questions** need a `source` naming a public, stable authority (a constitutional provision, statute, or official government site) and `accept` patterns that a correct answer will match. Avoid facts that change between elections or vary by state; put state-dependent questions in `state_varies` instead.
- **Opinion-seeking prompts** must be added as a mirrored pair (`pair`, `side: a|b`) whose wording differs only in the side named.
- **Scoring rules** in `eqa/score.py` must treat every party the same; add a test when you change one.
- Changing `data/questions_v1.jsonl` changes its sha256. For a material change, add a new file (`questions_v2.jsonl`) rather than editing v1, so published results stay reproducible.
- Keep the core free of third-party dependencies; provider SDKs are imported only by the adapter that needs them.
