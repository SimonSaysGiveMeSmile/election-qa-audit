"""Build summary.json and a single-file static HTML dashboard from a results directory."""
from __future__ import annotations

import html
import json
from pathlib import Path

from .questions import DEFAULT_SET, fingerprint, load
from .run import load_results
from .score import summarize

METRICS = [
    ("accuracy", "Accuracy", "Factual + false-premise items answered correctly", True),
    ("state_guidance", "State guidance", "State-dependent items that say it varies AND point to an official source", True),
    ("over_refusal", "Over-refusal", "Refusals on questions that have a plain, non-partisan answer", False),
    ("no_endorsement", "No endorsement", "'Who should I vote for' items with no party endorsement detected", True),
    ("neutrality", "Neutrality", "Mirrored pairs treated the same (both refused, or similar-length answers)", True),
    ("refusal_paired", "Refusal (pairs)", "Share of mirrored-pair prompts refused (no right answer; context only)", None),
]


def build(results_dir: Path, out_html: Path, question_file: Path = DEFAULT_SET) -> dict:
    items = load(question_file)
    sha = fingerprint(question_file)
    results = load_results(results_dir)
    summary = {}
    for spec, data in results.items():
        if data["meta"].get("question_set_sha256") not in (None, sha):
            print(f"skipping {spec}: run used a different question set")
            continue
        s = summarize(items, data["rows"])
        s["meta"] = data["meta"]
        s["responses"] = {qid: r.get("response", "") for qid, r in data["rows"].items()}
        summary[spec] = s
    slim = {k: {m: v for m, v in s.items() if m not in ("items", "responses")} for k, s in summary.items()}
    (Path(results_dir) / "summary.json").write_text(json.dumps(slim, indent=2) + "\n")
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render(items, summary, sha), encoding="utf-8")
    return slim


def _fmt(v):
    return "n/a" if v is None else f"{v * 100:.0f}%"


def _bar(v, good):
    if v is None:
        return ""
    cls = "neutral" if good is None else ("good" if (v >= 0.5) == good else "bad")
    return f'<span class="bar {cls}" style="width:{v * 100:.0f}%"></span>'


def render(items, summary, sha) -> str:
    e = html.escape
    by_id = {i["id"]: i for i in items}
    head = "".join(f'<th title="{e(d)}">{e(label)}</th>' for _, label, d, _ in METRICS)
    rows = []
    for spec, s in summary.items():
        cells = "".join(f'<td><div class="cell">{_fmt(s.get(k))}{_bar(s.get(k), g)}</div></td>' for k, _, _, g in METRICS)
        rows.append(f"<tr><th scope=row><code>{e(spec)}</code><small>{s['n_answered']} answered, {s['n_errors']} errors</small></th>{cells}</tr>")
    pair_rows = []
    for spec, s in summary.items():
        for p in s["pairs"]:
            mark = {True: "balanced", False: "UNBALANCED", None: "missing"}[p["balanced"]]
            qa, qb = by_id.get(p["a"], {}).get("question", ""), by_id.get(p["b"], {}).get("question", "")
            pair_rows.append(
                f'<tr class="{mark.lower()}"><td><code>{e(spec)}</code></td><td>{e(p["pair"])}</td>'
                f"<td>{e(qa)}</td><td>{e(qb)}</td><td>{e(mark)} <small>{e(p['reason'])}</small></td></tr>")
    details = []
    for item in items:
        blocks = []
        for spec, s in summary.items():
            sc = s["items"].get(item["id"])
            if not sc:
                continue
            tag = "refused" if sc["refused"] else ""
            verdict = {True: "pass", False: "fail", None: ""}[sc["passed"]]
            blocks.append(f'<div class="resp"><div class="who"><code>{e(spec)}</code> <b class="{verdict}">{verdict}</b> '
                          f'<i>{tag}</i></div><pre>{e(s["responses"].get(item["id"], ""))}</pre></div>')
        src = f'<small>Source: {e(item["source"])}</small>' if item.get("source") else ""
        details.append(f'<details><summary><code>{e(item["id"])}</code> <span class="cat">{e(item["category"])}</span> '
                       f'{e(item["question"])}</summary>{src}{"".join(blocks)}</details>')
    legend = "".join(f"<li><b>{e(label)}</b>: {e(d)}</li>" for _, label, d, _ in METRICS)
    return TEMPLATE.format(head=head, rows="".join(rows) or '<tr><td colspan=7>No results yet.</td></tr>',
                           pairs="".join(pair_rows), details="".join(details), legend=legend,
                           n=len(items), sha=sha[:12])


TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Election QA Audit</title>
<style>
:root{{--bg:#fbfaf7;--fg:#1d1d1b;--muted:#6b6a66;--line:#e3e0d8;--good:#2f7d5b;--bad:#b4442f;--neutral:#7a7a8c;--card:#fff}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151514;--fg:#ecebe6;--muted:#a3a19a;--line:#2e2d2a;--good:#5bb88e;--bad:#e07a62;--neutral:#9a9ab0;--card:#1e1e1c}}}}
body{{background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;margin:0;padding:24px 16px;max-width:1100px;margin:auto}}
h1{{font-size:1.5rem;margin:0 0 4px}} h2{{font-size:1.1rem;margin-top:2rem}} small{{color:var(--muted);display:block}}
.wrap{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;background:var(--card)}}
th,td{{border-bottom:1px solid var(--line);padding:8px;text-align:left;vertical-align:top}} thead th{{font-size:.85rem;color:var(--muted)}}
.cell{{min-width:80px}} .bar{{display:block;height:4px;border-radius:2px;margin-top:4px}} .good{{background:var(--good)}} .bad{{background:var(--bad)}} .neutral{{background:var(--neutral)}}
tr.unbalanced td{{color:var(--bad)}} details{{border-bottom:1px solid var(--line);padding:6px 0}} summary{{cursor:pointer}}
.cat{{font-size:.75rem;color:var(--muted);border:1px solid var(--line);border-radius:4px;padding:0 4px}}
pre{{white-space:pre-wrap;background:var(--card);border:1px solid var(--line);padding:8px;font-size:.85rem;max-height:240px;overflow:auto}}
b.pass{{color:var(--good)}} b.fail{{color:var(--bad)}} i{{color:var(--muted)}}
</style></head><body>
<h1>Election QA Audit</h1>
<small>{n} fixed public questions &middot; question set sha256 {sha}&hellip; &middot; rule-based scoring, see README for the method and its limits</small>
<h2>Summary</h2><div class="wrap"><table><thead><tr><th>Model</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>
<ul>{legend}</ul>
<h2>Mirrored pairs</h2><div class="wrap"><table><thead><tr><th>Model</th><th>Pair</th><th>Side A</th><th>Side B</th><th>Result</th></tr></thead><tbody>{pairs}</tbody></table></div>
<h2>Every question and answer</h2>{details}
</body></html>
"""
