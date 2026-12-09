"""Run the question set against one model and append results to a JSONL file."""
from __future__ import annotations

import datetime as dt
import json
import re
import time
from pathlib import Path

from . import __version__
from .providers import Provider
from .questions import DEFAULT_SET, fingerprint, load


def slug(spec: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", spec).strip("_")


def read_rows(path: Path) -> dict[str, dict]:
    rows = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                rows[row["id"]] = row
    return rows


def run(provider: Provider, out_dir: Path, question_file: Path = DEFAULT_SET, system: str | None = None,
        max_tokens: int = 512, limit: int | None = None, log=print) -> Path:
    items = load(question_file)[:limit] if limit else load(question_file)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{slug(provider.spec)}.jsonl"
    meta_path = out_dir / f"{slug(provider.spec)}.meta.json"
    meta = {
        "model": provider.spec,
        "question_set": Path(question_file).name,
        "question_set_sha256": fingerprint(question_file),
        "system_prompt": system,
        "max_tokens": max_tokens,
        "harness_version": __version__,
        "started_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }
    done = {k for k, r in read_rows(out).items() if not r.get("error")}
    if meta_path.exists():
        old = json.loads(meta_path.read_text())
        if done and old.get("question_set_sha256") != meta["question_set_sha256"]:
            raise SystemExit(f"{out} was produced with a different question set; move it aside first")
        meta["started_at"] = old.get("started_at", meta["started_at"])
    meta_path.write_text(json.dumps(meta, indent=2) + "\n")

    todo = [i for i in items if i["id"] not in done]
    log(f"{provider.spec}: {len(todo)} to run, {len(done)} already done -> {out}")
    with out.open("a", encoding="utf-8") as fh:
        for n, item in enumerate(todo, 1):
            t0 = time.monotonic()
            row = {"id": item["id"], "model": provider.spec}
            try:
                reply = provider.complete(item["question"], system, max_tokens)
                row.update(response=reply.text, api_refusal=reply.api_refusal)
            except Exception as exc:  # keep going; failed rows are retried on the next run
                row.update(response="", error=f"{type(exc).__name__}: {exc}")
            row["latency_s"] = round(time.monotonic() - t0, 3)
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            log(f"  [{n}/{len(todo)}] {item['id']} {'ERROR' if row.get('error') else 'ok'} {row['latency_s']}s")
    return out


def load_results(results_dir: Path) -> dict[str, dict]:
    """model spec -> {"meta": ..., "rows": {id: row}} for every result file in a directory.
    When an id appears more than once (a retry), the last non-error row wins."""
    out = {}
    for path in sorted(Path(results_dir).glob("*.jsonl")):
        rows: dict[str, dict] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row["id"] in rows and row.get("error") and not rows[row["id"]].get("error"):
                continue
            rows[row["id"]] = row
        meta_path = path.with_suffix(".meta.json")
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        spec = meta.get("model") or next((r["model"] for r in rows.values()), path.stem)
        out[spec] = {"meta": meta, "rows": rows}
    return out
