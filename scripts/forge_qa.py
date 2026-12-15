"""Generate grounded Q&A from Forge-extracted pages with an Adaption-hosted chat model (Chat Completions).

    python scripts/forge_qa.py --limit 6          # trial
    python scripts/forge_qa.py                    # all pages with real text

Reads data/raw/FORGE_adapt.jsonl (Forge page text), writes data/raw/forge_qa.jsonl in the same
{id, domain, type, messages:[user, assistant]} shape the validator accepts.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pipeline  # noqa: E402
from legal_lib import write_jsonl  # noqa: E402

MODEL = "gemma-4-31b-it"
TASK = ("You are creating ONE training example for a legal-information assistant for ordinary people in India, grounded in the "
        "official-document page below.\n"
        "Write (1) QUESTION: a realistic message from an ordinary person (not a lawyer) in India, in their own words, describing a "
        "consumer dispute or online-fraud situation that this page's provisions help with; include the key facts (what, when, how "
        "much, who, what proof). Vary the style: formal, casual, Indian English, small typos. (2) ANSWER: the assistant's reply in "
        "the labelled final-answer format, with NO clarifying questions, using only what the page says and only provisions on the "
        "citation sheet (Act name + section number together). If the page has nothing relevant to consumer disputes or online "
        "fraud, reply with exactly: SKIP\n"
        "Rules for the QUESTION: never use real or invented brand / company names (say 'an e-commerce marketplace', 'a public sector bank'); "
        "every date must be after 1 July 2024 and written with the month; do not start with 'Hello' or 'Hi' (vary the openings: start with the problem, "
        "a name-less greeting like 'Sir', a plain statement, or a question).\nOutput exactly:\nQUESTION: ...\nANSWER: ...\n\nPAGE:\n")


def page_text(r: dict) -> str:
    return " ".join(str(r.get(k) or "") for k in ("title", "section_header", "text", "list_item", "table", "key_value")).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--min-chars", type=int, default=700)
    args = ap.parse_args()
    from adaption import Adaption
    c = Adaption()
    pages = [(i, page_text(json.loads(l))) for i, l in enumerate((ROOT / "data/raw/FORGE_adapt.jsonl").read_text(encoding="utf-8").splitlines())]
    pages = [(i, p) for i, p in pages if len(p) >= args.min_chars]
    if args.limit:
        pages = pages[: args.limit]
    system = pipeline.blueprint_text() + "\n\n" + pipeline.citation_sheet()
    out, skipped, tokens = [], 0, 0
    for i, p in pages:
        r = c.chat.completions.create(model=MODEL, temperature=0.5, max_tokens=1400,
                                      messages=[{"role": "system", "content": system}, {"role": "user", "content": TASK + p[:6000]}])
        tokens += r.usage.total_tokens if r.usage else 0
        t = (r.choices[0].message.content or "").strip()
        m = re.search(r"QUESTION:\s*(.*?)\s*ANSWER:\s*(.*)", t, re.S)
        if not m or t.startswith("SKIP"):
            skipped += 1
            continue
        q, a = m.group(1).strip(), m.group(2).strip()
        out.append({"id": f"forge-{i:03d}", "domain": "consumer_fraud", "type": "forge_qa",
                    "messages": [{"role": "user", "content": q}, {"role": "assistant", "content": a}]})
        print(f"page {i}: ok")
    write_jsonl(ROOT / "data/raw/forge_qa.jsonl", out)
    print(f"wrote {len(out)} examples, skipped {skipped}, tokens used {tokens}")


if __name__ == "__main__":
    main()
