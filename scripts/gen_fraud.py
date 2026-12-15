"""Generate online / UPI fraud triage conversations with an Adaption-hosted chat model.

Why this exists: the manual review (15 Dec 2026) found that the Invent "fraud" batch often produced consumer disputes
that were wrongly told to "call 1930", and replies that asked for facts the user had already given. Here the scenario
fixes WHICH facts the user withholds, so the question turn asks only for those and never repeats a stated fact.

    python scripts/gen_fraud.py --n 8 --out data/raw/gen_fraud_pilot.jsonl     # pilot
    python scripts/gen_fraud.py --n 260                                        # full (resumes)

Four chat calls per conversation: (A) the user's first message, (B) the assistant's question turn,
(C) the user's partial reply, (D) the final answer (Blueprint + final-answer rules + verified citation sheet).
Output records share one id: {type: fraud_turn1, messages: [u1, a1]} and {type: multi_turn_final, messages: [u1, a1, u2, a2]}.
"""
import argparse
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pipeline  # noqa: E402
from legal_lib import read_jsonl  # noqa: E402

MODEL = "gemma-4-31b-it"

# (description, opening-line kind). kind: money = call 1930 + bank first; danger = 112 first; none = no urgent line
SUBTYPES = [
    ("money left the account through UPI or net banking without the user approving it", "money"),
    ("the user clicked a link in an SMS or WhatsApp message (fake KYC update, fake bank or fake delivery) and money was debited", "money"),
    ("the user shared an OTP with a caller pretending to be from a bank, pension office or credit card company", "money"),
    ("the user's SIM stopped working and money was then withdrawn from the bank account (SIM swap)", "money"),
    ("a fake customer-care number made the user install a screen-sharing app and money was taken", "money"),
    ("a UPI collect request or QR code was used to take money while the user thought they were receiving money", "money"),
    ("the user paid a seller found on social media or a classifieds site who then blocked them and never sent the goods", "money"),
    ("the user paid fees for a part-time online task job and was then asked for more money", "money"),
    ("the user paid a registration or training fee for a fake job offer", "money"),
    ("the user put money into an investment or stock-tip app or website and cannot withdraw it", "money"),
    ("a fake police or courier call accused the user of a crime ('digital arrest') and the user transferred money; the call has now ended", "money"),
    ("someone pretending to be a relative on a messaging app asked for urgent money and the user sent it", "money"),
    ("a loan was taken in the user's name and the user found out from a recovery call or credit score drop", "none"),
    ("the user's credit or debit card was used abroad or online without them using it", "money"),
    ("money was withdrawn through AePS (Aadhaar-enabled payment) using the user's fingerprint without the user knowing", "money"),
    ("someone made a fake profile with the user's photos and name and is asking the user's friends for money", "none"),
    ("someone is blackmailing the user with private or morphed photos (sextortion) and demanding money", "danger"),
    ("a loan app is harassing the user and their contacts after a small loan and demanding far more money", "danger"),
]
FACTS = {
    "when": "the date it happened",
    "amount": "the amount of money lost",
    "channel": "how the money left (UPI, card, net banking, cash or other)",
    "credential": "whether an OTP, PIN, password or app access was shared with anyone",
    "informed": "whether the bank, helpline 1930 or the police have already been informed",
    "place": "the user's city or state",
    "proof": "what proof the user has (screenshots, transaction ID, caller number, chat)",
}
PERSONAS = ["a retired government employee", "a college student", "a small shopkeeper", "a homemaker", "a gig delivery worker",
            "a parent of a teenager", "a farmer who sells produce through an app", "a salaried IT employee", "a small-town tutor",
            "a nurse working night shifts", "a taxi driver", "a first-time smartphone user in her fifties"]
PLACES = ["Pune, Maharashtra", "Lucknow, Uttar Pradesh", "Jaipur, Rajasthan", "Patna, Bihar", "Kochi, Kerala", "Indore, Madhya Pradesh",
          "Guwahati, Assam", "Coimbatore, Tamil Nadu", "Ludhiana, Punjab", "Bhubaneswar, Odisha", "Nagpur, Maharashtra", "Hyderabad, Telangana",
          "Ranchi, Jharkhand", "Surat, Gujarat", "Dehradun, Uttarakhand", "Raipur, Chhattisgarh", "Mysuru, Karnataka", "Kolkata, West Bengal",
          "Ahmedabad, Gujarat", "Bhopal, Madhya Pradesh"]
STYLES = ["formal English", "casual Indian English with a few Hinglish words", "short, panicked, with typos", "polite and detailed",
          "plain English from someone not used to typing", "angry and frustrated but not abusive"]
AMOUNTS = [450, 1200, 2500, 4800, 9000, 15000, 24000, 38500, 62000, 95000, 140000, 260000, 480000]
OPENER = {"money": "Please call 1930 and your bank immediately to report this and try to stop the money.",
          "danger": "If you feel unsafe, call 112 now. You can also report this at cybercrime.gov.in or call 1930.",
          "none": ""}


import re  # noqa: E402

_CITIES = [p.split(",")[0].lower() for p in PLACES]
_STATE_WORDS = sorted({p.split(",")[1].strip().lower() for p in PLACES} | {"up", "mp", "delhi", "mumbai", "chennai", "bengaluru", "bangalore"})
DETECT = {
    "when": re.compile(r"\b\d{1,2}(st|nd|rd|th)?\s+(of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|yesterday|today|last (night|week|month)|\bago\b|this (morning|evening)|day before|few (days|hours)|on (mon|tues|wednes|thurs|fri|satur|sun)day", re.I),
    "amount": re.compile(r"(rs\.?|₹|rupees|inr)\s*[\d,]+|[\d,]{3,}\s*(rs|rupees)|\b\d{1,3}(,\d{2,3})+\b|\b\d{4,}\b|\d+\s*(lakh|thousand|crore)", re.I),
    "channel": re.compile(r"\bupi\b|\bcard\b|net ?banking|internet banking|\bcash\b|gpay|google pay|phonepe|paytm|\bimps\b|\bneft\b|bank transfer|transferred|qr", re.I),
    "credential": re.compile(r"\botp\b|\bpin\b|password|\bcvv\b|screen.?shar|anydesk|app access|remote access", re.I),
    "informed": re.compile(r"1930|police|cybercrime|cyber crime|complain|reported|informed|told (my|the) bank|called (my|the) bank|\bfir\b", re.I),
    "place": re.compile(r"\b(" + "|".join(map(re.escape, _CITIES + _STATE_WORDS)) + r")\b", re.I),
    "proof": re.compile(r"screenshot|transaction id|txn|receipt|statement|chat|recording|proof|evidence|caller number|phone number|number of", re.I),
}
EMPATHY = ["a warm, short acknowledgement of how worrying this is", "a calm sentence saying you will help them sort out the steps",
           "a brief sentence saying they are not alone and acted sensibly by asking", "one short sentence reassuring them it is not their fault",
           "a plain, respectful sentence acknowledging the loss", "a gentle sentence saying a few details will help you guide them"]


def make_date(rng):
    y, m = rng.choice([(2024, 8), (2024, 9), (2024, 11), (2025, 1), (2025, 3), (2025, 6), (2025, 9), (2025, 12), (2026, 2), (2026, 5), (2026, 9), (2026, 11)])
    return f"{rng.randint(1, 28)} {['', 'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][m]} {y}"


def scenario(i, seed=7):
    rng = random.Random(seed * 100003 + i)
    desc, kind = SUBTYPES[i % len(SUBTYPES)]
    missing = rng.sample(list(FACTS), rng.choice([2, 3, 3, 4]))
    if kind != "money" and "amount" in missing:
        missing.remove("amount")
    if len(missing) < 2:
        missing += [k for k in ("informed", "when", "place") if k not in missing][: 2 - len(missing)]
    stated = [k for k in FACTS if k not in missing]
    values = {"when": make_date(rng), "amount": f"Rs {rng.choice(AMOUNTS):,}", "place": rng.choice(PLACES)}
    return {"id": f"fraud-gen-{i:04d}", "desc": desc, "kind": kind, "persona": rng.choice(PERSONAS), "style": rng.choice(STYLES),
            "missing": missing, "stated": stated, "values": values, "place_full": values["place"]}


def chat(c, system, user_or_msgs, max_tokens=700, temperature=0.8):
    msgs = [{"role": "system", "content": system}] + ([{"role": "user", "content": user_or_msgs}] if isinstance(user_or_msgs, str) else user_or_msgs)
    for _ in range(4):
        try:
            r = c.chat.completions.create(model=MODEL, messages=msgs, max_tokens=max_tokens, temperature=temperature)
            t = (r.choices[0].message.content or "").strip()
            if t:
                return t
        except Exception:
            pass
    return None


def pick_questions(s, text):
    """Facts the user really did not state, preferring the ones the scenario meant to withhold."""
    absent = [k for k in FACTS if not DETECT[k].search(text) and not (k == "amount" and s["kind"] != "money")]
    ask = [k for k in s["missing"] if k in absent]
    for k in ("informed", "when", "place", "proof", "channel", "credential", "amount"):
        if len(ask) >= 2:
            break
        if k in absent and k not in ask:
            ask.append(k)
    return ask[:4]


def build(c, s, final_system):
    stated_txt = "; ".join(
        f"{FACTS[k]}" + (f" = {s['values'][k]}" if k in s["values"] else "") for k in s["stated"])
    a, ask = None, []
    for _ in range(3):
        a = chat(c, "You write realistic messages that ordinary people in India send to a legal-information chatbot. Output ONLY the message text, nothing else.",
                 f"Write the FIRST message from {s['persona']} about this situation: {s['desc']}. Writing style: {s['style']}. 40 to 110 words.\n"
                 f"Include these facts naturally (invent plausible small details where no value is given): {stated_txt}.\n"
                 f"Do NOT mention, hint at or answer any of these: {', '.join(FACTS[k] for k in s['missing'])}.\n"
                 "Rules: no real company or brand names (say 'a bank', 'a payment app'); any date must include the day, month and year and be after 1 July 2024; "
                 "do not start with 'Hello' or 'Hi'; the user does not know the law and may ask what they can do.")
        if a:
            ask = pick_questions(s, a)
            if len(ask) >= 2:
                break
    if not a or len(ask) < 2:
        return None
    s = dict(s, ask=ask)
    qsys = "You are Legal Triage, a legal-information assistant for consumer disputes and online fraud in India. You are not a lawyer."
    opener = OPENER[s["kind"]]
    rng = random.Random(s["id"])
    b = chat(c, qsys,
             f"The user wrote:\n\"\"\"{a}\"\"\"\n\nWrite your FIRST reply. " + (f"Start with exactly this line: \"{opener}\" then " if opener else "") +
             f"Add one short empathetic sentence: {rng.choice(EMPATHY)} (never blame the user). Then ask {len(ask)} short numbered questions, one for each of these facts, and nothing else: "
             + "; ".join(FACTS[k] for k in ask) + ". "
             "No conclusions, no names of laws or section numbers, no promises, no other advice. Plain language.", max_tokens=450, temperature=0.6)
    if not b:
        return None
    k = max(1, len(ask) - 1)
    cu = chat(c, "You role-play an ordinary person in India writing to a legal-information chatbot. Output ONLY the message text.",
              f"You are {s['persona']}. Your first message was:\n\"\"\"{a}\"\"\"\nThe assistant replied:\n\"\"\"{b}\"\"\"\n"
              f"Write your second message: answer about {k} of the assistant's questions with plausible details consistent with your first message "
              f"(leave at least one unanswered), and add one short new question about your case. 25 to 70 words. If you state a date, it must be exactly {s['values']['when']} (do not say 'yesterday' or 'today'). "
              "Any date must be after 1 July 2024. No brand names. Do not repeat the assistant's wording.", max_tokens=250)
    if not cu:
        return None
    conv = [{"role": "user", "content": a}, {"role": "assistant", "content": b}, {"role": "user", "content": cu}]
    d = chat(c, final_system, conv, max_tokens=1000, temperature=0.3)
    if not d:
        return None
    return conv + [{"role": "assistant", "content": d}], ask


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=260)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default=str(ROOT / "data" / "raw" / "gen_fraud.jsonl"))
    args = ap.parse_args()
    from adaption import Adaption
    c = Adaption()
    final_system = pipeline.final_blueprint()
    out = Path(args.out)
    done = {r["id"] for r in read_jsonl(out) if r["type"] == "multi_turn_final"} if out.exists() else set()
    todo = [scenario(i) for i in range(args.n) if f"fraud-gen-{i:04d}" not in done]
    ok = 0
    with ThreadPoolExecutor(args.workers) as ex, out.open("a", encoding="utf-8") as f:
        for s, res in zip(todo, ex.map(lambda s: build(c, s, final_system), todo)):
            if not res:
                print("failed", s["id"])
                continue
            conv, ask = res
            for typ, msgs in (("fraud_turn1", conv[:2]), ("multi_turn_final", conv)):
                f.write(json.dumps({"id": s["id"], "domain": "fraud", "type": typ, "messages": msgs,
                                    "tags": [s["desc"][:60], "asked:" + ",".join(ask)]}, ensure_ascii=False) + "\n")
            f.flush()
            ok += 1
    print(f"wrote {ok} conversations to {out}")


if __name__ == "__main__":
    main()
