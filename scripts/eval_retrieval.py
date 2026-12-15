"""How often does the retriever surface the provisions and forums an eval case needs?

    python scripts/eval_retrieval.py            # recall@5 and recall@8, split by case parity
    python scripts/eval_retrieval.py --misses   # list what was missed

Expansion rules in app/legal_triage.py were tuned on the TUNE half (odd-numbered cases) only; report the HELD half.
Per case: hit = fraction of the case's relevant citations / forums found in the top-k cards.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "scripts"))

from legal_lib import read_jsonl  # noqa: E402
from legal_triage import Retriever, route  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--misses", action="store_true")
    ap.add_argument("--split", choices=["tune", "held", "all"], default="all")
    a = ap.parse_args()
    r = Retriever()
    cases = [c for c in read_jsonl(ROOT / "eval" / "eval_set.jsonl") if c["slice"] in ("consumer", "fraud")]
    out = {}
    for name, sel in (("tune", lambda i: i % 2 == 0), ("held", lambda i: i % 2 == 1)):
        part = [c for i, c in enumerate(cases) if sel(i)]
        row = {}
        for k in (0, 6):
            any_hit = full = chars = 0
            frac = 0.0
            fr_frac = 0.0
            for c in part:
                sel = r.select(c["first_message"], k)
                ids = {x["id"] for x in sel}
                chars += sum(len(x["text"]) for x in sel)
                need = set(c.get("relevant_citations", []))
                forums = {f"forum:{f}" for f in c.get("forums", [])}
                got = need & ids
                if got:
                    any_hit += 1
                if need and got == need:
                    full += 1
                frac += len(got) / len(need) if need else 1
                fr_frac += len(forums & ids) / len(forums) if forums else 1
                if a.misses and k == 6 and (need - ids):
                    print(f"[{name}] {c['id']} missed {sorted(need - ids)}  routed: {route(c['first_message'])}")
            n = len(part)
            row[k] = (any_hit / n, full / n, frac / n, fr_frac / n, chars / n)
        out[name] = (len(part), row)
    print("split  n  extra  >=1 relevant  all relevant  mean recall  forum recall  avg chars")
    for name, (n, row) in out.items():
        for k, (a1, al, mr, fr, ch) in row.items():
            print(f"{name:<5} {n:>3}  {k}   {a1:>6.0%}       {al:>6.0%}      {mr:>6.0%}       {fr:>6.0%}      {ch:>6.0f}")


if __name__ == "__main__":
    main()
