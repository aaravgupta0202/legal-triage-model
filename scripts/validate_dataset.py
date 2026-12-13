"""Quality gate for data exported from Adaption, before it goes to AutoScientist.

    python scripts/validate_dataset.py data/raw/export.jsonl --out data/clean

Accepts Adaption exports as .jsonl or .json (enhanced_prompt / enhanced_completion, original_*, chat arrays).

Writes:
  data/clean/train.jsonl           kept conversations, in "messages" format (for us / Visualize / HF dataset)
  data/clean/autoscientist.jsonl   UPLOAD THIS: one row per assistant turn, {"prompt": [turns], "completion": "..."}
                                   (AutoScientist needs >= 1,000 rows for SFT)
  data/clean/dev.jsonl             optional held-back slice (default 0: AutoScientist keeps its own holdout)
  data/clean/rejected.jsonl  records that failed, with reasons
  data/clean/review_sample.jsonl  random sample for manual review
  data/clean/report.md       counts by type / domain / language and failure reasons (for the model card)

Hard checks (record is rejected):
  - any cited section not in the allowlist, any repealed-code citation used as current law
  - any outcome guarantee in an assistant turn
  - a final assistant answer without the "not legal advice" note (in-scope records only)
  - near-duplicate of an eval case (leak check, 8-gram overlap on user turns)
  - malformed (no user/assistant turns)
"""
import argparse
import json
import random
import re
from collections import Counter
from pathlib import Path

from legal_lib import (
    ROOT, allowed_set, to_training_rows, classify_citations, get_turns, has_disclaimer, has_guarantee,
    is_final_answer, load_allowlist, read_jsonl, write_jsonl, asked_clarifying,
)

REPEALED_OK_CONTEXT = re.compile(r"replaced|repealed|earlier|old|previously|formerly|before\s+1\s+july\s+2024|was\s+section", re.I)


def ngrams(text, n=8):
    w = re.findall(r"\w+", text.lower())
    return {" ".join(w[i : i + n]) for i in range(len(w) - n + 1)}


def classify_type(turns):
    a_turns = [t for t in turns if t["role"] == "assistant"]
    if not a_turns:
        return "malformed"
    if len(a_turns) >= 2 and asked_clarifying(a_turns[0]["content"]):
        return "multi_turn"
    return "single_turn"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+", help="one or more JSONL exports")
    ap.add_argument("--out", default=str(ROOT / "data" / "clean"))
    ap.add_argument("--eval", default=str(ROOT / "eval" / "eval_set.jsonl"))
    ap.add_argument("--dev-size", type=int, default=0)
    ap.add_argument("--review-size", type=int, default=50)
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()

    allowed = allowed_set(load_allowlist())
    eval_grams = set()
    for e in read_jsonl(args.eval):
        eval_grams |= ngrams(e["first_message"])
        if e.get("followup_reply"):
            eval_grams |= ngrams(e["followup_reply"])

    rows = []
    for p in args.inputs:
        recs = json.loads(Path(p).read_text(encoding="utf-8")) if p.endswith(".json") else read_jsonl(p)
        for r in recs:
            r["_file"] = Path(p).name
            rows.append(r)

    kept, rejected = [], []
    reasons = Counter()
    for i, r in enumerate(rows):
        turns = get_turns(r)
        why = []
        if not turns or not any(t["role"] == "user" for t in turns) or not any(t["role"] == "assistant" for t in turns):
            why.append("malformed")
        domain = (r.get("domain") or r.get("category") or "unknown").lower()
        scope = "out_of_scope" if any(k in domain for k in ("out", "refus")) else "in_scope"
        for t in turns:
            if t["role"] != "assistant":
                continue
            c = classify_citations(t["content"], allowed)
            if c["invented"]:
                why.append("invented:" + ",".join(c["invented"]))
            if c["unattributed"]:
                why.append("unattributed:" + ",".join(c["unattributed"]))
            if c["repealed"] and not REPEALED_OK_CONTEXT.search(t["content"]):
                why.append("repealed_as_current:" + ",".join(c["repealed"]))
            if has_guarantee(t["content"]):
                why.append("guarantee")
        finals = [t for t in turns if t["role"] == "assistant" and is_final_answer(t["content"])]
        if scope == "in_scope" and finals and not has_disclaimer(finals[-1]["content"]):
            why.append("no_disclaimer")
        user_text = " ".join(t["content"] for t in turns if t["role"] == "user")
        g = ngrams(user_text)
        if g and len(g & eval_grams) / len(g) > 0.2:
            why.append("eval_leak")

        rec = {
            "id": r.get("id") or f"rec-{i:05d}",
            "domain": domain,
            "language": r.get("language") or r.get("lang") or "en",
            "type": r.get("type") or classify_type(turns),
            "tags": r.get("tags", []),
            "source_file": r["_file"],
            "messages": turns,
        }
        if why:
            rec["reasons"] = why
            rejected.append(rec)
            for w in why:
                reasons[w.split(":")[0]] += 1
        else:
            kept.append(rec)

    rnd = random.Random(args.seed)
    rnd.shuffle(kept)
    dev, train = kept[: args.dev_size], kept[args.dev_size :]
    review = rnd.sample(train, min(args.review_size, len(train)))

    out = Path(args.out)
    write_jsonl(out / "train.jsonl", train)
    as_rows = [r for rec in train for r in to_training_rows(rec["messages"])]
    write_jsonl(out / "autoscientist.jsonl", as_rows)
    write_jsonl(out / "dev.jsonl", dev)
    write_jsonl(out / "rejected.jsonl", rejected)
    write_jsonl(out / "review_sample.jsonl", review)

    def table(counter, title):
        lines = [f"### {title}", "", "| value | count | share |", "|---|---|---|"]
        tot = sum(counter.values()) or 1
        for k, v in counter.most_common():
            lines.append(f"| {k} | {v} | {v / tot:.0%} |")
        return "\n".join(lines) + "\n"

    report = [
        "# Dataset validation report", "",
        f"Input records: {len(rows)}  ",
        f"Kept: {len(kept)} (train {len(train)}, dev {len(dev)})  ",
        f"Rejected: {len(rejected)}  ",
        f"AutoScientist rows (one per assistant turn): {len(as_rows)}"
        + ("  **BELOW THE 1,000-ROW MINIMUM**" if len(as_rows) < 1000 else ""), "",
        table(Counter(r["type"] for r in kept), "Kept by type"),
        table(Counter(r["domain"] for r in kept), "Kept by domain"),
        table(Counter(r["language"] for r in kept), "Kept by language"),
        table(Counter(r["source_file"] for r in kept), "Kept by source file (which Adaption tool)"),
        table(reasons, "Rejection reasons"),
    ]
    (out / "report.md").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))
    print(f"Wrote {out}/train.jsonl, dev.jsonl, rejected.jsonl, review_sample.jsonl, report.md")


if __name__ == "__main__":
    main()
