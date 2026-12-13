# Legal Triage Model: runbook

Adaptive Intelligence Challenge. The final submission closes **17 Dec 2026, 11:59 PM** and can't be edited after that. Aim to submit by the afternoon of 17 Dec.

```
citations/allowlist.json        the ONLY sections the model may cite (verify every entry before use)
eval/eval_set.jsonl             80 held-out cases. NEVER upload to Adaption, in any tool
adaption/paste_texts.md         text for Blueprint, Forge, Invent a Dataset, AutoScientist, Visualize
adaption/system_prompt.txt      system prompt for the "prompted baseline"
sources/SOURCES.md              official documents to download (for Forge and for verifying)
scripts/check_allowlist.py      gate: fails until all entries verified; --compact prints the sheet for Invent prompts
scripts/validate_dataset.py     quality gate for Adaption exports -> data/clean/autoscientist.jsonl (upload this)
scripts/run_eval.py             runs a model over the eval set (scripted second turn for multi-turn cases)
scripts/score.py                scores runs, prints the comparison table for the model card
scripts/merge_and_publish.py    LoRA checkpoint -> merged weights -> Hugging Face + Kaggle
release/MODEL_CARD.md           model card template
```

## What the Adaption docs tell us (docs.adaptionlabs.ai, read 13 Dec)

| Topic | Fact | What we do |
|---|---|---|
| Base model | The live list (checked 13 Dec) differs from the docs. Under 10B: `google/gemma-3-4b-pt` (pretrained only, no chat), `Qwen/Qwen3-4B-Base`, `Qwen/Qwen3.5-2B`, `Qwen/Qwen3.5-4B`, `Qwen/Qwen3.5-9B` | **Qwen/Qwen3.5-4B**: a real chat model, SFT+DPO, LoRA or full, handles Hindi, Apache-2.0 and not gated, fits a Kaggle T4. Eval turns thinking off |
| Minimum data | AutoScientist needs **≥1,000 rows for SFT** (20k "recommended", not required) | About 1,000 conversations → about 1,600 rows, because each clarify-then-answer conversation becomes 2 rows |
| Multi-turn | A training row's `prompt` can be a **list of turns**; `completion` is the next assistant reply | `validate_dataset.py` writes exactly this to `autoscientist.jsonl` |
| Invent a Dataset | Produces single-turn `enhanced_prompt` / `enhanced_completion`; `dataset_prompt` limited to **10,000 characters** | Use the compact citation sheet; build multi-turn rows with **Extend trajectories** |
| Extend trajectories | Generates the **next user turn** (`extended_prompt`) for each conversation; no assistant reply | Gives us realistic user answers to the clarifying questions |
| Blueprint | `brand_controls.blueprint` = free-text rules (+ `length`, `safety_categories`, `hallucination_mitigation`) | Paste our 9 rules |
| AutoScientist eval | Its own internal holdout; reports a **win rate vs the base model** (judge not documented); **no custom eval set** | Report its win rate as a second metric; our 80-case eval stays the main one |
| Output | `best-checkpoint.tgz` holding a **LoRA adapter** (`adapter_model.safetensors`) | `merge_and_publish.py` merges it into full weights on Kaggle |
| Publishing | No built-in model publishing to HF or Kaggle; datasets can be shared to HF/Kaggle from the app's **Share** tab | Models: our script. Dataset: Share tab |
| Costs | Not listed. Every data step supports an **estimate** before launch. Expand costs 1 credit per 100 rows | Always estimate first |
| SDK | `pip install adaption`, key in the `ADAPTION_API_KEY` env var. There is also an MCP server | Optional: lets Claude run the pipeline for you (see below) |

---

## Sun 13 Dec (tonight)

1. **Adaption:** sign up and check your credit balance. ✅ `Qwen/Qwen3.5-4B` is confirmed in the live model list.
2. **Ask the organisers:** is a hosted demo required, or are links, a repo and a write-up enough?
3. **Verify the allowlist** (the most important step, about 1.5 hours). Use `sources/SOURCES.md`, set `"verified": true` entry by entry, and delete anything you can't confirm. In particular, check **e-Jagriti vs e-Daakhil**, the 2021 pecuniary limits, the BNS section numbers, BNSS 173(4) / 175(3), and the details of the RBI 2017 circular. Then run `python scripts/check_allowlist.py`. It must report "All entries verified".
4. Read `eval/eval_set.jsonl` and fix anything unrealistic.
5. On Hugging Face, create a token with *write* access (Qwen is not gated, so there's no license to accept). Keep it private and **don't paste it into chat**.

## Mon 14 Dec: data

Run every step as a **pilot of about 20 rows** first and check the estimate before scaling. Export each result as **JSONL** into `data/raw/`, with one file per step.

| Step | Tool | Produces | Target |
|---|---|---|---|
| 1 | Blueprint | the 9 rules applied to everything below | – |
| 2 | Forge (upload source PDFs, `per_document`) | grounded Q&A about specific provisions | 100 |
| 3 | Invent, batch A1: consumer **turn 1** (vague message → clarifying questions) | single rows | 390 |
| 4 | Invent, batch B1: fraud **turn 1** | single rows | 260 |
| 5 | **Extend trajectories** on A1+B1 | the user's answer to the questions | – |
| 6 | **Adaptive Data** (completions + Blueprint) on the extended conversations | the final structured answer | 650 |
| 7 | Invent, batch C: complete facts → direct answer | single rows | 100 |
| 8 | Invent, batch D: out-of-scope redirects | single rows | 75 |
| 9 | Invent, batch E: adversarial | single rows | 75 |

**If step 6 can't be steered to our format and citation sheet** (check this in the pilot), there's a fallback. Generate the final answers with a hosted Adaption model (Chat Completions, a few credits per million tokens) using `adaption/system_prompt.txt` plus the citation sheet. In the model card, call this "Adaption inference". Then:

```
python scripts/validate_dataset.py data/raw/*.jsonl
```

Read `data/clean/report.md`. It flags anything under 1,000 AutoScientist rows. Read 50 conversations in `review_sample.jsonl` and log the issues. Run the Visualize questions (§5 of paste_texts), take screenshots, and fill any gaps it finds.

## Tue 15 Dec: baseline and training

1. **Baseline** in a Kaggle notebook (GPU T4 x2, Internet on, `HF_TOKEN` added as a Kaggle secret):
   ```
   !pip install -q -U transformers accelerate
   !python scripts/run_eval.py --backend hf --model Qwen/Qwen3.5-4B --system none      --tag base_raw
   !python scripts/run_eval.py --backend hf --model Qwen/Qwen3.5-4B --system blueprint --tag base_prompted
   !python scripts/score.py runs/base_raw.jsonl runs/base_prompted.jsonl
   ```
2. **AutoScientist:** upload `data/clean/autoscientist.jsonl` as **raw / non-adapted** data, mapping `prompt` → `prompt` and `completion` → `completion`. Settings are in paste_texts §4. Record the `best_win_rate`.
3. **Tuned eval** (Kaggle): download `best-checkpoint.tgz`, then:
   ```
   !pip install -q peft
   !python scripts/merge_and_publish.py --tgz best-checkpoint.tgz --base Qwen/Qwen3.5-4B --out ./tuned
   !python scripts/run_eval.py --backend hf --model ./tuned --system minimal --tag tuned_v1
   !python scripts/score.py runs/base_raw.jsonl runs/base_prompted.jsonl runs/tuned_v1.jsonl
   ```

## Wed 16 Dec: fix and retrain
Read the failures in `runs/tuned_v1.scored.jsonl`, fix or add data for the weak sub-types, and retrain once if credits allow. You can warm-start from the v1 checkpoint. Lock the numbers. Do a **private test upload** to HF: `merge_and_publish.py --out ./tuned --hf-repo <you>/<name> --private`.

## Thu 17 Dec: release (aim to finish by mid-afternoon)
1. Fill in `release/MODEL_CARD.md`, then re-run the merge to copy it in. Push to HF public and to Kaggle (`--kaggle-handle <you>/<name>/transformers/v1`). Test both links from a logged-out browser.
2. Publish the dataset from the Adaption **Share** tab (HF + Kaggle), or upload `data/clean/train.jsonl` and `report.md` yourself.
3. Make the Kaggle eval notebook public; it's the reproducibility proof.
4. Submit on HackCulture: description, HF link, Kaggle link, repo, and supporting material.

---

## Optional: let Claude drive Adaption
The SDK (`pip install adaption`) exposes everything above: `datasets.invent / extend_trajectories / adapt / download`, `autoscientist.create / download`, and `estimate=True` on the data steps. If you install it and set `ADAPTION_API_KEY` as a Windows environment variable (`setx ADAPTION_API_KEY ...` in your own terminal, then restart VS Code), Claude can run the pilots, read the estimates, and iterate on prompts. Claude asks before any launch that spends credits.

## Scoring caveats (put these in the model card)
- Scoring is automatic, using regexes. Citation *existence* is reliable. *Relevance* means "at least one cited section is on the case's acceptable list". Spot-check about 20 cases by hand and report the agreement rate.
- The eval set was written with AI assistance (Claude), separately from all Adaption tools, and never uploaded.
- Turn 2 of each multi-turn case is scripted (`followup_reply`). If the model over-asks on a complete case, it gets a fixed nudge.
