"""Terms (term sheet / SAFE) and claims (deck) with verbatim quotes. LLM first, regex fallback."""
from __future__ import annotations

import re

from .llm import LLMUnavailable, chat_json
from .parse import NUM, to_number
from .types import TERM_KEYS, Claim, Term

MONEY = r"((?:[€$£]\s?)?" + NUM + r"(?:\s?(?:€|EUR|USD|euros?))?)"
PCT = r"(\d+(?:[.,]\d+)?\s?(?:%|percent))"
MULT = r"(\d+(?:\.\d+)?)\s?(?:x|×|times)\b"
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
MAX_CHARS = 40_000  # shortcut: long docs are cut to fit free-tier context; chunk pages if real docs exceed it


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _int(s: str) -> int:
    return WORDS.get(s.lower()) or int(s)


def _money(m):
    v = to_number(m.group(1))
    return v if v is not None and v >= 1000 else None  # "(1)" or a year fragment is not an amount


def _discount(m):
    v = to_number(m.group(1))
    return round(1 - v, 6) if v is not None and v > 0.5 else v  # YC "Discount Rate" 80% means a 20% discount


def _const(v):
    return lambda m: v


def _rx(p):
    return re.compile(p, re.I)


# key -> [(pattern, value from match)]; earlier patterns win, then earlier pages.
TERM_PATTERNS = {
    "instrument": [
        (_rx(r"post-money valuation cap"), _const("safe_post")),
        (_rx(r"simple agreement for future equity|\bSAFE\b"), _const("safe_pre")),
        (_rx(r"term sheet|pre-money valuation|series (?:seed|a) preferred|preferred (?:shares|stock)"), _const("priced")),
    ],
    "investment_amount": [
        (_rx(r"(?:purchase amount|investment amount|aggregate (?:investment|amount)|amount of (?:the )?investment|round size|amount raised)[^0-9€$£]{0,40}" + MONEY), _money),
        (_rx(MONEY + r"\s*\(the\s+[\"“]?purchase amount"), _money),
        (_rx(r"(?:will|shall) invest[^0-9€$£]{0,20}" + MONEY), _money),
    ],
    "valuation_cap": [(_rx(r"valuation cap[^0-9€$£.\n]{0,40}" + MONEY), _money)],  # stay inside the sentence
    "discount": [
        (_rx(r"discount(?: rate)?[^0-9%]{0,40}" + PCT), _discount),
        (_rx(PCT + r"\s+discount"), _discount),
    ],
    "pre_money_valuation": [(_rx(r"pre-money valuation(?: of)?[^0-9€$£]{0,40}" + MONEY), _money)],
    "option_pool_post_pct": [
        (_rx(r"(?:option|esop|employee)[^.%]{0,20}pool[^%]{0,120}?" + PCT), lambda m: to_number(m.group(1))),
        (_rx(PCT + r"[^.%]{0,40}(?:option|esop|employee)[^.%]{0,20}pool"), lambda m: to_number(m.group(1))),
    ],
    "liq_pref_multiple": [
        (_rx(MULT + r"[^.]{0,40}liquidation preference"), lambda m: float(m.group(1))),
        (_rx(r"liquidation preference[^.]{0,120}?" + MULT), lambda m: float(m.group(1))),
    ],
    "participating": [
        (_rx(r"non[- ]?participating"), _const(False)),
        (_rx(r"(?<!non-)(?<!non )\b(?:fully )?participating\b"), _const(True)),
        (_rx(r"\bparticipates\b"), _const(True)),  # "the Preferred participates with the Ordinary Shares"
    ],
    "participation_cap_multiple": [
        (_rx(r"participat\w*[^.]{0,80}?cap\w*[^.]{0,40}?" + MULT), lambda m: float(m.group(1))),
        (_rx(r"participat\w*[^.]{0,80}?(?:ends|stops|until|up to|limited)[^.]{0,80}?" + MULT), lambda m: float(m.group(1))),
    ],
    "anti_dilution": [
        (_rx(r"broad[- ]based weighted[- ]average|weighted[- ]average anti[- ]dilution"), _const("broad_weighted")),
        (_rx(r"full[- ]ratchet"), _const("full_ratchet")),
        (_rx(r"no anti[- ]dilution"), _const("none")),
    ],
    "pro_rata": [
        (_rx(r"(?:no|without) pro[- ]rata"), _const(False)),
        (_rx(r"pro[- ]rata"), _const(True)),
    ],
    "mfn": [(_rx(r"most favou?red nation|\bMFN\b"), _const(True))],
    "board_seats_investor": [
        # "3 members: 1 appointed by the Investors" must read 1, not the board size
        (_rx(r"\b(one|two|three|\d)\b\s+(?:\(\d\)\s+)?(?:\w+\s+)?(?:appointed|designated|elected|nominated) by (?:the )?(?:lead )?investors?"), lambda m: _int(m.group(1))),
        (_rx(r"investors?[^.]{0,60}?(?:appoint|designate|elect|nominate)\w*[^.]{0,20}?\b(one|two|three|\d)\b[^.]{0,20}?(?:director|board|member)"), lambda m: _int(m.group(1))),
        (_rx(r"\b(one|two|three|\d)\b\s+(?:\(\d\)\s+)?(?:board seats?|directors?|members?)[^.]{0,30}?(?:by|for|to) (?:the )?(?:lead )?investors?"), lambda m: _int(m.group(1))),
        (_rx(r"\b(one|two|three|\d)\b\s+investor (?:directors?|seats?|board seats?)"), lambda m: _int(m.group(1))),
    ],
    "founder_vesting_months": [
        (_rx(r"(\d+)[- ]months?\s+vesting"), lambda m: int(m.group(1))),
        (_rx(r"vest\w*[^.]{0,80}?(\d+)\s*months?(?![- ]?cliff)"), lambda m: int(m.group(1))),
        (_rx(r"vest\w*[^.]{0,60}?\b(four|three|two|\d)\b\s*(?:\(\d\)\s*)?years"), lambda m: _int(m.group(1)) * 12),
    ],
}

CLAIM_UNITS = {"runway_months": "months", "headcount": "people"}  # everything else is money
CLAIM_PATTERNS = {
    "runway_months": [
        (_rx(r"(\d+(?:\.\d+)?)\+?\s*months?\s+(?:of\s+)?runway"), 1),
        (_rx(r"runway[^0-9.]{0,40}(\d+(?:\.\d+)?)\s*months"), 1),
    ],
    "arr": [(_rx(MONEY + r"\s+ARR\b"), 1), (_rx(r"(?:\bARR\b|annual recurring revenue)[\s:of]{0,20}" + MONEY), 1)],
    "mrr": [(_rx(MONEY + r"\s+MRR\b"), 1), (_rx(r"(?:\bMRR\b|monthly recurring revenue)[\s:of]{0,20}" + MONEY), 1)],
    "monthly_burn": [
        (_rx(r"burn(?: rate)?[^0-9€$£.]{0,30}" + MONEY), 1),
        (_rx(MONEY + r"\s*(?:/|per|a)\s*month(?:ly)?\s+(?:net\s+)?burn"), 1),
    ],
    "cash": [(_rx(r"(?:\bcash\b(?!\s+(?:burn|runway|flow))(?: in bank| at bank| on hand)?|bank balance|tr[ée]sorerie)[\s:of]{0,20}" + MONEY), 1)],
    "raise_amount": [(_rx(r"(?:raising|\braise\b|round size|seeking)[^0-9€$£.]{0,30}" + MONEY), 1)],
    "headcount": [
        (_rx(r"\b(\d+)\s+(?:FTEs?|employees|people|team members)\b"), 1),
        (_rx(r"(?:headcount|team size)[\s:of]{0,10}(\d+)"), 1),
    ],
    "tam": [(_rx(r"\bTAM\b[\s:of]{0,20}" + MONEY), 1), (_rx(MONEY + r"\s+TAM\b"), 1)],
}


def _pages_text(pages: list[str]) -> str:
    text = "\n\n".join(f"=== PAGE {i} ===\n{p}" for i, p in enumerate(pages, 1))
    return text[:MAX_CHARS]


def _locate(quote: str, page, pages: list[str]) -> int | None:
    """1-based page holding the quote verbatim (whitespace-normalised); the claimed page is checked first."""
    q = norm(quote)
    if not q:
        return None
    order = ([int(page)] if str(page).isdigit() and 1 <= int(page) <= len(pages) else []) + list(range(1, len(pages) + 1))
    return next((p for p in order if q in norm(pages[p - 1])), None)


def _coerce(key: str, v):
    if v is None or v == "":
        return None
    if key in ("participating", "pro_rata", "mfn"):
        return v if isinstance(v, bool) else str(v).strip().lower() in ("true", "yes", "1")
    if key in ("instrument", "anti_dilution"):
        return str(v)
    n = to_number(v)
    if n is None:
        return None
    if key in ("discount", "option_pool_post_pct") and n > 1:
        n /= 100
    if key == "discount" and n > 0.5:  # same rule as the regex: an 80% "Discount Rate" is a 20% discount
        n = round(1 - n, 6)
    return int(n) if key in ("board_seats_investor", "founder_vesting_months") else n


def _quote_has(value: float, quote: str, pct: bool = False) -> bool:
    """True if a number in the quote equals value within 1 % (pct: a bare "20" also matches 0.20)."""
    nums = [n for m in re.finditer(NUM, quote, re.I) if (n := to_number(m.group(0))) is not None]
    nums += [n / 100 for n in nums] if pct else []
    return any(abs(n - value) <= 0.01 * abs(value) for n in nums)


def _from_quote(pats, quote: str, conv):
    """Re-derive a value from the quote alone with the regex patterns; None if none match."""
    for rx, x in pats:
        m = rx.search(quote)
        if m and (v := conv(x, m)) is not None:
            return v
    return None


def _check_term(key: str, value, quote: str):
    """LLM value if its quote supports it, else the value the regex reads from the quote, else None."""
    if isinstance(value, bool):  # booleans: the quote must carry the keyword with the same meaning
        return _from_quote(TERM_PATTERNS[key], quote, lambda fn, m: fn(m))
    if isinstance(value, (int, float)) and not _quote_has(value, quote, key in ("discount", "option_pool_post_pct")):
        return _from_quote(TERM_PATTERNS[key], quote, lambda fn, m: fn(m))
    return value


def _check_claim(metric: str, value: float, quote: str):
    if _quote_has(value, quote):
        return value
    return _from_quote(CLAIM_PATTERNS[metric], quote, lambda g, m: to_number(m.group(g)))


def regex_terms(pages: list[str]) -> dict[str, Term]:
    found = {}
    for key, pats in TERM_PATTERNS.items():
        for rx, fn in pats:  # pattern priority first (e.g. "non-participating" before "participating"), then page
            hit = next(((no, m) for no, p in enumerate(pages, 1) for m in [rx.search(p)] if m and fn(m) is not None), None)
            if hit:
                no, m = hit
                found[key] = Term(key, fn(m), quote=m.group(0).strip(), page=no, source="regex")
                break
    return found


def extract_terms(pages: list[str], use_llm: bool = True, **llm_kwargs) -> list[Term]:
    """One Term per TERM_KEYS entry. LLM quotes not found verbatim are dropped (regex fills those); values the quote does not support are re-read from the quote or become not_found."""
    terms: dict[str, Term] = {}
    if use_llm:
        try:
            data, _ = chat_json(
                system=("You read a startup financing document (term sheet or SAFE) and extract terms. "
                        "For each key, copy a short quote (under 200 characters) exactly as written in the document, "
                        "with its page number. If a key is absent, use value null and quote \"\". "
                        "Value rules: money as a number; percentages as fractions (20% -> 0.2); "
                        "instrument is safe_post, safe_pre or priced; anti_dilution is broad_weighted, full_ratchet or none; "
                        "participating, pro_rata, mfn are true/false; liq_pref_multiple 1x -> 1.0."),
                user=f"Keys: {', '.join(TERM_KEYS)}\n\n{_pages_text(pages)}",
                schema_hint='{"terms": [{"key": str, "value": number|string|bool|null, "quote": str, "page": int}]}',
                purpose="extract_terms", **llm_kwargs)
            for item in data.get("terms") or []:
                key = item.get("key") if isinstance(item, dict) else None
                if key not in TERM_KEYS or key in terms:
                    continue
                page = _locate(item.get("quote", ""), item.get("page"), pages)
                value = _coerce(key, item.get("value"))
                if page and value is not None:  # quote verified verbatim; now check the value against it
                    quote = norm(item["quote"])
                    value = _check_term(key, value, quote)
                    terms[key] = (Term(key, value, quote=quote, page=page, source="llm") if value is not None
                                  else Term(key, None, status="not_found", source="llm"))
        except LLMUnavailable:
            pass
    regex = regex_terms(pages)
    return [terms.get(k) or regex.get(k) or Term(k, None, status="not_found", source="regex") for k in TERM_KEYS]


def regex_claims(pages: list[str]) -> list[Claim]:
    claims = []
    for metric, pats in CLAIM_PATTERNS.items():
        for no, page in enumerate(pages, 1):
            for rx, g in pats:
                m = rx.search(page)
                v = to_number(m.group(g)) if m else None
                if v is not None:
                    unit = CLAIM_UNITS.get(metric, "USD" if "$" in m.group(0) else "EUR")
                    claims.append(Claim(metric, v, unit, quote=m.group(0).strip(), page=no))
                    break  # one claim per metric per page
    return claims


def extract_claims(pages: list[str], use_llm: bool = True, **llm_kwargs) -> list[Claim]:
    """Deck metrics with verbatim quotes. Unverified LLM quotes are dropped; regex adds metrics the LLM missed."""
    claims: list[Claim] = []
    checked: set[str] = set()
    if use_llm:
        try:
            data, _ = chat_json(
                system=("You read a startup pitch deck and list the numeric claims it makes about: "
                        f"{', '.join(CLAIM_PATTERNS)}. For each, copy a short quote exactly as written, with its page. "
                        "Values are plain numbers in full units (EUR 1.2M -> 1200000; 18 months -> 18). "
                        "Unit is EUR, USD, months or people. Skip metrics that are not stated."),
                user=_pages_text(pages),
                schema_hint='{"claims": [{"metric": str, "value": number, "unit": str, "quote": str, "page": int}]}',
                purpose="extract_claims", **llm_kwargs)
            for item in data.get("claims") or []:
                if not isinstance(item, dict) or item.get("metric") not in CLAIM_PATTERNS:
                    continue
                page = _locate(item.get("quote", ""), item.get("page"), pages)
                value = to_number(item.get("value"))
                if page and value is not None:
                    quote = norm(item["quote"])
                    checked.add(item["metric"])  # if the value check fails below, regex does not refill it
                    if (value := _check_claim(item["metric"], value, quote)) is not None:
                        unit = item.get("unit") or CLAIM_UNITS.get(item["metric"], "EUR")
                        claims.append(Claim(item["metric"], value, str(unit), quote=quote, page=page))
        except LLMUnavailable:
            pass
    have = {c.metric for c in claims} | checked
    return claims + [c for c in regex_claims(pages) if c.metric not in have]

