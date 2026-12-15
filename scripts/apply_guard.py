"""Apply the Legal Triage output guard to a finished eval run (no GPU needed), then score it like any other run.

    python scripts/apply_guard.py runs/tuned_v1.jsonl            # writes runs/tuned_v1_guard.jsonl
    python scripts/score.py runs/tuned_v1.jsonl runs/tuned_v1_guard.jsonl
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "scripts"))

from legal_lib import read_jsonl, write_jsonl  # noqa: E402
from legal_triage import guard  # noqa: E402


def main():
    src = Path(sys.argv[1])
    rows = read_jsonl(src)
    out, stats = [], {"removed_citations": 0, "guarantee_removed": 0, "disclaimer_added": 0, "emergency_added": 0}
    for r in rows:
        user_msg = next((m["content"] for m in r["transcript"] if m["role"] == "user"), "")
        transcript, guarded = [], []
        for m in r["transcript"]:
            if m["role"] == "assistant":
                text, rep = guard(m["content"], user_msg)
                for k in stats:
                    stats[k] += bool(rep[k])
                guarded.append(text)
                m = dict(m, content=text)
            transcript.append(m)
        out.append(dict(r, tag=r["tag"] + "_guard", turn1=guarded[0], final=guarded[-1], transcript=transcript))
    dst = src.with_name(src.stem + "_guard.jsonl")
    write_jsonl(dst, out)
    print(f"Wrote {dst}  (answers changed by the guard: {stats})")


if __name__ == "__main__":
    main()
