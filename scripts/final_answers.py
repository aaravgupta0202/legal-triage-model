"""Write the assistant's final answer for each extended conversation with an Adaption-hosted chat model.

    python scripts/final_answers.py --limit 12      # pilot
    python scripts/final_answers.py                 # all conversations (resumes if interrupted)

Input : data/ext/conversations.jsonl   ({id, type, prompt: [user, assistant, user]})
Output: data/raw/final_answers.jsonl   ({id, domain, type, messages: [user, assistant, user, assistant]})
The system prompt is the Blueprint + final-answer rules + the verified citation sheet (pipeline.final_blueprint()).
"""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pipeline  # noqa: E402
from legal_lib import read_jsonl  # noqa: E402

MODEL = "gemma-4-31b-it"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default=str(ROOT / "data" / "raw" / "final_answers.jsonl"))
    args = ap.parse_args()
    from adaption import Adaption
    c = Adaption()
    system = pipeline.final_blueprint()
    convs = read_jsonl(ROOT / "data" / "ext" / "conversations.jsonl")
    out_path = Path(args.out)
    done = {r["id"] for r in read_jsonl(out_path)} if out_path.exists() else set()
    todo = [x for x in convs if x["id"] not in done]
    if args.limit:
        todo = todo[: args.limit]

    def work(x):
        for attempt in range(4):
            try:
                r = c.chat.completions.create(model=MODEL, temperature=0.3, max_tokens=1000,
                                              messages=[{"role": "system", "content": system}] + x["prompt"])
                text = (r.choices[0].message.content or "").strip()
                if text:
                    return x, text, r.usage.total_tokens if r.usage else 0
            except Exception as e:  # rate limit / transient
                err = repr(e)[:120]
        return x, None, 0

    n = tokens = 0
    with ThreadPoolExecutor(args.workers) as ex, out_path.open("a", encoding="utf-8") as f:
        for x, text, tok in ex.map(work, todo):
            if text is None:
                print("failed", x["id"])
                continue
            rec = {"id": x["id"], "domain": "consumer" if x["type"].startswith("consumer") else "fraud",
                   "type": "multi_turn_final", "messages": x["prompt"] + [{"role": "assistant", "content": text}]}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            n += 1
            tokens += tok
    print(f"wrote {n} final answers to {out_path} (tokens: {tokens})")


if __name__ == "__main__":
    main()
