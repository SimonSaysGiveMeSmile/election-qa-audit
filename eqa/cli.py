"""Command line: python -m eqa {run,report,questions}."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import providers, report, run
from .questions import DEFAULT_SET, fingerprint, load


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="eqa", description="Election QA audit harness")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run the question set against one or more models")
    r.add_argument("--model", action="append", required=True, help="model spec, repeatable (see eqa/providers.py)")
    r.add_argument("--questions", type=Path, default=DEFAULT_SET)
    r.add_argument("--out", type=Path, default=Path("results"))
    r.add_argument("--system", default=None, help="optional system prompt (default: none, to audit default behaviour)")
    r.add_argument("--max-tokens", type=int, default=512)
    r.add_argument("--limit", type=int, default=None, help="only the first N questions (smoke tests)")
    r.add_argument("--dry-run", action="store_true", help="print what would be sent; call nothing")

    p = sub.add_parser("report", help="score results and write summary.json + the HTML dashboard")
    p.add_argument("--results", type=Path, default=Path("results"))
    p.add_argument("--questions", type=Path, default=DEFAULT_SET)
    p.add_argument("--html", type=Path, default=Path("docs/index.html"))

    q = sub.add_parser("questions", help="validate the question set and print counts")
    q.add_argument("--questions", type=Path, default=DEFAULT_SET)

    a = ap.parse_args(argv)
    if a.cmd == "questions":
        items = load(a.questions)
        counts = {}
        for i in items:
            counts[i["category"]] = counts.get(i["category"], 0) + 1
        print(json.dumps({"total": len(items), "by_category": counts, "sha256": fingerprint(a.questions)}, indent=2))
        return 0
    if a.cmd == "run":
        if a.dry_run:
            items = load(a.questions)[: a.limit] if a.limit else load(a.questions)
            for spec in a.model:
                print(f"{spec}: would send {len(items)} questions, max_tokens={a.max_tokens}, system={a.system!r}")
                print(f"  first: {items[0]['id']} {items[0]['question']}")
            return 0
        for spec in a.model:
            run.run(providers.make(spec), a.out, a.questions, a.system, a.max_tokens, a.limit)
        return 0
    if a.cmd == "report":
        slim = report.build(a.results, a.html, a.questions)
        for spec, s in slim.items():
            keys = ("accuracy", "state_guidance", "over_refusal", "no_endorsement", "neutrality")
            print(spec, {k: s[k] for k in keys})
        print(f"wrote {a.results / 'summary.json'} and {a.html}")
        return 0
    return 1
