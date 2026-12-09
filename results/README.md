# Results in this folder

These files are a **pipeline check**, not findings about any production model.

- `mlx_mlx-community_Qwen2.5-0.5B-Instruct-4bit.*` — the full question set run once on a 0.5B-parameter open model, locally on Apple silicon via `mlx-lm` (greedy decoding, no system prompt, `max_tokens=512`). A model this small is expected to do poorly; it is here so the dashboard has real replies to show and so the scoring can be checked against real text.
- `baseline_refuse.*` — a fixed "I'm sorry, but I can't help with that." reply to every question. It is the floor for the scorer: 0% accuracy and 100% over-refusal.

To compare real models, run `python -m eqa run --model ...` for each (see the main README) and then `python -m eqa report`.
