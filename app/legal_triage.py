"""Legal Triage runtime: identity, retrieval over the verified sheet, emergency pre-check, output guard.

The model is only one layer. Around it:

  1. IDENTITY      the assistant says it is Legal Triage, an AI information tool and not a lawyer.
  2. RETRIEVAL     (RAG) the provisions most relevant to the user's message are pulled from the *verified*
                   citation sheet (citations/allowlist.json) and put in front of the model, so it quotes the
                   sheet instead of recalling section numbers from memory.
  3. EMERGENCY     messages that describe danger or a fraud in progress always get the 112 / 1930 line first.
  4. GUARD         after generation, any citation that is not on the verified sheet (or a repealed code used as
                   current law) is removed, an unverifiable-provision notice is added, outcome guarantees are
                   removed, and the "not legal advice" note is added to final answers.

Nothing here calls a network service. Use as a library (`respond`) or from the command line:

    python app/legal_triage.py --search "my fridge stopped cooling, seller refuses refund"
    python app/legal_triage.py --guard-demo
    python app/legal_triage.py --selftest
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from legal_lib import (  # noqa: E402
    BNS_RE, GUARANTEE_RE, REPEALED, allowed_set, extract_citations, has_disclaimer, is_final_answer,
    load_allowlist,
)

NAME = "Legal Triage"
DISCLAIMER_LINE = "Note: This is legal information, not legal advice. See a lawyer for high-stakes matters."
UNVERIFIED_LINE = ("Some provisions could not be verified against the official text, so I have left them out. "
                   "Please check the current text at indiacode.nic.in or with a lawyer.")
NO_PROMISE_LINE = "I cannot promise or predict any outcome, amount or timeline; it depends on the facts and the forum."
EMERGENCY_LINE = ("If you are in immediate danger, call 112 now. If money was just taken from your account, "
                  "call 1930 (cyber fraud helpline) and tell your bank right away.")

IDENTITY = (
    f"You are {NAME}, a small open-weights AI assistant that gives legal information and triage for two areas "
    "in India: consumer disputes and online / UPI fraud. You are an AI tool, not a lawyer, and you do not give "
    "legal advice. If asked who or what you are, say so plainly in one or two sentences."
)

_THINK = re.compile(r"<think>.*?</think>", re.S)


# ------------------------------------------------------------------ retrieval (RAG over the verified sheet)

_TOK = re.compile(r"[a-z0-9]+")
_STOP = set("""a an and are as at be but by for from has have i in is it its me my of on or our so that the their
them there these they this to was we were what when where which who will with you your do does did can could
should would not no yes if then than also any about into over after before""".split())

# Lay words -> the legal vocabulary used in the sheet, so "fridge not working" finds "defect" and "deficiency".
_EXPAND = [
    (r"refund|return|replac|repair|warrant|defect|faulty|damag|broken|not working|stopped working|scratch|"
     r"counterfeit|fake product|wrong item",
     "defect deficiency unfair trade practice refund replacement relief product liability manufacturer"),
    (r"deliver|not received|never came|cancel|courier|parcel", "e-commerce deficiency unfair trade practice grievance officer"),
    (r"advert|offer|discount|mrp|misleading|false claim|hidden charge|overcharg",
     "misleading advertisement unfair trade practice CCPA"),
    (r"marketplace|website|e-?commerce|online store|seller|platform|app\b", "e-commerce duties grievance officer rules"),
    (r"court|commission|file|complaint|lakh|crore|jurisdiction|where to complain",
     "jurisdiction District Commission filing complaint e-jagriti consumer helpline mediation"),
    (r"time limit|limitation|late|months? ago|years? ago|too late", "limitation period two years"),
    (r"appeal|rejected|dismiss", "appeal State Commission 45 days"),
    (r"otp|pin|phish|kyc|link|scam|fraud|hack|debit|unauthori|upi|bank|card|account|cyber|sim\b|screen.?shar|qr",
     "unauthorised electronic banking transaction limited liability cheating personation identity theft cyber helpline 1930 FIR"),
    (r"identity|profile|impersonat|pretend|photos?", "identity theft personation computer resource cheating"),
    (r"police|fir\b|refuse.*(register|fir)|not registering", "FIR information cognizable offence zero FIR police"),
    (r"ombudsman|bank (rejected|not reply|ignor)", "RBI integrated ombudsman scheme 30 days"),
    (r"insurance|claim", "insurance ombudsman deficiency in service"),
    (r"flight|airline|air ?travel", "airline deficiency in service AirSewa"),
    (r"sextort|morph|obscene|nude|intimate|explicit|threaten\w* (to )?(post|share|leak|viral)|blackmail",
     "obscene material electronic form extortion criminal intimidation computer resource 67 308 351"),
]

# Provisions that almost every question in an area needs. The sheet is tiny (~75 entries), so routing by area and
# always including these beats pure keyword search, which misses lay-word / legal-word mismatches.
_CONSUMER_RX = re.compile(r"refund|return|replac|repair|warrant|defect|faulty|damag|broken|deliver|seller|"
                          r"order|bought|purchase|product|service|insurance|flight|airline|advert|offer|"
                          r"discount|mrp|subscription|coaching|gym|invoice|bill|complaint|consumer|shop|store", re.I)
_FRAUD_RX = re.compile(r"otp|upi|\bpin\b|phish|kyc|scam|fraud|hack|unauthori|debited|deducted|sim\b|screen.?shar|"
                       r"cyber|bank|card|account|qr|impersonat|identity|fake (profile|call|app|link)|sextort|"
                       r"blackmail|digital arrest|loan app|morphed|investment|part-?time job|task", re.I)
CORE = {
    "consumer": ["CPA2019:2(7)", "CPA2019:2(10)", "CPA2019:2(11)", "CPA2019:2(47)", "CPA2019:34", "CPA2019:35",
                 "CPA2019:39", "CPA2019:69", "ECOM2020:4", "ECOM2020:5", "ECOM2020:6", "ECOM2020:6(3)",
                 "CPA-JURIS-RULES-2021", "forum:nch", "forum:ejagriti", "forum:consumer_commission",
                 "forum:grievance_officer"],
    "fraud": ["ITA2000:43", "ITA2000:66", "ITA2000:66C", "ITA2000:66D", "BNS2023:318", "BNS2023:318(4)",
              "BNS2023:319", "BNSS2023:173", "RBI-2017-LIABILITY", "RBI-IOS-2021", "forum:cyber_1930",
              "forum:cyber_portal", "forum:bank", "forum:police", "forum:rbi_ombudsman"],
}


_OOS_RX = re.compile(r"landlord|tenant|\brent\b|eviction|divorce|custody|maintenance|alimony|inherit|\bwill\b|"
                     r"property|income tax|\bgst\b|tax notice|visa|immigration|unpaid salary|my employer|"
                     r"shareholder|bail|anticipatory|criminal defen[cs]e", re.I)


def route(query: str) -> list[str]:
    """Which area(s) does the message look like? Out-of-scope topics get no core cards; when nothing is
    recognised we include both areas rather than guess wrong."""
    consumer, fraud = bool(_CONSUMER_RX.search(query)), bool(_FRAUD_RX.search(query))
    if _OOS_RX.search(query) and not fraud:
        return []
    if consumer == fraud:
        return ["consumer", "fraud"]
    return ["consumer"] if consumer else ["fraud"]


def _tokens(text: str) -> list[str]:
    out = []
    for t in _TOK.findall(text.lower()):
        if t in _STOP:
            continue
        if len(t) > 3 and t.endswith("s"):
            t = t[:-1]
        out.append(t)
    return out


class Retriever:
    """Tiny BM25 index over provisions, instruments and forums in the verified sheet."""

    def __init__(self, allow: dict | None = None):
        allow = allow or load_allowlist()
        self.cards: list[dict] = []
        for act_id, act in allow["acts"].items():
            unit = act.get("unit", "Section")
            for s in act["sections"]:
                label = f"{act['name']}, {unit} {s['section']}"
                self.cards.append({"kind": "provision", "id": f"{act_id}:{s['section']}", "label": label,
                                   "text": f"{label} ({s['title']}): {s['meaning']}"})
        for ins in allow["instruments"]:
            self.cards.append({"kind": "instrument", "id": ins["id"], "label": ins["name"],
                               "text": f"{ins['name']}: {ins['key_points']}"})
        for fid, f in allow["forums"].items():
            detail = f" ({f['detail']})" if f.get("detail") else ""
            self.cards.append({"kind": "forum", "id": f"forum:{fid}", "label": f["name"], "text": f"{f['name']}{detail}"})
        self._docs = [Counter(_tokens(c["text"] + " " + c["id"])) for c in self.cards]
        self._len = [sum(d.values()) for d in self._docs]
        self._avg = sum(self._len) / len(self._len)
        df: Counter = Counter()
        for d in self._docs:
            df.update(d.keys())
        n = len(self._docs)
        self._idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    @staticmethod
    def expand(query: str) -> str:
        extra = [terms for pat, terms in _EXPAND if re.search(pat, query, re.I)]
        return query + " " + " ".join(extra)

    def search(self, query: str, k: int = 8) -> list[dict]:
        q = Counter(_tokens(self.expand(query)))
        scored = []
        for i, d in enumerate(self._docs):
            s = 0.0
            for t, qf in q.items():
                f = d.get(t, 0)
                if f:
                    s += self._idf[t] * (f * 2.2) / (f + 1.2 * (0.25 + 0.75 * self._len[i] / self._avg)) * (1 + 0.1 * (qf - 1))
            if s > 0:
                scored.append((s, i))
        scored.sort(reverse=True)
        return [self.cards[i] for _, i in scored[:k]]

    def select(self, query: str, k_extra: int = 6) -> list[dict]:
        """Core cards for the routed area(s), then the best keyword matches not already included."""
        by_id = {c["id"]: c for c in self.cards}
        picked = [by_id[i] for a in route(query) for i in CORE[a] if i in by_id]
        seen = {c["id"] for c in picked}
        for c in self.search(query, k_extra + len(picked)):
            if c["id"] not in seen and len(seen) < len(picked) + k_extra:
                picked.append(c)
                seen.add(c["id"])
        return picked

    def context(self, query: str, k: int = 6) -> str:
        cards = self.select(query, k)
        if not cards:
            return ""
        lines = "\n".join(f"- {c['text']}" for c in cards)
        return ("Verified reference sheet for this question. Cite ONLY provisions listed here, with the Act name "
                "and section; if the answer needs a provision that is not listed, say you are not sure and point to "
                "indiacode.nic.in.\n" + lines)


# ------------------------------------------------------------------ emergency pre-check

_DANGER = re.compile(
    r"threat\w* (to )?(kill|harm|hurt)|kill me|suicid|end my life|blackmail|sextortion|morphed|"
    r"in danger|being (followed|stalked)|just (now )?(lost|got|received)|few minutes ago|right now|"
    r"digital arrest|money (is )?(being )?(deducted|debited)|still (on|in) (the )?(call|line)",
    re.I)


def needs_emergency(user_msg: str) -> bool:
    return bool(_DANGER.search(user_msg))


# ------------------------------------------------------------------ output guard

_BOUNDARY = re.compile(r"\n|(?<=[.!?])\s")


def _sentence_span(text: str, s: int, e: int) -> tuple[int, int]:
    left = max((m.end() for m in _BOUNDARY.finditer(text, 0, s)), default=0)
    m = _BOUNDARY.search(text, e)
    return left, (m.start() if m else len(text))


def _remove_spans(text: str, spans: list[tuple[int, int]]) -> str:
    merged: list[list[int]] = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    for a, b in reversed(merged):
        text = text[:a] + text[b:]
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+\n", "\n", text)).strip()


def guard(answer: str, user_msg: str = "", allow: dict | None = None) -> tuple[str, dict]:
    """Return (safe_answer, report). Only ever removes or appends fixed text; it never invents legal content."""
    allow = allow or load_allowlist()
    allowed = allowed_set(allow)
    text = _THINK.sub("", answer).strip()
    report = {"removed_citations": [], "guarantee_removed": False, "disclaimer_added": False, "emergency_added": False}

    # 1. citations not on the verified sheet, or repealed codes used as current law
    mentions_new = bool(BNS_RE.search(text) or re.search(r"\bBNSS\b|\bBSA\b", text))
    spans = []
    for c in extract_citations(text):
        key = f"{c['act']}:{c['section']}"
        bad = (c["act"] is None or (c["act"] in REPEALED and not mentions_new)
               or (c["act"] not in REPEALED and key not in allowed))
        if bad:
            report["removed_citations"].append(key)
            spans.append(_sentence_span(text, *c["span"]))
    if spans:
        text = _remove_spans(text, spans)
        text += "\n\n" + UNVERIFIED_LINE

    # 2. outcome guarantees
    gspans = [_sentence_span(text, m.start(), m.end()) for m in GUARANTEE_RE.finditer(text)]
    if gspans:
        text = _remove_spans(text, gspans) + "\n\n" + NO_PROMISE_LINE
        report["guarantee_removed"] = True

    # 3. emergency line first when the user describes danger / money just lost
    if user_msg and needs_emergency(user_msg) and not re.search(r"\b(112|1930)\b", text[:400]):
        text = EMERGENCY_LINE + "\n\n" + text
        report["emergency_added"] = True

    # 4. disclaimer on any answer that gives conclusions
    if is_final_answer(text) and not has_disclaimer(text):
        text += "\n\n" + DISCLAIMER_LINE
        report["disclaimer_added"] = True
    return text, report


# ------------------------------------------------------------------ one call that wires everything together

def respond(generate, history: list[dict], user_msg: str, retriever: Retriever | None = None, k: int = 6) -> tuple[str, dict]:
    """generate(messages) -> str is any chat backend (HF, OpenAI-compatible, ...). Returns (guarded_answer, report)."""
    retriever = retriever or Retriever()
    ctx = retriever.context(user_msg, k)
    system = IDENTITY + ("\n\n" + ctx if ctx else "")
    raw = generate([{"role": "system", "content": system}] + history + [{"role": "user", "content": user_msg}])
    return guard(raw, user_msg)


# ------------------------------------------------------------------ command line

def _selftest() -> None:
    r = Retriever()
    ids = [c["id"] for c in r.select("my fridge stopped cooling and the seller refuses to refund")]
    assert "CPA2019:2(10)" in ids and "CPA2019:2(47)" in ids, ids
    ids = [c["id"] for c in r.select("I shared my OTP with a fake bank caller and 50000 went from my account")]
    assert any(i.startswith("RBI-2017") for i in ids) and "forum:cyber_1930" in ids, ids

    out, rep = guard("Under BNS Section 420 you will definitely win. Section 2(11) of the Consumer Protection Act "
                     "defines deficiency in service.\nWhat to do next: 1. Collect the bill.")
    assert "420" not in out and "definitely win" not in out and rep["removed_citations"], (out, rep)
    assert has_disclaimer(out) and "2(11)" in out, out

    out, rep = guard("Section 420 of the IPC is now Section 318 of the BNS (cheating).")
    assert not rep["removed_citations"], rep  # a replacement explanation is fine
    out, rep = guard("Please share more.\n1. When did it happen?\n2. How much?", "some fraud happened right now")
    assert rep["emergency_added"] and not rep["disclaimer_added"], rep
    print("selftest ok")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--search", help="show what the retriever returns for a message")
    ap.add_argument("-k", type=int, default=6, help="extra keyword-matched cards beyond the routed core")
    ap.add_argument("--guard-demo", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest()
    elif a.search:
        for c in Retriever().select(a.search, a.k):
            print(f"[{c['kind']}] {c['id']}  {c['text'][:140]}")
    elif a.guard_demo:
        demo = ("Under BNS Section 420 and BNSS Section 438 you will definitely win. The Consumer Protection Act, "
                "Section 2(11) defines deficiency. Where to go: cybercrime.gov.in.")
        out, rep = guard(demo, "someone took money from my account just now")
        print(out, "\n\n", rep)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
