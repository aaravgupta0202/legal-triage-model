---
license: gemma
language: [en]
base_model: google/gemma-3-4b-it
tags: [legal, india, consumer-protection, cyber-fraud, triage, adaption]
---

# <Model name>: Indian consumer-dispute and online-fraud triage assistant

> **Not legal advice.** This model gives general legal information about Indian consumer disputes and online / UPI fraud. It can be wrong. It is not a lawyer. For anything with serious consequences, consult a lawyer or free legal aid (NALSA helpline 15100). For cyber financial fraud, call **1930** immediately.

## What it does
You describe a problem in plain language. The model asks 2–4 follow-up questions if key facts are missing. Then it names the likely legal issue, the relevant Act and section, ordered next steps, and where to go (1915, e-Jagriti / consumer commission, 1930, cybercrime.gov.in, bank, RBI Ombudsman).

**In scope:** consumer disputes (Consumer Protection Act 2019, E-Commerce Rules 2020) and online / UPI fraud (IT Act 2000, BNS 2023, RBI liability rules).
**Out of scope:** tenancy, family, property, tax, immigration, employment, company law, criminal defence, drafting legal documents, predicting outcomes or compensation.

## Results (held-out eval, 80 cases, never used in training)

<paste runs/results.md here>

- `base_raw`: the base model, no system prompt
- `base_prompted`: the base model with our full rules as a system prompt (the stronger baseline)
- `tuned`: this model, with a one-line system prompt

Where the model did worse than a baseline: <be explicit>

## Training data
- About <N> conversations after filtering, built on **Adaption**:
  - **Forge**: <n> examples grounded in official texts (list in `sources/SOURCES.md`)
  - **Invent a Dataset**: <n> multi-turn, single-turn, out-of-scope and adversarial conversations (prompts in `adaption/paste_texts.md`)
  - **Blueprint**: 9 tone, safety and policy rules applied to every example
  - **Expand**: <n> Hindi conversations / not used
  - **Visualize**: <what it revealed and what we changed>
- Quality gates: every cited section must be on a hand-verified allowlist of <n> provisions; IPC / CrPC as current law, outcome guarantees, missing disclaimers, and overlap with the eval set are all rejected. <x>% of generated rows were rejected (reasons: see report).
- Manual review: 50 random conversations, <k> issues found.
- Counts by type / domain / language: <paste data/clean/report.md tables>

## Training
AutoScientist settings: <paste>; best win rate vs base (AutoScientist internal holdout): <x>. Base model: <id>. Recipe chosen by AutoScientist: <method, epochs, LR, LoRA rank if shown>. Credits used: <n>.

## Evaluation method
80 cases: 32 consumer, 32 fraud (mixed complete and under-specified), 8 out-of-scope, 8 adversarial (fake-section bait, IPC pressure, guarantee demands, retaliation). Greedy decoding, identical settings for all models. Turn 2 of multi-turn cases is scripted. Scoring is automatic (`scripts/score.py`) against the citation allowlist; <k> cases were spot-checked by hand with <x>% agreement. The eval set was written with AI assistance, independently of Adaption.

Reproduce: `python scripts/run_eval.py --backend hf --model <this repo> --system minimal --tag tuned && python scripts/score.py runs/*.jsonl`. Kaggle notebook: <link>.

## Example conversations
<3–5 examples, including one failure>

## Limitations
- Knows only the <n> provisions on its allowlist. Laws, rules, portals and limits change; check against official sources.
- Does not know state-specific rules in detail.
- English only / limited Hindi.
- Can still make mistakes in relevance, time limits or forum choice.

## Usage
```python
from transformers import AutoTokenizer, AutoModelForCausalLM
tok = AutoTokenizer.from_pretrained("<repo>"); model = AutoModelForCausalLM.from_pretrained("<repo>", device_map="auto")
msgs = [{"role": "system", "content": "You are a legal information assistant for people in India."},
        {"role": "user", "content": "Money was debited from my account by UPI without my permission."}]
ids = tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt").to(model.device)
print(tok.decode(model.generate(ids, max_new_tokens=700)[0, ids.shape[1]:], skip_special_tokens=True))
```
