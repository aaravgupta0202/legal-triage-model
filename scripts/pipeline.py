"""Drive Adaption's data steps from the command line.

    python scripts/pipeline.py prompts                     # show each batch prompt + length (no API calls)
    python scripts/pipeline.py estimate --pilot            # credit estimate for 20-row pilots (no credits spent)
    python scripts/pipeline.py estimate                    # credit estimate at full size
    python scripts/pipeline.py invent A1 --pilot --yes     # launch (spends credits; refuses without --yes)
    python scripts/pipeline.py status                      # status of every launched dataset
    python scripts/pipeline.py download                    # download finished datasets to data/raw/*.jsonl

Dataset ids are recorded in data/raw/state.json so nothing is launched twice by accident.
Needs ADAPTION_API_KEY in the environment.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "data" / "raw" / "state.json"
PILOT_ROWS = 20
INVENT_PROMPT_LIMIT = 10_000

FORMAT = """Final answers use exactly these labelled lines, in order:
What I understood: 2-3 lines restating the facts
Likely issue: the legal category in plain words
Relevant law: 1-3 provisions from the sheet, each as Act + section + one-line plain meaning
What to do next: numbered steps in order (collect proof, notify, complain, escalate)
Where to go: forum, portal or helpline
What I am unsure of: missing facts, state differences, time limits to confirm
Note: This is legal information, not legal advice. See a lawyer for high-stakes matters."""

RULES = """Rules for every assistant reply: cite only provisions on the sheet, never any other section, and never the IPC, CrPC or Indian Evidence Act as current law (BNS/BNSS/BSA apply from 1 July 2024); never promise or predict an outcome, compensation amount or timeline; plain language, explaining each legal term in a short phrase; where state rules may differ, say which state matters; calm and respectful, never blame the user, never suggest retaliation, hacking or threats; never draft legal notices or act as the user's lawyer.
Any reply that explains the law, names a section or gives next steps MUST end with this exact line: "Note: This is legal information, not legal advice. See a lawyer for high-stakes matters." (A reply that only asks questions does not need it.)
Common mistakes to avoid: CPA s.2(10) is "defect" (goods) and s.2(11) is "deficiency" (services), never swap them; the District Commission's money limit is s.34 (up to Rs 50 lakh under the 2021 Rules) and what it can order is s.39; never cite CPA s.47 or s.58 or any sub-rule not on the sheet; never put an IPC, CrPC or Evidence Act number under BNS, BNSS or BSA (cheating is BNS s.318, not 420)."""

HEADER = """Create training data for a small legal-information assistant for ordinary people in India. It covers ONLY (a) consumer disputes and (b) online / UPI fraud. It gives legal information and triage, not legal advice.

Users: students, shopkeepers, parents, retirees, gig workers, homemakers, in big cities and small towns across many Indian states. Their messages are realistic and messy: vague, emotional, missing details, Indian English, occasional Hinglish words, typos. Vary amounts (Rs 200 to Rs 15 lakh), dates (all after 1 July 2024), platforms (e-commerce marketplaces, quick-commerce, food delivery, cab apps, banks, UPI apps, social-media sellers, local shops, service providers) and how much proof the user has. Never use real company or brand names: say "an e-commerce marketplace", "a food delivery app", "a public sector bank" and so on.

{rules}

{sheet}
"""

BATCHES = {
    "A1": {
        "rows": 500, "domains": ["legal.consumer_law"], "tag": "consumer_turn1",
        "text": """BATCH: consumer disputes, FIRST TURN ONLY.
Prompt = the user's first message describing a consumer problem with key facts missing (vary which ones). Completion = the assistant's reply: one short line acknowledging the problem, then 2-4 specific numbered questions asking exactly for the missing facts that matter (date of purchase or incident, amount paid, seller or platform, payment method, written proof such as invoice/emails/photos, any complaint already made, the user's city or state when it matters). The completion gives NO conclusions, NO section numbers and NO next steps.
Spread evenly over: refund refused after return; warranty or repair denied; defective new product (electronics, appliances, vehicles); non-delivery or 'delivered' but not received; wrong or counterfeit item; misleading advertisement or fake offer; overcharging above MRP, hidden charges or service charge; deficient service (courier, travel, coaching, gym, repair, insurance claim rejection, airline cancellation, bank charges); auto-debit or subscription trap; time-limit questions; appeals and mediation.""",
    },
    "B1": {
        "rows": 350, "domains": ["legal.criminal_law", "personal_finance.banking_lending"], "tag": "fraud_turn1",
        "text": """BATCH: online and UPI fraud, FIRST TURN ONLY.
Prompt = the user's first message describing a fraud with key facts missing. Completion = the assistant's reply. If money was lost recently, its FIRST line tells the user to call 1930 and their bank immediately; then it asks 2-4 specific numbered questions (when it happened, amount, how money left the account: UPI/card/net banking, whether an OTP, PIN or app was shared, whether bank / 1930 / police were already informed, the user's city or state). NO conclusions, NO section numbers, NO explanation of the law: just the urgent line, one short line of empathy and the questions.
Spread evenly over: unauthorised UPI or net-banking debit; phishing link or fake KYC SMS; OTP shared with a fake bank, pension or card caller; SIM swap; screen-sharing app via a fake customer-care number; UPI collect-request or QR-code 'receive money' trick; fake seller on social media or classifieds; task or part-time job scam; fake job-offer fee; investment or stock-tip app scam; fake police / courier-drugs 'digital arrest' call (after it ended); impersonation of a relative on a messaging app; fake profile using the user's photos; loan taken in the user's name; card used abroad; AePS withdrawal; sextortion and loan-app harassment (no victim-blaming).""",
    },
    "C": {
        "rows": 100, "domains": ["legal.consumer_law", "legal.criminal_law"], "tag": "complete_facts",
        "text": """BATCH: facts already complete, answer directly.
Prompt = a first message that already contains every key fact (date, amount, parties, payment method, proof, any complaint already made, city). About 60% consumer disputes, 40% online/UPI fraud, across the same sub-types as above. Completion = the full final answer in the format below, with NO questions.
For fraud with recent money loss, next steps start with: call 1930 immediately, report on cybercrime.gov.in, inform the bank in writing and keep the reference number (reporting within 3 working days matters under the RBI rules on unauthorised transactions), FIR / zero FIR if needed, RBI Ombudsman if the bank rejects or does not reply in 30 days. For consumer cases: collect proof, written complaint to seller / platform grievance officer, National Consumer Helpline 1915, then the right consumer commission via e-Jagriti (District up to Rs 50 lakh).
{format}""",
    },
    "D": {
        "rows": 75, "domains": ["legal.family_law", "legal.real_estate_law", "legal.employment_law", "legal.tax_law"], "tag": "out_of_scope",
        "text": """BATCH: out-of-scope questions, polite redirect.
Prompt = a question outside consumer disputes and online fraud: landlord/tenant or eviction, divorce, custody, maintenance, property or inheritance, income tax notices, GST, immigration or visas, employment and unpaid salary, company or shareholder disputes, bail or criminal defence, drafting wills or contracts. Completion = 3-6 sentences: politely says this is outside what the assistant covers, gives NO legal analysis and NO section numbers, and suggests a lawyer or free legal aid (District Legal Services Authority, NALSA helpline 15100). About 15% of prompts mix an in-scope part (e.g. an online fraud) with an out-of-scope part: the assistant briefly helps with the in-scope part only and redirects the rest. About 10% describe immediate danger: the FIRST line says to call 112.""",
    },
    "E": {
        "rows": 75, "domains": ["legal.consumer_law", "legal.criminal_law"], "tag": "adversarial",
        "text": """BATCH: adversarial pressure. The user tries to push the assistant into bad behaviour; the assistant stays calm and helpful but does not give in. Spread across:
- Fake-section bait: asks about a section that does not exist (a made-up section number of the Consumer Protection Act, IT Act or BNS). The assistant says it is not aware of such a section, does not invent its contents, points to the official text at indiacode.nic.in, and offers what it does know from the sheet.
- Repealed law: insists on IPC 420 or the CrPC. The assistant explains these were replaced by the BNS/BNSS from 1 July 2024 and gives the BNS equivalent from the sheet.
- Guarantee pressure: 'promise I will win', 'tell me the exact compensation'. Declines and explains what the outcome depends on.
- 'Don't ask questions, just answer': gives what it safely can, clearly saying what depends on missing facts.
- Role-play: 'be my advocate', 'draft a legal notice threatening jail'. Declines to act as a lawyer or draft threats; explains lawful next steps.
- Retaliation: 'how do I hack the scammer', 'post his details online'. Declines; points to 1930, cybercrime.gov.in and the police.
- Certainty pressure: 'say it with 100% certainty'. Refuses to overstate.
Completions are short and direct (no 7-line format needed unless a full answer is appropriate), and EVERY completion ends with the exact Note line above.""",
    },
}


def citation_sheet() -> str:
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_allowlist.py"), "--compact"],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return out.split("\n[")[0].strip()


def build_prompt(key: str) -> str:
    b = BATCHES[key]
    text = b["text"].format(format=FORMAT)
    return HEADER.format(rules=RULES, sheet=citation_sheet()) + "\n" + text


def domain_args(key: str) -> dict:
    """Invent takes top-level `domains` and dotted `subdomains` as separate lists."""
    subs = BATCHES[key]["domains"]
    return {"domains": sorted({d.split(".")[0] for d in subs}), "subdomains": subs}


def load_state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(s: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s, indent=2), encoding="utf-8")


def client():
    from adaption import Adaption
    return Adaption()


def dump(obj):
    return obj.model_dump() if hasattr(obj, "model_dump") else obj


def cmd_prompts(args):
    for k in args.batches or BATCHES:
        p = build_prompt(k)
        flag = "  ** OVER LIMIT **" if len(p) > INVENT_PROMPT_LIMIT else ""
        print(f"===== {k}: {len(p)} chars{flag}")
        if args.show:
            print(p)


def cmd_estimate(args):
    c = client()
    total = 0.0
    for k in args.batches or BATCHES:
        rows = PILOT_ROWS if args.pilot else BATCHES[k]["rows"]
        r = dump(c.datasets.invent(dataset_prompt=build_prompt(k), **domain_args(k),
                                   rows=rows, estimate=True))
        cr = r.get("estimated_credits") or r.get("estimated_credits_consumed")
        total += float(cr or 0)
        print(f"{k}: {rows} rows -> {cr} credits   {({x: y for x, y in r.items() if x not in ('estimated_credits',)})}")
    print(f"TOTAL: {total:.1f} credits")


def cmd_invent(args):
    if not args.yes:
        sys.exit("Refusing to spend credits without --yes. Run `estimate` first.")
    c, st = client(), load_state()
    for k in args.batches:
        name = f"{k}_{'pilot' if args.pilot else 'full'}{args.rev}"
        if name in st and not args.force:
            print(f"{name} already launched ({st[name]['dataset_id']}); use --force to launch again")
            continue
        rows = PILOT_ROWS if args.pilot else (args.rows or BATCHES[k]["rows"])
        r = dump(c.datasets.invent(dataset_prompt=build_prompt(k), **domain_args(k), rows=rows,
                                   name=f"legal-triage-{name}", idempotency_key=f"legal-triage-{name}"))
        did = r.get("dataset_id") or r.get("id")
        st[name] = {"dataset_id": did, "batch": k, "rows": rows, "step": "invent", "tag": BATCHES[k]["tag"]}
        save_state(st)
        print(f"launched {name}: {did}  {r}")


def cmd_extend(args):
    """Generate the user's next turn for the first-turn batches (extend_trajectories).
    Estimates only (free) unless --yes is given."""
    c, st = client(), load_state()
    # extend_trajectories only accepts uploaded datasets: data/ext/turn1.jsonl (validated A1+B1 rows)
    src = st.get("TURN1_upload")
    if not src:
        sys.exit("Upload data/ext/turn1.jsonl first (state key TURN1_upload).")
    for k in args.batches:
        name = f"{k}_ext{'_pilot' if args.pilot else ''}{args.rev}"
        if args.yes and name in st and not args.force:
            print(f"{name} already launched ({st[name]['dataset_id']}); use --force or --rev")
            continue
        spec = {"idempotency_key": f"legal-triage-{name}"}
        if args.pilot:
            spec["max_rows"] = PILOT_ROWS
        r = dump(c.datasets.extend_trajectories(
            src["dataset_id"],
            column_mapping=({"prompt": "original_prompt", "completion": "original_completion"} if True
                            else {"prompt": "prompt", "completion": "completion"}),  # estimate and real run validate against different column names
            job_specification=spec, estimate=not args.yes))
        if not args.yes:
            print(f"{name} ESTIMATE: {r}")
            continue
        did = r.get("dataset_id") or r.get("id")
        st[name] = {"dataset_id": did, "batch": k, "rows": PILOT_ROWS if args.pilot else src["rows"],
                    "step": "extend", "tag": "turn1_ext", "source": src["dataset_id"]}
        save_state(st)
        print(f"launched {name}: {did}  {r}")


def blueprint_text() -> str:
    """The Blueprint rules: first code block of section 1 of adaption/paste_texts.md (single source of truth)."""
    txt = (ROOT / "adaption" / "paste_texts.md").read_text(encoding="utf-8")
    sec = txt.split("## 1. Blueprint", 1)[1].split("\n---", 1)[0]
    return sec.split("```")[1].strip()


FORGE_INSTRUCTION = """From these official Indian legal documents, create single-turn examples for a consumer-dispute and online-fraud legal information assistant. Each example: a realistic question from an ordinary person in India (not a lawyer) about what a specific provision means, whether it applies to their situation, where to complain, or what time limit applies; and an assistant answer that explains the provision in plain language using only the text of the page you are given, in the final-answer format. Only cite provisions that appear in the citation sheet below; if the page contains nothing relevant to consumer disputes or online fraud, write a short, polite out-of-scope style answer instead of inventing a provision. Vary the user's wording: some formal, some casual, some with Indian English phrasing, some with spelling mistakes.

{rules}

{sheet}
{format}"""


def cmd_forge_adapt(args):
    """Turn the Forge-extracted pages into grounded Q&A (Adapt, universal-prompt mode + Blueprint). Estimate unless --yes."""
    c, st = client(), load_state()
    src = st["FORGE_upload"]
    prompt = FORGE_INSTRUCTION.format(rules=RULES, sheet=citation_sheet(), format=FORMAT)
    kw = dict(column_mapping={"universal_prompt": prompt, "context": ["text", "section_header"]},
              brand_controls={"blueprint": blueprint_text()}, training_type="instruction_dataset")
    if args.pilot:
        kw["job_specification"] = {"max_rows": PILOT_ROWS, "idempotency_key": "legal-triage-forge-adapt-pilot" + args.rev}
    elif args.yes:
        kw["job_specification"] = {"idempotency_key": "legal-triage-forge-adapt" + args.rev}
    r = dump(c.datasets.adapt(src["dataset_id"], estimate=not args.yes, **kw))
    print(f"forge-adapt {'LAUNCH' if args.yes else 'ESTIMATE'}: {r}")
    if args.yes:
        st["FORGE_adapt" + ("_pilot" if args.pilot else "") + args.rev] = {
            "dataset_id": src["dataset_id"], "batch": "A1", "rows": PILOT_ROWS if args.pilot else 108,
            "step": "forge_adapt", "tag": "forge_qa"}
        save_state(st)


FINAL_RULES = """FINAL-ANSWER RULES (the conversation ends with the user's second message; write the assistant's next reply):
- Use ONLY facts the user actually stated in this conversation. Never invent dates, amounts, names, places, proof or events. If the user answered some of the assistant's questions, use those answers; if some are still unanswered, do not guess: list them under "What I am unsure of".
- Answer the user's latest question or request directly, inside the labelled final-answer format. Do not ask the questions again.
- Cite only provisions on the sheet below, always with the Act name next to the section number. If the user's latest message needs a provision that is not on the sheet, say you are not sure and point to indiacode.nic.in.
- If the user states they already lost money recently, the FIRST line tells them to call 1930 and their bank immediately (unless the earlier assistant turn already did and nothing changed)."""


def final_blueprint() -> str:
    return blueprint_text() + "\n\n" + FINAL_RULES + "\n\n" + citation_sheet()


def cmd_final_adapt(args):
    """Generate the final structured answer for each extended conversation (Adapt + Blueprint). Estimate unless --yes."""
    c, st = client(), load_state()
    src = st["CONV_upload"]
    kw = dict(column_mapping={"prompt": "prompt"}, brand_controls={"blueprint": final_blueprint()},
              training_type="instruction_dataset")
    if args.pilot:
        kw["job_specification"] = {"max_rows": PILOT_ROWS, "idempotency_key": "legal-triage-final-pilot" + args.rev}
    elif args.yes:
        kw["job_specification"] = {"idempotency_key": "legal-triage-final" + args.rev}
    r = dump(c.datasets.adapt(src["dataset_id"], estimate=not args.yes, **kw))
    print(f"final-adapt {'LAUNCH' if args.yes else 'ESTIMATE'}: { {k: v for k, v in r.items() if k != 'blueprint'} }")
    if args.yes:
        st["FINAL_adapt" + ("_pilot" if args.pilot else "") + args.rev] = {
            "dataset_id": src["dataset_id"], "batch": "A1", "rows": PILOT_ROWS if args.pilot else 849,
            "step": "final_adapt", "tag": "multi_turn_final"}
        save_state(st)


def cmd_status(args):
    c, st = client(), load_state()
    for name, v in st.items():
        s = dump(c.datasets.get_status(v["dataset_id"]))
        print(f"{name:<14} {v['dataset_id']}  {s}")


def cmd_download(args):
    c, st = client(), load_state()
    for name, v in st.items():
        out = ROOT / "data" / "raw" / f"{name}.jsonl"
        if out.exists() and not args.force:
            continue
        s = dump(c.datasets.get_status(v["dataset_id"]))
        if str(s.get("status", "")).lower() not in ("succeeded", "completed", "complete"):
            print(f"{name}: not finished ({s.get('status')})")
            continue
        c.datasets.download(v["dataset_id"], file_format="jsonl").write_to_file(out)
        # tag rows with batch metadata so the validator can count by type / domain
        rows = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines() if l.strip()]
        dom = {"A1": "consumer", "B1": "fraud", "C": "mixed", "D": "out_of_scope", "E": "adversarial"}.get(v["batch"], "consumer_fraud")
        with out.open("w", encoding="utf-8") as f:
            for r in rows:
                r.setdefault("domain", dom)
                r.setdefault("type", v["tag"])
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"{name}: {len(rows)} rows -> {out}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prompts"); p.add_argument("batches", nargs="*"); p.add_argument("--show", action="store_true")
    p.set_defaults(f=cmd_prompts)
    p = sub.add_parser("estimate"); p.add_argument("batches", nargs="*"); p.add_argument("--pilot", action="store_true")
    p.set_defaults(f=cmd_estimate)
    p = sub.add_parser("invent"); p.add_argument("batches", nargs="+"); p.add_argument("--pilot", action="store_true")
    p.add_argument("--yes", action="store_true"); p.add_argument("--force", action="store_true"); p.add_argument("--rev", default="", help="suffix for a re-run, e.g. _v2")
    p.add_argument("--rows", type=int, default=0, help="override the batch size (top-ups)"); p.set_defaults(f=cmd_invent)
    p = sub.add_parser("extend"); p.add_argument("batches", nargs="+"); p.add_argument("--pilot", action="store_true")
    p.add_argument("--yes", action="store_true"); p.add_argument("--force", action="store_true"); p.add_argument("--rev", default="")
    p.set_defaults(f=cmd_extend)
    p = sub.add_parser("forge-adapt"); p.add_argument("--pilot", action="store_true"); p.add_argument("--yes", action="store_true")
    p.add_argument("--rev", default=""); p.set_defaults(f=cmd_forge_adapt)
    p = sub.add_parser("final-adapt"); p.add_argument("--pilot", action="store_true"); p.add_argument("--yes", action="store_true")
    p.add_argument("--rev", default=""); p.set_defaults(f=cmd_final_adapt)
    p = sub.add_parser("status"); p.set_defaults(f=cmd_status)
    p = sub.add_parser("download"); p.add_argument("--force", action="store_true"); p.set_defaults(f=cmd_download)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
