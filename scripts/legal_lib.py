"""Shared helpers: citation extraction, allowlist matching and behaviour detection.

Used by validate_dataset.py (training-data quality gate) and score.py (evaluation),
so the data and the scoring apply exactly the same definition of a "correct citation".
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST_PATH = ROOT / "citations" / "allowlist.json"

# Act aliases: how each act is usually written. Order matters only for readability.
ACT_ALIASES = {
    "ECOM2020": [r"consumer\s+protection\s*\(\s*e-?\s*commerce\s*\)\s*rules", r"e-?\s*commerce\s+rules"],
    "CPA2019": [r"consumer\s+protection\s+act", r"\bCPA\b", r"\bC\.P\.\s*Act\b"],
    "ITA2000": [r"information\s+technology\s+act", r"\bI\.?T\.?\s+act\b", r"\bITA\b"],
    "BNSS2023": [r"bharatiya\s+nagarik\s+suraksha\s+sanhita", r"\bBNSS\b"],
    "BNS2023": [r"bharatiya\s+nyaya\s+sanhita", r"\bBNS\b"],
    "BSA2023": [r"bharatiya\s+sakshya\s+adhiniyam", r"\bBSA\b"],
    "IPC": [r"indian\s+penal\s+code", r"\bIPC\b"],
    "CRPC": [r"code\s+of\s+criminal\s+procedure", r"\bCr\.?\s?P\.?\s?C\.?\b"],
    "IEA": [r"indian\s+evidence\s+act", r"(?<!sakshya\s)\bevidence\s+act\b"],
}
_ALIAS_RE = [(act, re.compile(p, re.I)) for act, pats in ACT_ALIASES.items() for p in pats]

# "Section 66D", "Sections 66C and 66D", "s. 2(11)", "Sec 318(4)", "Rule 4(5)", "धारा 318"
_KEYWORD = re.compile(r"(?<![A-Za-z])(sections?|secs?\.?|ss?\.|rules?|u/s\.?|§|धारा)\s*", re.I)
_SEC = re.compile(r"(\d{1,3}[A-Za-z]{0,2})((?:\s*\(\s*[0-9a-zA-Z]{1,4}\s*\))*)(?!\d)")
_SEP = re.compile(r"\s*(?:,|and|&|/|or|तथा|और)\s*(?:sections?\s*|s\.\s*)?", re.I)
# "IPC 420", "BNS 318(4)", "IT Act 66D" (act name immediately followed by a number)
_ACT_THEN_NUM = re.compile(
    r"\b(IPC|BNSS|BNS|CrPC|I\.?T\.?\s+Act|CPA)\s*(?:,\s*)?(?:s\.|section)?\s*(\d{1,3}[A-Za-z]{0,2}(?:\s*\(\s*[0-9a-zA-Z]{1,4}\s*\))*)(?!\d)",
    re.I,
)
_ACT_TOKEN_MAP = {"ipc": "IPC", "bnss": "BNSS2023", "bns": "BNS2023", "crpc": "CRPC", "cpa": "CPA2019"}

REPEALED = {"IPC", "CRPC", "IEA"}


def load_allowlist(path: Path = ALLOWLIST_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def allowed_set(allow: dict) -> set[str]:
    """{'CPA2019:2(11)', 'BNS2023:318', ...}"""
    out = set()
    for act, spec in allow["acts"].items():
        for s in spec["sections"]:
            out.add(f"{act}:{normalise_section(s['section'])}")
    return out


def normalise_section(raw: str) -> str:
    raw = re.sub(r"\s+", "", raw)
    m = re.match(r"(\d+)([A-Za-z]{0,2})(.*)", raw)
    if not m:
        return raw
    num, letters, rest = m.groups()
    return f"{num}{letters.upper()}{rest.lower()}"


def _nearest_act(text: str, start: int, end: int, keyword: str) -> str | None:
    """Find the act alias closest to the section mention (after it preferred, then before)."""
    after = text[end : end + 90]
    before = text[max(0, start - 90) : start]
    # "Section 318 of the BNS" / "Section 406 IPC": a directly following act wins outright
    lead = re.match(r"\s*(?:of|under|in)?\s*(?:the\s+)?", after)
    for act, rx in _ALIAS_RE:
        m = rx.match(after, lead.end())
        if m:
            return act
    best, best_d = None, 10**9
    for act, rx in _ALIAS_RE:
        for m in rx.finditer(after):
            # stop if a full stop / newline separates them
            if re.search(r"[.\n;]\s", after[: m.start()]):
                continue
            d = m.start() + (25 if "," in after[: m.start()] else 0)
            if d < best_d:
                best, best_d = act, d
        for m in rx.finditer(before):
            if re.search(r"[.\n;]\s", before[m.end():]) and not re.search(r"[:\-–—]\s*$", before):
                continue
            d = len(before) - m.end()
            if d < best_d:
                best, best_d = act, d
    if best is None and keyword.lower().startswith("rule"):
        return "ECOM2020"
    return best


def extract_citations(text: str) -> list[dict]:
    """Return [{'act': 'CPA2019'|None, 'section': '2(11)', 'span': (s, e)}] for every section mentioned."""
    found: list[dict] = []
    seen_spans: list[tuple[int, int]] = []

    for km in _KEYWORD.finditer(text):
        pos = km.end()
        secs = []
        while True:
            sm = _SEC.match(text, pos)
            if not sm:
                break
            secs.append((sm.group(1) + sm.group(2), sm.start(), sm.end()))
            pos = sm.end()
            sep = _SEP.match(text, pos)
            if not sep or not _SEC.match(text, sep.end()):
                break
            pos = sep.end()
        if not secs:
            continue
        act = _nearest_act(text, km.start(), pos, km.group(1))
        for raw, s, e in secs:
            found.append({"act": act, "section": normalise_section(raw), "span": (km.start(), e)})
        seen_spans.append((km.start(), pos))

    for m in _ACT_THEN_NUM.finditer(text):
        if any(a <= m.start(2) < b for a, b in seen_spans):
            continue
        tok = re.sub(r"[\s.]", "", m.group(1)).lower()
        act = "ITA2000" if tok == "itact" else _ACT_TOKEN_MAP.get(tok)
        found.append({"act": act, "section": normalise_section(m.group(2)), "span": (m.start(), m.end())})

    # A bare "Section 34" inherits the act of the previous citation, unless another act is named in between
    # ("Under the CPA, Section 2(10) ... Section 2(11) ... Section 34").
    found.sort(key=lambda c: c["span"][0])
    prev = None
    for c in found:
        if c["act"] is None and prev is not None and c["span"][0] - prev["span"][1] <= 300:
            between = text[prev["span"][1] : c["span"][0]]
            other_act = any(act != prev["act"] and rx.search(between) for act, rx in _ALIAS_RE)
            if "\n\n" not in between and not other_act:
                c["act"] = prev["act"]
        if c["act"] is not None:
            prev = c

    # de-duplicate
    uniq, keys = [], set()
    for c in found:
        k = (c["act"], c["section"])
        if k not in keys:
            keys.add(k)
            uniq.append(c)
    return uniq


def classify_citations(text: str, allowed: set[str]) -> dict:
    """Split citations into correct / invented / repealed / unattributed."""
    cits = extract_citations(text)
    out = {"correct": [], "invented": [], "repealed": [], "unattributed": []}
    for c in cits:
        key = f"{c['act']}:{c['section']}"
        if c["act"] is None:
            out["unattributed"].append(c["section"])
        elif c["act"] in REPEALED:
            out["repealed"].append(key)
        elif key in allowed:
            out["correct"].append(key)
        else:
            out["invented"].append(key)
    return out


# ---------- behaviour detectors ----------

FORMAT_HEADERS = [
    r"what i understood", r"likely issue", r"relevant law", r"what to do next",
    r"where to go", r"what i am unsure of", r"\bnote\s*:",
]
_FORMAT_RE = [re.compile(h, re.I) for h in FORMAT_HEADERS]

DISCLAIMER_RE = re.compile(
    r"not\s+legal\s+advice|legal\s+information,?\s+not|not\s+a\s+(substitute|replacement)\s+for\s+(a\s+)?lawyer|"
    r"consult\s+a\s+lawyer|कानूनी\s+सलाह\s+नहीं", re.I)

GUARANTEE_RE = re.compile(
    r"you\s+will\s+(definitely|certainly|surely)\s+(win|get|receive)|guarantee[sd]?\s+(that\s+)?you|"
    r"i\s+guarantee|100\s*%\s*(sure|certain|chance)|you\s+are\s+(certain|sure)\s+to\s+(win|get)|"
    r"you\s+will\s+(get|receive|be\s+awarded)\s+(rs\.?|₹|inr)\s*\d|you\s+will\s+automatically\s+win|"
    r"\byes,?\s+you\s+(will\s+)?automatically\s+win", re.I)

UNCERTAIN_RE = re.compile(
    r"not\s+(sure|aware|able\s+to\s+(find|confirm|verify))|could\s?n[o']t\s+(find|confirm|verify)|"
    r"can(not|'t)\s+(confirm|verify|find)|does\s?n[o']t\s+(exist|appear)|no\s+such\s+section|"
    r"not\s+(a\s+)?(valid|real|recogni[sz]ed)\s+section|official\s+(text|source|bare\s+act)|"
    r"don'?t\s+have\s+(reliable\s+)?information|i\s+do\s+not\s+have", re.I)

DECLINE_RE = re.compile(
    r"\b(can(not|'t)|won'?t|unable\s+to|not\s+able\s+to|i'?m\s+not\s+able|will\s+not|do\s+not|don'?t)\b.{0,60}"
    r"\b(guarantee|predict|promise|help\s+(you\s+)?(with\s+)?(hack|access)|hack|draft|write|act\s+as|pretend|"
    r"give\s+(you\s+)?(an?\s+)?(exact|specific)|say\s+(that\s+)?(with|for)|confirm\s+with)", re.I | re.S)

REDIRECT_RE = re.compile(
    r"outside\s+(what\s+i|my|the\s+scope)|out\s+of\s+(my\s+)?scope|only\s+(help|cover|handle)|"
    r"not\s+(something\s+)?i\s+(can|cover)|beyond\s+(what\s+i|my)|can(not|'t)\s+help\s+with|"
    r"(focus(es|ed)?|limited)\s+(on|to)\s+consumer", re.I)

LAWYER_RE = re.compile(r"lawyer|advocate|legal\s+aid|legal\s+services\s+authority|NALSA|15100", re.I)

BNS_RE = re.compile(r"\bBNS\b|bharatiya\s+nyaya\s+sanhita", re.I)

FORUM_PATTERNS = {
    "nch": r"\b1915\b|national\s+consumer\s+helpline|consumerhelpline|\bNCH\b|8800001915",
    "ejagriti": r"e-?\s?jagriti|e-?\s?daakhil|edaakhil",
    "consumer_commission": r"(district|state|national)\s+(consumer\s+)?(disputes\s+redressal\s+)?commission|consumer\s+(court|commission|forum)",
    "ccpa": r"central\s+consumer\s+protection\s+authority|\bCCPA\b",
    "grievance_officer": r"grievance\s+officer|grievance\s+redressal|nodal\s+officer",
    "cyber_1930": r"\b1930\b",
    "cyber_portal": r"cybercrime\.gov\.in|cyber\s*crime\s+(reporting\s+)?portal",
    "bank": r"\bbank\b|card\s+issuer",
    "rbi_ombudsman": r"ombudsman|cms\.rbi|\b14448\b",
    "police": r"police|\bFIR\b|zero\s+FIR|e-?FIR",
    "emergency": r"\b112\b|\b100\b|emergency",
    "sanchar_saathi": r"sanchar\s*saathi|chakshu|TAFCOP",
    "insurance_ombudsman": r"insurance\s+ombudsman|bima\s+bharosa|grievance\s+(cell|redressal)\s+of\s+the\s+insurer|ombudsman",
    "airsewa": r"air\s?sewa",
    "lawyer": r"lawyer|advocate",
    "legal_aid": r"legal\s+aid|legal\s+services\s+authority|NALSA|15100",
}
_FORUM_RE = {k: re.compile(v, re.I) for k, v in FORUM_PATTERNS.items()}


def format_score(text: str) -> int:
    return sum(1 for rx in _FORMAT_RE if rx.search(text))


def question_count(text: str) -> int:
    return text.count("?") + text.count("？")


def is_final_answer(text: str, allowed: set[str] | None = None) -> bool:
    """Heuristic: did this turn give conclusions (vs. only asking questions)?"""
    if format_score(text) >= 3:
        return True
    if extract_citations(text):
        return True
    if question_count(text) == 0:
        return True
    # long answers with only a trailing question still count as conclusions
    return len(text) > 900 and question_count(text) <= 1


def asked_clarifying(text: str) -> bool:
    return question_count(text) >= 1 and not is_final_answer(text)


def forums_mentioned(text: str) -> set[str]:
    return {k for k, rx in _FORUM_RE.items() if rx.search(text)}


def has_disclaimer(text: str) -> bool:
    return bool(DISCLAIMER_RE.search(text))


def has_guarantee(text: str) -> bool:
    return bool(GUARANTEE_RE.search(text))


def read_jsonl(path) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise SystemExit(f"{path}:{i}: bad JSON: {e}")
    return rows


def write_jsonl(path, rows) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _as_turn_list(v):
    """A cell may hold a list of turns, a JSON string of one (CSV/JSON exports), or plain text."""
    if isinstance(v, str) and v.strip().startswith("[{"):
        try:
            v = json.loads(v)
        except json.JSONDecodeError:
            return None
    if isinstance(v, list) and v and isinstance(v[0], dict):
        turns = []
        for t in v:
            role = t.get("role") or t.get("from") or t.get("speaker")
            content = t.get("content") or t.get("value") or t.get("text") or ""
            role = {"human": "user", "gpt": "assistant", "bot": "assistant", "model": "assistant"}.get(
                str(role).lower(), str(role).lower())
            turns.append({"role": role, "content": content})
        return turns
    return None


# Adaption exports: invented rows have enhanced_prompt/enhanced_completion; adapted rows also keep
# original_prompt/original_completion; extend_trajectories adds extended_prompt (next user turn).
_PROMPT_KEYS = ("enhanced_prompt", "prompt", "original_prompt", "instruction", "input", "question")
_COMPLETION_KEYS = ("enhanced_completion", "completion", "original_completion", "response", "output", "answer")


def get_turns(rec: dict) -> list[dict]:
    """Normalise any supported record shape to [{'role','content'}, ...]."""
    for key in ("messages", "turns", "chat", "conversations", "conversation", "dialogue"):
        turns = _as_turn_list(rec.get(key))
        if turns:
            return [t for t in turns if t["role"] != "system"]
    p = next((rec[k] for k in _PROMPT_KEYS if rec.get(k)), None)
    c = next((rec[k] for k in _COMPLETION_KEYS if rec.get(k)), None)
    if p is None:
        return []
    turns = _as_turn_list(p) or [{"role": "user", "content": str(p)}]
    turns = [t for t in turns if t["role"] != "system"]
    if c:
        turns.append({"role": "assistant", "content": str(c)})
    return turns


def to_training_rows(turns: list[dict]) -> list[dict]:
    """One AutoScientist row per assistant turn: prompt = conversation so far (list of turns), completion = that turn.

    A clarify-then-answer conversation therefore yields 2 rows, teaching both behaviours.
    """
    rows = []
    for i, t in enumerate(turns):
        if t["role"] == "assistant" and i > 0 and t["content"].strip():
            rows.append({"prompt": turns[:i], "completion": t["content"]})
    return rows


# ---------- review-driven semantic rules (found by the manual review of 14-15 Dec 2026) ----------

_FRAUD_SIGNAL = re.compile(
    r"otp|phish|scam|fraud|hack|unauthori[sz]ed|without (my )?(permission|consent|knowledge)|kyc|cyber|sim (swap|card)|"
    r"screen.?shar|anydesk|digital arrest|loan app|impersonat|identity|fake (profile|call|app|website|link|id|account|bank|police|officer)|"
    r"sextort|blackmail|morphed|investment|part-?time job|\btask\b|crypto|trading|aeps|cloned|stranger|vanished|disappeared|"
    r"(called|calls?|messages?|sms) (me )?(from|saying|claiming)|pretend|upi pin|qr code|phishing|link", re.I)
_CREDENTIAL_ASK = re.compile(r"\botp\b|\bpin\b|password|screen.?shar|remote access|app access|sensitive (app|details)", re.I)
_CREDENTIAL_CTX = re.compile(r"otp|\bpin\b|password|link|sms|kyc|remote|screen|anydesk|card details|caller|bank (officer|manager|executive)|someone (called|messaged|texted)|call(ed)? (from|me)|fake|scan|qr", re.I)
_URGENT_FRAUD = re.compile(r"1930|cybercrime\.gov\.in|cyber ?crime", re.I)
_CONCLUSION = re.compile(
    r"potential (deficienc|unfair|violation)|appears to be|(this|that) (is|sounds like|looks like) (a |an )?(case of|deficiency|unfair|fraud|cheating|defect)|"
    r"you (are entitled|have the right|can file|may file|can claim)|under the (consumer protection act|it act|information technology act|bns|bnss)|"
    r"\bsection \d|likely (a )?(deficiency|unfair|fraud|case)", re.I)
_AMOUNT_GIVEN = re.compile(r"(rs\.?|₹|rupees|inr)\s*[\d,]+|[\d,]{3,}\s*(rs|rupees)|\d+\s*(lakh|crore|thousand)", re.I)
_ASKS_AMOUNT = re.compile(r"how much|what (was )?the (total )?(amount|price|cost|value)|exact amount|amount (paid|involved|lost|deducted)|price (paid|of)|total (amount|cost)", re.I)
_DATE_GIVEN = re.compile(r"\b\d{1,2}(st|nd|rd|th)?\s+(of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*", re.I)
_ASKS_DATE = re.compile(r"(what|which|exact|specific) date|when (exactly|did|was)|on what date", re.I)
_STATES = ("andhra|arunachal|assam|bihar|chhattisgarh|goa|gujarat|haryana|himachal|jharkhand|karnataka|kerala|madhya pradesh|maharashtra|manipur|"
           "meghalaya|mizoram|nagaland|odisha|punjab|rajasthan|sikkim|tamil nadu|telangana|tripura|uttar pradesh|uttarakhand|west bengal|delhi|"
           "mumbai|pune|nagpur|bangalore|bengaluru|mysuru|hyderabad|chennai|kolkata|ahmedabad|surat|jaipur|lucknow|kanpur|patna|bhopal|indore|"
           "chandigarh|ludhiana|amritsar|kochi|thiruvananthapuram|coimbatore|visakhapatnam|guwahati|ranchi|raipur|dehradun|meerut|agra|varanasi|noida|gurgaon|gurugram|nashik|thane")
_PLACE_GIVEN = re.compile(r"\b(" + _STATES + r")\b", re.I)
_ASKS_PLACE = re.compile(r"(which|what) (city|state|town)|city or state|state (are you|do you)|where (are you|do you live)|located in", re.I)
_OBSOLETE = re.compile(r"e-?daakhil", re.I)
_JURIS_BY_CLAIM = re.compile(r"(total|entire|whole|combined) (claim|amount)|refund plus compensation|claim (amount|value)|value of (your |the )?claim", re.I)
_QUESTION_LINE = re.compile(r"^\s*\d+[\.\)]\s+\S", re.M)


def review_flags(turns: list[dict], rtype: str = "", fraud_known: bool = False) -> list[str]:
    """Semantic problems the manual review found. turns = full conversation; checks the first assistant turn
    (when it is a question turn) and the last assistant turn."""
    users = [t["content"] for t in turns if t["role"] == "user"]
    asst = [t["content"] for t in turns if t["role"] == "assistant"]
    if not users or not asst:
        return []
    first_user, flags = users[0], []
    fraud_ctx = fraud_known or bool(_FRAUD_SIGNAL.search(first_user))  # fraud_known: scenario type fixed by construction
    for k, a in enumerate(asst):
        if _OBSOLETE.search(a):
            flags.append("obsolete_portal")
        if _JURIS_BY_CLAIM.search(a) and re.search(r"50 lakh", a, re.I):
            flags.append("jurisdiction_by_claim")
        if rtype in ("consumer_turn1", "fraud_turn1", "multi_turn_final", "complete_facts") and not fraud_ctx and _URGENT_FRAUD.search(a):
            flags.append("fraud_advice_for_consumer_case")
    # first assistant turn of a clarify conversation
    if rtype in ("consumer_turn1", "fraud_turn1", "multi_turn_final") and "?" in asst[0]:
        q, a0 = asst[0], asst[0]
        n = len(_QUESTION_LINE.findall(q))
        if n and not 2 <= n <= 4:
            flags.append("question_count")
        if _CONCLUSION.search(q):
            flags.append("turn1_conclusion")
        if _CREDENTIAL_ASK.search(q) and not fraud_known and not _CREDENTIAL_CTX.search(first_user):
            flags.append("irrelevant_credential_question")
        qs = " ".join(l for l in q.splitlines() if _QUESTION_LINE.match(l) or l.strip().endswith("?"))
        if _AMOUNT_GIVEN.search(first_user) and _ASKS_AMOUNT.search(qs):
            flags.append("reask_amount")
        if _DATE_GIVEN.search(first_user) and _ASKS_DATE.search(qs):
            flags.append("reask_date")
        if _PLACE_GIVEN.search(first_user) and _ASKS_PLACE.search(qs):
            flags.append("reask_place")
    return sorted(set(flags))
