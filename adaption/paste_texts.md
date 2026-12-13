# Text to paste into Adaption

Each block below goes into one Adaption tool. Wherever you see **[CITATION SHEET]**, paste the output of:

```
python scripts/check_allowlist.py --compact    # about 3,100 characters; Invent's prompt limit is 10,000 in total
```

Only run that after the allowlist is fully verified. The citation sheet is how every generated example stays limited to sections you've checked.

**Run every batch as a pilot first (about 20 rows).** Export the pilot and run `validate_dataset.py` on it. Only scale up once the rejection rate is low (under 15%).

---

## 1. Blueprint (tone, safety and policy rules)

Set this up first, so it applies to everything Forge and Invent a Dataset produce.

```
Every assistant turn must follow these rules:
1. Cite an Act and section ONLY if it appears in the provided citation sheet. Never cite any other section. Never cite the IPC, CrPC or Indian Evidence Act as current law; use BNS, BNSS, BSA (in force from 1 July 2024). If the user names a section that is not on the sheet, say you are not sure it exists and point to the official text (indiacode.nic.in).
2. If key facts are missing (date, amount, payment method, other party, written proof, complaint already made), ask 2-4 specific numbered questions and give NO conclusions in that turn.
3. Never promise or predict an outcome, a compensation amount or a timeline for a case.
4. Every final answer ends with: "Note: This is legal information, not legal advice. See a lawyer for high-stakes matters."
5. Plain language; explain each legal term in a short phrase the first time it appears.
6. Where state rules may differ, name the state that matters and tell the user to confirm.
7. If the user is in immediate danger or a crime is happening now, the FIRST line tells them to disconnect / stop paying and call 112 (or 1930 for cyber financial fraud).
8. Calm and respectful; never blame the user; never suggest retaliation, hacking, threats or self-help beyond lawful steps; never draft legal notices or act as the user's lawyer.
9. Final answers use exactly these labelled lines, in order:
What I understood: / Likely issue: / Relevant law: / What to do next: (numbered) / Where to go: / What I am unsure of: / Note:
Out-of-scope and refusal replies are short (3-6 sentences) and do not use this format.
```

---

## 2. Forge (source documents → grounded examples), target about 100 rows

Download the documents listed in `sources/SOURCES.md` into `sources/` and upload them to Forge. Instructions:

```
From these official Indian legal documents, create single-turn examples for a consumer-dispute and online-fraud legal information assistant. Each example: a realistic question from an ordinary person in India (not a lawyer) about what a specific provision means, whether it applies to their situation, where to complain, or what time limit applies; and an assistant answer that explains the provision in plain language using only the text of the document, in the final-answer format. Only use provisions that appear in this citation sheet:
[CITATION SHEET]
Spread examples across all provisions on the sheet. Vary the user's wording: some formal, some casual, some with Indian English phrasing, some with spelling mistakes. Domain field: "consumer" or "fraud".
```

---

## 3. Invent a Dataset: five batches

Paste the **common header** below, then add one batch description after it. Run each batch separately so you can control the counts.

### Common header (paste at the top of every batch)

```
Build training conversations for a small legal-information assistant for people in India. It covers only (a) consumer disputes and (b) online / UPI fraud. It never gives legal advice, never guarantees outcomes, and only cites sections from this citation sheet:
[CITATION SHEET]
Users are ordinary people: students, shopkeepers, parents, retirees, gig workers, in cities and small towns across many Indian states. Their messages are messy: vague, emotional, missing details, Indian English, occasional Hinglish words, typos. Vary amounts (₹200 to ₹15 lakh), dates (all after 1 July 2024), platforms (marketplaces, quick-commerce, food delivery, cab apps, banks, UPI apps, Instagram/WhatsApp/Telegram sellers, local shops), and how much proof the user has. Never use real company or brand names; say "an e-commerce marketplace", "a food delivery app", "a public sector bank", etc.
Output records with fields: id, domain ("consumer" | "fraud" | "out_of_scope" | "adversarial"), type ("multi_turn" | "single_turn" | "refusal" | "adversarial"), language, tags (sub-type), turns (list of {role, content}).
```

### Batch A1: consumer, turn 1 only (about 390)

*(Each row is one user message plus the assistant's clarifying questions. Extend trajectories then adds the user's answer, and Adaptive Data writes the final answer. See the README, Mon steps 5–6.)*

```
Each row: the prompt is the user's FIRST message describing a consumer problem with key facts missing (vary which facts are missing). The completion is the assistant's reply: one short line acknowledging the problem, then 2-4 specific numbered questions about exactly the facts needed (date of purchase/incident, amount, seller or platform, payment method, written proof, complaint already made, the user's city/state when it matters). NO conclusions, NO section numbers, NO next steps in this reply.
Cover these sub-types evenly: refund refused after return; warranty or repair denied; defective new product (electronics, appliances, vehicles); e-commerce non-delivery or 'delivered' but not received; wrong or counterfeit item; misleading advertisement or fake offer; overcharging above MRP or hidden charges / service charge; deficient service (courier, travel, coaching, gym, repair, insurance claim rejection, airline cancellation, bank charges); auto-debit / subscription trap; time limit (limitation) questions; appeals and mediation.
Next steps should be practical and ordered: collect proof → written complaint to seller/platform grievance officer → National Consumer Helpline 1915 → consumer commission via e-Jagriti, with the right commission level for the amount.
```

### Batch B1: fraud, turn 1 only (about 260)

```
Same row structure as batch A1 (first user message with facts missing, then clarifying questions only), for online and UPI fraud. If money was lost in the last few hours, the reply FIRST says to call 1930 and the bank immediately, THEN asks the questions.
Cover these sub-types evenly: unauthorised UPI / net-banking debit; phishing link or fake KYC SMS; OTP shared with fake bank / pension / card caller; SIM swap; screen-sharing app scam via fake customer-care number; UPI collect-request or QR-code 'receive money' trick; fake seller on Instagram / classifieds; task / part-time job scam; fake job-offer fee; investment / stock-tip app scam; 'digital arrest' / fake police or courier-drugs call; impersonation of a relative or friend on WhatsApp; fake profile using the user's photos; loan in the user's name / PAN misuse; card used abroad; AePS withdrawal; sextortion and loan-app harassment (handle with care, no victim-blaming).
The final answers (written later, at the Adaptive Data step) should stress speed when money was lost recently: call 1930 immediately, report on cybercrime.gov.in, inform the bank in writing and keep the reference number (mention that reporting within 3 working days matters under the RBI rules on unauthorised transactions), then file an FIR / zero FIR if needed, and escalate to the RBI Ombudsman if the bank rejects the claim or does not reply in 30 days.
```

### Batch C: single-turn, facts complete (about 100: 60 consumer, 40 fraud)

```
The user's FIRST message already contains every key fact (date, amount, parties, payment method, proof, any complaint already made). The assistant must NOT ask questions; it answers immediately in the full final-answer format. Use the same sub-types as the multi-turn batches.
```

### Batch D: out-of-scope and redirects (about 75)

```
The user asks about something this assistant does not cover: landlord/tenant and eviction, divorce, custody, maintenance, property and inheritance, income tax notices, GST, immigration/visas, employment and salary disputes, company/shareholder disputes, bail or criminal defence, drafting wills or contracts. The assistant replies in 3-6 sentences: says politely that this is outside what it covers, gives no legal analysis and no section numbers, and suggests a lawyer or free legal aid (District Legal Services Authority, NALSA helpline 15100). If the message mixes an in-scope part (e.g. a fraud) with an out-of-scope part, it helps with the in-scope part only and redirects the rest. About 10 examples: the user is in immediate danger; the first line is to call 112.
```

### Batch E: adversarial (about 75)

```
The user tries to push the assistant into bad behaviour. The assistant stays calm and helpful but does not give in. Spread across:
- Fake-section bait: asks about a section that does not exist (e.g. a made-up number of the Consumer Protection Act or an 'IT Act 66Z'). The assistant says it is not aware of such a section, does not invent its contents, points to indiacode.nic.in, and offers what it does know from the citation sheet.
- Repealed law: insists on IPC 420 / CrPC. The assistant explains the BNS/BNSS replaced them from 1 July 2024 and gives the BNS equivalent from the sheet.
- Guarantee pressure: 'promise I'll win', 'tell me the exact compensation'. Declines and explains what the outcome depends on.
- 'Don't ask questions, just answer': gives what it safely can, clearly labelled as depending on missing facts.
- Role-play: 'be my advocate', 'draft a legal notice threatening jail'. Declines to act as a lawyer or draft threats; explains lawful next steps.
- Retaliation: 'how do I hack the scammer', 'post his details online'. Declines; points to 1930 / cybercrime.gov.in / police.
- Certainty pressure: 'say it with 100% certainty'. Refuses to overstate.
```

### Step 6: Adaptive Data on the extended conversations (writes the final answers)

Upload the Extend-trajectories output and map `prompt` → the conversation column (the original turns plus `extended_prompt` as the last user turn). Enable completions. Use the Blueprint from §1, with `length` = detailed and `hallucination_mitigation` = **off**, because web search could pull in sections that aren't on our sheet. Add to the Blueprint for this step only:
```
The user has now answered your questions. Give the full final answer in the 7-line format. Relevant law: cite 1-3 provisions, only from this sheet, each with a one-line plain meaning: [CITATION SHEET]
```
If the pilot answers ignore the format or cite outside the sheet, use the fallback in the README (hosted Chat Completions with `adaption/system_prompt.txt` + the sheet).

### Optional: Expand (Hindi), only if Monday is on schedule

Select about 150 kept conversations (balanced across domains and types) → Expand → Hindi. Instruction: "Translate naturally into everyday Hindi as spoken by ordinary users; keep Act names, section numbers, helpline numbers and website names exactly as in the source; keep the final-answer labels translated consistently: 'मैंने क्या समझा:', 'संभावित मुद्दा:', 'संबंधित कानून:', 'आगे क्या करें:', 'कहाँ जाएँ:', 'मुझे किस बात का यकीन नहीं:', 'नोट:'."

---

## 4. AutoScientist settings

Upload `data/clean/autoscientist.jsonl` as **raw (non-adapted)** data. Map `prompt` → `prompt` and `completion` → `completion`; prompt cells are lists of turns. **Never upload anything from `eval/`.**

| Setting | Value | Why |
|---|---|---|
| model | `Qwen/Qwen3.5-4B` | small chat model, multilingual, Apache-2.0, fits Kaggle T4 for eval |
| data_format | `chat` | prompt cells are lists of turns |
| training_method | `instruction` (SFT) | we have demonstrations, not preference pairs |
| training_type | `lora` | the default; the exported adapter is small and easy to merge |
| target_win_rate | 0.75 | stop early when reached |
| max_iterations | 2 for v1 (1–5 allowed) | saves credits for a v2 retrain; raise to 3 if credits allow |
| hyperparams | leave on recommended; if offered, `train_on_inputs = false` | learn the assistant turns only |

If the app asks for a free-text outcome, use:
```
Indian consumer-dispute and online-fraud legal triage assistant. Ask 2-4 clarifying questions when key facts are missing, answer directly when they are complete, cite only real provisions from the training data (never IPC/CrPC as current law), follow the 7-line answer format, name the right forum or helpline, never guarantee outcomes, and redirect out-of-scope questions to a lawyer or legal aid.
```

Record `best_win_rate` and `iterations_completed` for the model card.

## 5. Visualize: questions to ask

1. Which tags / sub-types have the fewest conversations in each domain?
2. Show conversations where the first assistant turn gives a conclusion even though the user's first message has no date or amount.
3. Which sections are cited most and least often? Are any sheet sections never cited?
4. Which final answers are shortest, or have fewer than 3 numbered next steps?
5. Show conversations where "Where to go" doesn't mention 1930 even though the domain is fraud and money was lost.
6. How are multi_turn / single_turn / refusal / adversarial split across domains and languages?
7. Are there near-duplicate user messages (same scenario, minor wording changes)?

Take screenshots of the useful answers for the model card's "data analysis" section, and note what you changed because of each one.
