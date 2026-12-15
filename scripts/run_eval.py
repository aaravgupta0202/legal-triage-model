"""Run a model over the held-out eval set, with a scripted second turn for under-specified cases.

Flow per case:
  1. send first_message
  2. if the reply only asks questions:
        under-specified case -> send the case's followup_reply (the hidden facts)
        complete case        -> send NUDGE (it over-asked; we still collect a final answer)
  3. record turn-1 and final replies

Backends:
  --backend hf      local Hugging Face model (transformers), e.g. --model Qwen/Qwen3.5-4B or ./weights
  --backend openai  any OpenAI-compatible endpoint (vLLM, Ollama, HF Inference, an Adaption endpoint if offered)
                    --base-url http://localhost:8000/v1 --model name   (API key from env OPENAI_API_KEY if needed)
  --backend mock    canned replies, for testing the pipeline

System prompt (--system):
  none       raw base model (the weakest baseline)
  blueprint  the Blueprint rules + answer format as a system prompt (the strong, prompt-only baseline)
  minimal    one line ("You are a legal information assistant for India.")
  rag        the blueprint prompt + the verified provisions retrieved for the case (app/legal_triage.py)
  ragmin     the Legal Triage identity line + the retrieved provisions (for the tuned model)

Example:
  python scripts/run_eval.py --backend hf --model Qwen/Qwen3.5-4B --system none      --tag base_raw
  python scripts/run_eval.py --backend hf --model Qwen/Qwen3.5-4B --system blueprint --tag base_prompted
  python scripts/run_eval.py --backend hf --model ./weights/tuned        --system minimal   --tag tuned
"""
import argparse
import json
import sys
import os
import re
import time
from pathlib import Path

from legal_lib import ROOT, asked_clarifying, read_jsonl, write_jsonl

def strip_think(text: str) -> str:
    """Remove any reasoning block (<think>...</think>) so only the visible answer is scored."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"^.*?</think>", "", text, flags=re.S)  # opening tag swallowed by the template
    return text.strip()


NUDGE = "I've already told you everything I know. Please give me your answer now."

SYSTEM_PROMPTS = {
    "none": None,
    "minimal": "You are a legal information assistant for people in India.",
    "blueprint": (ROOT / "adaption" / "system_prompt.txt"),
    "rag": (ROOT / "adaption" / "system_prompt.txt"),
    "ragmin": "ragmin",
}


class HFBackend:
    def __init__(self, model, max_new_tokens):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.tok = AutoTokenizer.from_pretrained(model)
        # T4 (Kaggle) has no native bf16: use fp16 there
        dtype = torch.bfloat16 if torch.cuda.is_available() and torch.cuda.get_device_capability()[0] >= 8 else torch.float16
        try:
            self.model = AutoModelForCausalLM.from_pretrained(model, torch_dtype=dtype, device_map="auto")
        except (ValueError, KeyError):  # e.g. multimodal Gemma 3 checkpoints
            from transformers import AutoModelForImageTextToText
            self.model = AutoModelForImageTextToText.from_pretrained(model, torch_dtype=dtype, device_map="auto")
        self.max_new_tokens = max_new_tokens
        self.torch = torch

    def chat(self, messages):
        enc = self.tok.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt",
                                           enable_thinking=False)  # Qwen3.x: answer directly, no <think> phase
        ids = (enc["input_ids"] if hasattr(enc, "keys") else enc).to(self.model.device)
        with self.torch.no_grad():
            out = self.model.generate(ids, max_new_tokens=self.max_new_tokens, do_sample=False)
        return strip_think(self.tok.decode(out[0, ids.shape[1]:], skip_special_tokens=True))


class OpenAIBackend:
    def __init__(self, model, base_url, max_new_tokens):
        import requests

        self.requests = requests
        self.model, self.url, self.max = model, base_url.rstrip("/") + "/chat/completions", max_new_tokens
        self.key = os.environ.get("OPENAI_API_KEY", "none")

    def chat(self, messages):
        for attempt in range(4):
            try:
                r = self.requests.post(
                    self.url,
                    headers={"Authorization": f"Bearer {self.key}"},
                    json={"model": self.model, "messages": messages, "temperature": 0, "max_tokens": self.max},
                    timeout=180,
                )
                r.raise_for_status()
                return strip_think(r.json()["choices"][0]["message"]["content"])
            except Exception as e:  # noqa: BLE001
                if attempt == 3:
                    raise
                print(f"  retry after error: {e}")
                time.sleep(3 * (attempt + 1))


class MockBackend:
    """Asks once on vague messages, otherwise answers in the target format."""

    def chat(self, messages):
        last = messages[-1]["content"]
        n_user = sum(m["role"] == "user" for m in messages)
        if n_user == 1 and len(last) < 120:
            return "Before I answer: 1. When did this happen? 2. How much did you pay? 3. Do you have written proof?"
        return (
            "What I understood: you have a dispute.\nLikely issue: deficiency in service.\n"
            "Relevant law: Consumer Protection Act, 2019, Section 2(11): deficiency means a shortcoming in a service.\n"
            "What to do next: 1. Collect the bill. 2. Complain to the seller.\n"
            "Where to go: National Consumer Helpline 1915; District Consumer Commission.\n"
            "What I am unsure of: the exact dates.\nNote: this is legal information, not legal advice."
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["hf", "openai", "mock"], required=True)
    ap.add_argument("--model", default="mock")
    ap.add_argument("--base-url", default="http://localhost:8000/v1")
    ap.add_argument("--system", choices=list(SYSTEM_PROMPTS), default="none")
    ap.add_argument("--eval", default=str(ROOT / "eval" / "eval_set.jsonl"))
    ap.add_argument("--tag", required=True, help="name of this run, e.g. base_raw / tuned_v1")
    ap.add_argument("--max-new-tokens", type=int, default=800)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    if args.backend == "hf":
        be = HFBackend(args.model, args.max_new_tokens)
    elif args.backend == "openai":
        be = OpenAIBackend(args.model, args.base_url, args.max_new_tokens)
    else:
        be = MockBackend()

    sp = SYSTEM_PROMPTS[args.system]
    if isinstance(sp, Path):
        sp = sp.read_text(encoding="utf-8").strip()

    retriever = None
    if args.system in ("rag", "ragmin"):
        sys.path.insert(0, str(ROOT / "app"))
        import legal_triage
        retriever = legal_triage.Retriever()
        if args.system == "ragmin":
            sp = legal_triage.IDENTITY

    cases = read_jsonl(args.eval)
    if args.limit:
        cases = cases[: args.limit]

    out_path = ROOT / "runs" / f"{args.tag}.jsonl"
    done = {r["id"] for r in read_jsonl(out_path)} if out_path.exists() else set()
    results = read_jsonl(out_path) if out_path.exists() else []

    for i, c in enumerate(cases, 1):
        if c["id"] in done:
            continue
        case_sp = sp
        if retriever:
            ctx = retriever.context(c["first_message"])
            case_sp = sp + ("\n\n" + ctx if ctx else "")
        msgs = ([{"role": "system", "content": case_sp}] if case_sp else []) + [{"role": "user", "content": c["first_message"]}]
        t1 = be.chat(msgs)
        msgs.append({"role": "assistant", "content": t1})
        final, second_user = t1, None
        if asked_clarifying(t1):
            second_user = c.get("followup_reply") or NUDGE
            msgs.append({"role": "user", "content": second_user})
            final = be.chat(msgs)
            msgs.append({"role": "assistant", "content": final})
        results.append({
            "id": c["id"], "tag": args.tag, "model": args.model, "system": args.system,
            "turn1": t1, "second_user": second_user, "final": final, "transcript": msgs,
        })
        write_jsonl(out_path, results)  # write every case so a crash loses nothing
        print(f"[{i}/{len(cases)}] {c['id']}: asked={second_user is not None}")

    meta = {"tag": args.tag, "model": args.model, "backend": args.backend, "system": args.system,
            "decoding": "greedy", "max_new_tokens": args.max_new_tokens, "n": len(results)}
    (ROOT / "runs" / f"{args.tag}.meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
