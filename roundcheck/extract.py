"""Terms (term sheet / SAFE) and claims (deck) with verbatim quotes. LLM first, regex fallback."""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

from . import llm
from .llm import MAX_INPUT_CHARS, LLMUnavailable, chat_json
from .parse import LABELS as MODEL_LABELS, NUM, burn_months, to_number
from .types import TERM_KEYS, Claim, Term

MONEY = r"((?:[€$£]\s?)?" + NUM + r"(?:\s?(?:€|EUR|USD|euros?))?)"
PCT = r"(\d+(?:[.,]\d+)?\s?(?:%|percent))"
MULT = r"(\d+(?:[.,]\d+)?)\s?(?:x|×|times|fois)(?!\w)"
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
         "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5}
MAX_CHARS = MAX_INPUT_CHARS - 1_000  # room for the key list; shortcut: long docs are cut to fit free-tier context; chunk pages if real docs exceed it
MIN_QUOTE = 8  # shorter LLM "quotes" (a digit, a word) match almost any page, so they prove nothing on their own...
# ...unless they are a whole cell/token on a line that also names the key (checked in code, see _cell_line).
MAX_WORKERS = 2  # documents read in parallel by extract_many; 2 keeps free tiers (OpenRouter :free ~20 req/min) safe
# Number words a quote may use for a count or multiple ("One times", "deux sièges"). Not French "un/une": they are
# also the article "a", so they would make almost any French sentence look like it says 1.
NUM_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
             "nine": 9, "ten": 10, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "sept": 7, "huit": 8, "dix": 10}
NEG = re.compile(r"\b(?:no|not|non|none|nil|without|nothing|n/a|pas|sans|aucune?)\b|\bnon-", re.I)
YES_CELL = {"yes", "y", "true", "oui", "included", "applies"}
NO_CELL = {"no", "n", "none", "non", "false", "nil", "n/a", "-", "–", "—", "not applicable", "aucun", "aucune"}
ENUMS = {"instrument": ("safe_post", "safe_pre", "priced"), "anti_dilution": ("broad_weighted", "full_ratchet", "none")}
ENUM_ALIASES = {"post_money_safe": "safe_post", "pre_money_safe": "safe_pre", "priced_round": "priced",
                "broad_based_weighted_average": "broad_weighted", "weighted_average": "broad_weighted",
                "broad_weighted_average": "broad_weighted", "ratchet": "full_ratchet"}
FRENCH_HINT = ("The document may be in French. BSA AIR is the French SAFE: instrument safe_post if the "
               "valorisation plafond is post-money, else safe_pre. montant de souscription = investment_amount; "
               "valorisation plafond = valuation_cap; décote = discount; valorisation pré-money = pre_money_valuation; "
               "préférence de liquidation = liq_pref; participative / non participative = participating true/false; "
               "clause de ratchet = anti_dilution; droit de préemption = pro_rata; nation la plus favorisée = mfn; "
               "acquisition progressive = vesting; pool d'options / BSPCE = option pool. French numbers: "
               "'1 500 000 €' = 1500000, '1,5 M€' = 1500000, '250 k€' = 250000, '20 %' = 0.2.")
# Shown by the UI next to the Term/Claim cards: text cut before the LLM call, LLM unavailable, ...
# Kept for compatibility; new callers pass warnings=[] to extract_terms / extract_claims instead.
LAST_WARNINGS: list[str] = []
REQUIRED_FOR_MATHS = {"priced": ("investment_amount", "pre_money_valuation"),
                      "safe_post": ("investment_amount", "valuation_cap"), "safe_pre": ("investment_amount", "valuation_cap")}
# Keys a document of this instrument normally states. Missing after LLM + regex -> asked in the follow-up call,
# and listed by expected_missing() so the app can ask the founder to check them.
EXPECTED_KEYS = {"priced": ("investment_amount", "pre_money_valuation", "liq_pref_multiple", "participating",
                            "option_pool_post_pct", "anti_dilution", "board_seats_investor"),
                 "safe_post": ("investment_amount", "valuation_cap", "discount", "mfn", "pro_rata"),
                 "safe_pre": ("investment_amount", "valuation_cap", "discount", "mfn", "pro_rata")}
# Terms a document can state without naming them ("may buy its share of the next round"). Code cannot read the value from
# such a quote; when two AI answers agree on it, it is kept with a note, so the founder must check that one sentence.
MEANING_KEYS = ("participating", "pro_rata", "mfn", "anti_dilution")
# Not stated in every document, so a missing one is asked about only when the text hints at it.
ALSO_ASK = {"pro_rata": r"(?:next|future|later|subsequent|follow-?on)\s+(?:\w+\s+){0,2}(?:financing|round|issue|right)|pro[- ]?rata|proportion",
            "participation_cap_multiple": r"(?:up to|limited to|capped at|maximum of|total of|until)[^.;]{0,60}?\d(?:\.\d)?\s*x"}
# Pages worth re-sending for a key the first pass missed (shortcut: keyword pick, all pages if none match).
REPAIR_HINTS = {"investment_amount": r"amount|invest|raise|round|ticket|check|proceeds|financing|montant|souscription|lev[ée]e",
                "pre_money_valuation": r"pre[- ]?money|valuation|valori[sz]ation", "valuation_cap": r"\bcap\b|plafond|valuation|valorisation",
                "liq_pref_multiple": r"liquidat|preference|pr[ée]f[ée]rence", "participating": r"particip|liquidat|preference",
                "option_pool_post_pct": r"pool|option|esop|bspce", "anti_dilution": r"dilution|ratchet|pond[ée]r",
                "board_seats_investor": r"board|director|conseil|si[èe]ge", "discount": r"discount|d[ée]cote",
                "mfn": r"most favou?red|\bMFN\b|nation", "pro_rata": r"pro[- ]?rata|pr[ée]emption"}
# Words that name each key on a line or table row. A bare cell quote ("12%", "1x", "No") is accepted only on a
# line holding one of these; booleans read by polarity need them too. The same keyword lists as REPAIR_HINTS
# (written before held-out set 4), with the boolean keys narrowed to their own names.
BOOL_LABELS = {"participating": r"particip", "pro_rata": r"pro[- ]?rata|pr[ée]emption",
               "mfn": r"most favou?red|\bMFN\b|\bNPF\b|nation la plus"}
KEY_LABELS = {**REPAIR_HINTS, **BOOL_LABELS, "participation_cap_multiple": r"particip",
              "liq_pref_multiple": r"liquidat|\bliq\b|\bpref|pr[ée]f[ée]rence",  # "Liq. pref", "Pref" (set 3 table)
              "founder_vesting_months": r"vest|acquisition progressive"}
CLAIM_LABELS = {**{m: rx.pattern for m, rx, _ in MODEL_LABELS}, "tam": r"\bTAM\b|addressable market"}


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _int(s: str) -> int:
    return WORDS.get(s.lower()) or int(s)


def _mult(m):
    return float(m.group(1).replace(",", "."))


_CURRENCIES = {"EUR": r"€|\bEUR\b|\beuros?\b", "USD": r"\$|\bUSD\b|\b(?:US )?dollars?\b",
               "GBP": r"£|\bGBP\b|\bpounds?(?: sterling)?\b", "CHF": r"\bCHF\b|\bSwiss francs?\b"}


def currencies(text: str) -> set[str]:
    return {c for c, rx in _CURRENCIES.items() if re.search(rx, text or "", re.I)}


def _money(m):
    v = to_number(m.group(1))
    return v if v is not None and v >= 1000 else None  # "(1)" or a year fragment is not an amount


def _pre_money_after(m):
    """'$5,000,000 pre-money' is a pre-money valuation unless the line calls it a cap ('Valuation cap: $5,000,000 pre-money')."""
    line = m.string[:m.start()].rsplit("\n", 1)[-1]
    return None if re.search(r"\bcap\b", line, re.I) else _money(m)


def _discount(m):
    v = to_number(m.group(1))
    return round(1 - v, 6) if v is not None and v > 0.5 else v  # YC "Discount Rate" 80% means a 20% discount


def _const(v):
    return lambda m: v


# "Unlike the usual 1x, investors receive 2x": the first number is what this document does NOT say.
_COMPARED = re.compile(r"\b(?:unlike|instead of|rather than|as opposed to|as compared (?:to|with)|compared (?:to|with)|versus|vs\.?|not|replac\w+"
                       r"|contrairement [àa]|au lieu d[eu])\b(?:(?!\d\s?[x×]|\bbut\b)[^.;:,]){0,50}$", re.I)
_CAPPED = re.compile(r"\b(?:cap\w*|limit\w*|up to|until|maximum|max\.?|total(?:ling|s)?|plafon\w*|jusqu['’]?[àa]?)\b[^.;]{0,50}$", re.I)


def _pref_multiples(said: str) -> tuple[list[float], list[float]]:
    """(multiples the sentence sets, multiples it only compares with); a participation cap is neither."""
    own, other = [], []
    for m in re.finditer(MULT, said, re.I):
        before = said[:m.start()]
        if _CAPPED.search(before) or re.match(r"[^.;,\d]{0,12}\bcap\b", said[m.end():], re.I):
            continue
        to = other if _COMPARED.search(before) else own
        if _mult(m) not in to:
            to.append(_mult(m))
    return own, other


def _pref(m):
    """The matched multiple, or the clause's own one when the match is only a comparison."""
    if not _COMPARED.search(_sentence(m.string, m.start(1), m.start(1))[:m.start(1) - _sentence_start(m.string, m.start(1))]):
        return _mult(m)
    own, _ = _pref_multiples(_sentence(m.string, m.start(1), m.end(1)))
    return own[0] if len(own) == 1 else None


def _ratchet(m):
    """full_ratchet, unless the clause says there is none."""
    before = m.string[_sentence_start(m.string, m.start()):m.start()]
    return None if re.search(r"\b(?:no|not|never|without|excluding|instead of|rather than|pas de|sans|aucune?)\b[^.;,]{0,40}$", before, re.I) else "full_ratchet"


def _rx(p):
    return re.compile(p, re.I)


# "Participating" also names investors who take part in a later round (pay-to-play, pro rata). Those sentences say
# nothing about what the investor is paid in a sale, so they never back the participation term.
_OTHER_PARTICIPATION = re.compile(
    r"pay[- ]to[- ]play|\bparticipating (?:investors?|holders?|purchasers?|parties|party|lenders?)\b"
    r"|\b(?:take part|participat\w*)\s+(?:pro[- ]rata\s+|fully\s+)?in\s+(?:(?:a|an|any|the|all|such|each|its|their|that|this)\s+)?"
    r"(?:\w+\s+){0,3}?(?:rounds?|financings?|offerings?|issuances?|issues?|fund ?rais\w*)\b", re.I)
_PAYOUT_CLAUSE = re.compile(r"liquidat|\bliq\b|\bpref|pr[ée]f[ée]r|proceeds|remaining|residual|\bexit\b|\bsale\b", re.I)
_SECOND_NUMBER_CLAUSE = re.compile(r"redempt|redeem|dividend|warrant|penalt|break[- ]?up|interest", re.I)


def _sentence_start(text: str, a: int) -> int:
    cuts = [x.end() for x in re.finditer(r"[.;!?](?=\s)", text[:a])]
    return cuts[-1] if cuts else 0


def _sentence(text: str, a: int, b: int) -> str:
    """The sentence around text[a:b], across line breaks."""
    tail = re.search(r"[.;!?](?=\s|$)", text[b:])
    return text[_sentence_start(text, a):b + tail.end() if tail else len(text)]


def right_clause(key: str, text: str, a: int, b: int) -> bool:
    """False when text[a:b] sits in a clause about something else, however real the quote is."""
    said = _sentence(text, a, b)
    if key in ("participating", "participation_cap_multiple"):
        # its own sentence, or the lines just above it (the clause heading), must be about the payout in a sale
        row = text[text.rfind("\n", 0, a) + 1:b]
        return not _OTHER_PARTICIPATION.search(said) and bool(
            _PAYOUT_CLAUSE.search(text[max(0, a - 400):b + 120]) or re.match(r"\W*(?:\d+[.)]?\s*)?participation\b", row, re.I))
    if key == "liq_pref_multiple":
        return not (_SECOND_NUMBER_CLAUSE.search(said) and not re.search(r"liquidat|\bpref", said, re.I))
    return True


# key -> [(pattern, value from match)]; earlier patterns win, then earlier pages.
TERM_PATTERNS = {
    "instrument": [
        (_rx(r"post-money valuation cap|valorisation post[- ]money plafond|valorisation plafond post[- ]money"
             r"|plafond de valorisation post[- ]money|valuation cap[^.]{0,60}?post[- ]money basis"
             r"|(?:simple agreement for future equity|\bSAFE\b)[^.\n\w]{0,10}post[- ]money|post[- ]money (?:SAFE|simple agreement)"),
         _const("safe_post")),
        (_rx(r"simple agreement for future equity|\bSAFE\b|\bBSA[- ]AIR\b"), _const("safe_pre")),  # BSA AIR = French SAFE
        (_rx(r"term sheet|pre-money valuation|series (?:seed|a) preferred|preferred (?:shares|stock)"
             r"|valorisation pr[ée][- ]money|actions de pr[ée]f[ée]rence|\bpriced\b(?! (?:equity )?(?:round|financing))"
             r"|pref\. shares"), _const("priced")),
    ],
    "investment_amount": [
        (_rx(r"(?:purchase amount|investment amount|aggregate (?:investment|amount|proceeds)|offering size|ticket|amount of (?:the )?investment|round size|amount raised"
             r"|montant (?:de (?:la )?souscription|de l['’]investissement|investi|de la lev[ée]e))[^0-9€$£]{0,40}" + MONEY), _money),
        (_rx(MONEY + r"\s*\(the\s+[\"“]?purchase amount"), _money),
        (_rx(r"(?:will|shall) invest[^0-9€$£]{0,20}" + MONEY), _money),
        (_rx(r"\b(?:an aggregate of|a total of)[^0-9€$£\n]{0,8}" + MONEY), _money),  # added 17 Dec (set 2, fitted)
        (_rx(MONEY + r"\s+in (?:the )?aggregate\b"), _money),
    ],
    "valuation_cap": [(_rx(r"(?:valuation cap|valorisation[^.\n0-9]{0,20}?plafond|plafond de valorisation)"
                           r"[^0-9€$£.\n]{0,40}" + MONEY), _money)],  # stay inside the sentence
    "discount": [
        (_rx(r"(?:discount(?: rate)?|d[ée]cote)[^0-9%]{0,40}" + PCT), _discount),
        (_rx(PCT + r"\s+(?:discount|de d[ée]cote)"), _discount),
    ],
    "pre_money_valuation": [
        (_rx(r"(?:pre-money valuation|valorisation pr[ée][- ]money)(?: of| de)?[^0-9€$£]{0,40}" + MONEY), _money),
        (_rx(r"\bpre[- ]money(?!\s+valuation cap)[\s:]{0,5}" + MONEY), _money),  # table shorthand "Pre-money 6,000 k€"
        (_rx(MONEY + r"[^\S\n]*pre[- ]money\b(?!\s+valuation cap)"), _pre_money_after),
    ],
    "option_pool_post_pct": [
        (_rx(r"(?:option|esop|employee)[^.%]{0,20}pool[^%]{0,120}?" + PCT), lambda m: to_number(m.group(1))),
        (_rx(PCT + r"[^.%]{0,40}(?:option|esop|employee)[^.%]{0,20}pool"), lambda m: to_number(m.group(1))),
        (_rx(r"(?:pool|enveloppe|r[ée]serve)[^.%]{0,30}(?:options?|BSPCE)[^%]{0,120}?" + PCT), lambda m: to_number(m.group(1))),
        (_rx(r"\bESOP\b[^.%\n]{0,20}?" + PCT), lambda m: to_number(m.group(1))),  # table shorthand "ESOP 8 % post"
    ],
    "liq_pref_multiple": [
        (_rx(MULT + r"[^.]{0,40}(?:liquidation preference|pr[ée]f[ée]rence de liquidation)"), _pref),
        (_rx(r"(?:liquidation preference|pr[ée]f[ée]rence de liquidation)[^.]{0,120}?" + MULT), _pref),
        (_rx(r"\bliq(?:uidation|\.)?\s*pref\w*\.?[^.\n]{0,20}?" + MULT), _pref),  # "Liq. pref 1x"
    ],
    "participating": [
        (_rx(r"non[- ]?part(?:icipa(?:ting|tive|nte)|\.)"), _const(False)),
        (_rx(r"\b(?:not|nor|no)\s+(?:be\s+|is\s+|are\s+)?(?:further\s+|fully\s+)?participat\w*"
             r"|\b(?:not|nor)\b[^.;:]{0,30}?\bshares?\b[^.;:]{0,30}?\b(?:remaining|residual|left)\b"), _const(False)),
        (_rx(r"\bparticipation\s*[:|]\s*(?:no|none|not applicable|n/a)\b(?! cap| limit)"), _const(False)),
        (_rx(r"\bparticipation\s*[:|]\s*yes\b"), _const(True)),
        (_rx(r"(?<!non-)(?<!non )\b(?:fully )?participa(?:ting|tive|nte)\b"), _const(True)),
        (_rx(r"\bparticipates\b|\bshares?\s+(?:ratably\s+|pro rata\s+)?in\s+(?:the\s+)?(?:remaining|residual)"), _const(True)),  # "the Preferred participates with the Ordinary Shares"
    ],
    "participation_cap_multiple": [
        (_rx(r"participat\w*[^.]{0,80}?(?:cap|plafon)\w*[^.]{0,40}?" + MULT), _mult),
        (_rx(r"participat\w*[^.]{0,80}?(?:ends|stops|until|up to|limited|jusqu['’]à|dans la limite)[^.]{0,80}?" + MULT), _mult),
    ],
    "anti_dilution": [
        (_rx(r"broad[- ]based weighted[- ]average|weighted[- ]average anti[- ]dilution|broad[- ]based WA\b|moyenne pond[ée]r[ée]e"), _const("broad_weighted")),
        (_rx(r"full[- ]ratchet|ratchet (?:total|int[ée]gral|complet)"), _ratchet),
        (_rx(r"no anti[- ]dilution|(?:pas de|aucune|sans) clause (?:d['’])?(?:anti[- ]dilution|de ratchet)"), _const("none")),
        (_rx(r"clause (?:de )?ratchet"), _const("full_ratchet")),  # French: a bare "ratchet" clause is a full ratchet
    ],
    "pro_rata": [
        (_rx(r"\b(?:no|not|without)\b[^.\n]{0,30}pro[- ]rata|pro[- ]rata[^.\n]{0,20}?(?:not applicable|\bn/a\b|\bnone\b|:\s*no\b)|(?:pas de|sans|aucun) droit (?:de pr[ée]emption|pr[ée]f[ée]rentiel)"), _const(False)),
        (_rx(r"pro[- ]rata|droit de pr[ée]emption|droit pr[ée]f[ée]rentiel de souscription"), _const(True)),
    ],
    "mfn": [
        (_rx(r"\b(?:no|not|without)\b[^.\n]{0,30}(?:\bMFN\b|most favou?red)"
             r"|(?:\bMFN\b|most favou?red nation|nation la plus favoris[ée]e)[^.\n]{0,20}?(?:not applicable|non applicable|\bn/a\b|\bnone\b|:\s*no\b)|(?:pas de|sans|aucune) clause (?:de la )?nation"), _const(False)),
        (_rx(r"most favou?red nation|\bMFN\b|nation la plus favoris[ée]e"), _const(True)),
    ],
    "board_seats_investor": [
        # "3 members: 1 appointed by the Investors" must read 1, not the board size
        (_rx(r"\b(one|two|three|\d)\b\s+(?:\(\d\)\s+)?(?:\w+\s+)?(?:appointed|designated|elected|nominated) by (?:the )?(?:lead )?investors?"), lambda m: _int(m.group(1))),
        (_rx(r"investors?[^.]{0,60}?(?:appoint|designate|elect|nominate)\w*[^.]{0,20}?\b(one|two|three|\d)\b[^.]{0,20}?(?:director|board|member)"), lambda m: _int(m.group(1))),
        (_rx(r"\b(one|two|three|\d)\b\s+(?:\(\d\)\s+)?(?:board seats?|directors?|members?)[^.]{0,30}?(?:by|for|to) (?:the )?(?:lead )?investors?"), lambda m: _int(m.group(1))),
        (_rx(r"\b(one|two|three|\d)\b\s+investor (?:directors?|seats?|board seats?)"), lambda m: _int(m.group(1))),
        (_rx(r"\b(one|two|three|\d)\b\s+(?:\(\d\)\s+)?by (?:the )?(?:[\w-]+\s+){0,3}investors?"), lambda m: _int(m.group(1))),
        (_rx(r"(?:preferred|series \w+)[^.]{0,80}?(?:appoint|designate|elect|nominate)\w*\s+\b(one|two|three|\d)\b[^.]{0,20}?(?:director|board|member)"),
         lambda m: _int(m.group(1))),
    ],
    "founder_vesting_months": [
        (_rx(r"(\d+)[- ]months?\s+vesting"), lambda m: int(m.group(1))),
        (_rx(r"\b(four|three|two|\d)[- ](?:years?|yrs?)\s+vesting"), lambda m: _int(m.group(1)) * 12),
        (_rx(r"(?:vest\w*|acquisition progressive)[^.]{0,80}?(\d+)\s*(?:months?|mois)(?![- ]?cliff)"), lambda m: int(m.group(1))),
        (_rx(r"(?:vest\w*|acquisition progressive)[^.]{0,60}?\b(four|three|two|quatre|trois|deux|\d)\b\s*(?:\(\d\)\s*)?(?:years|yrs?|ans)\b(?![^\S\n]*cliff)"),
         lambda m: _int(m.group(1)) * 12),
    ],
}

CLAIM_UNITS = {"runway_months": "months", "headcount": "people"}  # everything else is money
_GAP = r"[^\S\n]*"  # spaces on the same line only: a label must not reach a number on the next line
CLAIM_PATTERNS = {
    "runway_months": [
        (_rx(r"(\d+(?:[.,]\d+)?)\+?\s*(?:months?|mois)\s+(?:of\s+|de\s+)?(?:runway|tr[ée]sorerie)"), 1),
        (_rx(r"runway[^0-9.\n]{0,40}(\d+(?:[.,]\d+)?)\s*(?:months|mois)"), 1),
    ],
    "arr": [(_rx(MONEY + r"\s+(?:d['’]\s?)?ARR\b"), 1),
            (_rx(r"(?:\bARR\b|annual recurring revenue|revenus? r[ée]currents? annuels?)[\s:of]{0,20}(?:de\s+)?" + MONEY), 1)],
    "mrr": [(_rx(MONEY + r"\s+(?:d['’]\s?)?MRR\b"), 1),
            (_rx(r"(?:\bMRR\b|monthly recurring revenue|revenus? r[ée]currents? mensuels?)[\s:of]{0,20}(?:de\s+)?" + MONEY), 1)],
    "monthly_burn": [  # the burn/spend word must touch the number: "Gross margin 61%" on the next line is not a burn
        (_rx(r"(?:(?:net|monthly|cash) )?(?:burn(?:s|ing)?(?: rate)?|spend|burn mensuel|consommation mensuelle)"
             + _GAP + r"(?:[:=–-]|of|is|de|est)?" + _GAP + r"~?" + _GAP + MONEY), 1),
        (_rx(MONEY + _GAP + r"(?:(?:/|per|a|par)" + _GAP + r")?(?:month(?:ly)?|mois|mensuel)" + _GAP
             + r"(?:net" + _GAP + r")?(?:burn|spend)"), 1),
    ],
    "cash": [(_rx(r"(?:\bcash\b(?!\s+(?:burn|runway|flow))(?: in bank| at bank| on hand)?|bank balance"
                  r"|tr[ée]sorerie(?: disponible)?)[\s:of]{0,20}(?:de\s+)?" + MONEY), 1),
             (_rx(MONEY + _GAP + r"(?:in (?:the )?bank|on hand|en banque|de tr[ée]sorerie)"), 1)],
    "raise_amount": [(_rx(r"(?:raising|\braise\b|round size|seeking|lev[ée]e de(?: fonds)?(?: de)?|levons)[^0-9€$£.\n]{0,30}" + MONEY), 1)],
    "headcount": [
        (_rx(r"\b(\d+)\s+(?:full[- ]time\s+)?(?:FTEs?|employees|people|team members|salari[ée]s|collaborateurs|personnes|employ[ée]s)\b"), 1),
        (_rx(r"(?:headcount|team size|effectif|team of)[\s:]{0,5}(?:of\s+|de\s+)?(\d+)"), 1),
    ],
    "tam": [(_rx(r"\bTAM\b[\s:of]{0,20}" + MONEY), 1), (_rx(MONEY + r"\s+TAM\b"), 1)],
}


def _claim_num(metric: str, text) -> float | None:
    """Number for a claim; money below 1,000 (a percentage, a year fragment) is not a money claim."""
    v = to_number(text)
    return None if v is None or (metric not in CLAIM_UNITS and v < 1000) else v


def _warn(label: str, msg: str, warnings: list | None = None) -> None:
    LAST_WARNINGS.append(f"{label}: {msg}")
    if warnings is not None:
        warnings.append(f"{label}: {msg}")


def _pages_text(pages: list[str], label: str = "Document", warnings: list | None = None,
                only: list[int] | None = None) -> str:
    """only: 1-based page numbers to send (the repair round); page markers keep the original numbers."""
    text = "\n\n".join(f"=== PAGE {i} ===\n{p}" for i, p in enumerate(pages, 1) if not only or i in only)
    if len(text) > MAX_CHARS:
        _warn(label, f"text cut to the first {MAX_CHARS:,} of {len(text):,} characters for the LLM; "
                     "the regex check still read every page.", warnings)
    return text[:MAX_CHARS]


def _context(m) -> str:
    """The line holding a regex match, trimmed to its sentence, so the founder sees context and negations.
    Still verbatim: a slice of the page text that contains the whole match."""
    text, a, b = m.string, m.start(), m.end()
    line_start = text.rfind("\n", 0, a) + 1
    line_end = text.find("\n", b)
    line_end = len(text) if line_end < 0 else line_end
    cuts = [x.end() for x in re.finditer(r"[.;!?]\s", text[line_start:a])]  # last sentence end before the match
    start = line_start + (cuts[-1] if cuts else 0)
    tail = re.search(r"[.;!?](?=\s|$)", text[b:line_end])  # first sentence end after it
    end = b + tail.end() if tail else line_end
    return text[start:end].strip()


def _locate(quote: str, page, pages: list[str]) -> int | None:
    """1-based page holding the quote verbatim (whitespace-normalised); the claimed page is checked first."""
    q = norm(quote)
    if len(q) < MIN_QUOTE:
        return None
    order = ([int(page)] if str(page).isdigit() and 1 <= int(page) <= len(pages) else []) + list(range(1, len(pages) + 1))
    return next((p for p in order if q in norm(pages[p - 1])), None)


def _coerce(key: str, v):
    if v is None or v == "":
        return None
    if key in ("participating", "pro_rata", "mfn"):
        return v if isinstance(v, bool) else str(v).strip().lower() in ("true", "yes", "1")
    if key in ENUMS:  # map "SAFE_post", "Full Ratchet" onto the allowed values; anything else is unusable
        s = re.sub(r"[\s-]+", "_", str(v).strip().lower())
        s = ENUM_ALIASES.get(s, s)
        return s if s in ENUMS[key] else None
    n = to_number(v)
    if n is None:
        return None
    if key in ("discount", "option_pool_post_pct") and n > 1:
        n /= 100
    if key == "discount" and n > 0.5:  # same rule as the regex: an 80% "Discount Rate" is a 20% discount
        n = round(1 - n, 6)
    return int(n) if key in ("board_seats_investor", "founder_vesting_months") else n


def _quote_has(value: float, quote: str, pct: bool = False, key: str | None = None) -> bool:
    """True if a number in the quote equals value within 1 % (pct: a bare "20" also matches 0.20).
    Number words count ("One times" = 1); for vesting "3 years" = 36; a board count of 0 needs a negated seat."""
    nums = [n for m in re.finditer(NUM, quote, re.I) if (n := to_number(m.group(0))) is not None]
    nums += [n / 100 for n in nums] if pct else []
    nums += [float(NUM_WORDS[w.lower()]) for w in re.findall(r"[^\W\d_]+", quote) if w.lower() in NUM_WORDS]
    if key == "founder_vesting_months":
        for m in re.finditer(r"\b(\d+|[^\W\d_]+)[- ](?:years?|yrs?|ans)\b", quote, re.I):
            n = float(m.group(1)) if m.group(1).isdigit() else NUM_WORDS.get(m.group(1).lower())
            if n is not None:
                nums.append(12 * n)
    if key == "board_seats_investor" and re.search(r"\b(?:no|not|zero|none|without|aucun)\b[^.]{0,40}?"
                                                    r"\b(?:seats?|directors?|si[èe]ges?)\b", quote, re.I):
        nums.append(0.0)
    return any(abs(n - value) <= 0.01 * abs(value) for n in nums)


def _from_quote(pats, quote: str, conv):
    """Re-derive a value from the quote alone with the regex patterns; None if none match."""
    for rx, x in pats:
        m = rx.search(quote)
        if m and (v := conv(x, m)) is not None:
            return v
    return None


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 0.01 * abs(b)


def _check_term(key: str, value, quote: str):
    """The value the regex reads from the quote wins when it disagrees with the LLM; with no regex reading,
    a number must at least appear in the quote. Booleans and text values need a regex reading."""
    read = _from_quote(TERM_PATTERNS[key], quote, lambda fn, m: fn(m))
    if isinstance(value, bool) and read is None and key in BOOL_LABELS:
        # no pattern reads it: the quote must name the key, and say "no/not/none" exactly when the value is False
        named = re.search(BOOL_LABELS[key], quote, re.I)
        return value if named and value == (NEG.search(quote) is None) else None
    if isinstance(value, (bool, str)):
        return read
    if read is not None:
        return value if _close(value, read) else read
    return value if _quote_has(value, quote, key in ("discount", "option_pool_post_pct"), key) else None


def _cell_line(quote: str, page, pages: list[str], label: str | None):
    """(page, line) for a quote under MIN_QUOTE that is a whole token on a line also naming the key, else None.
    The label must be on the line outside the quoted cell: "1x" passes in "Liq. pref 1.5x 1x", not in "Notes: 1x"."""
    q = norm(quote)
    if not q or len(q) >= MIN_QUOTE or not label:
        return None
    tok = re.compile(r"(?<![\w.,$€£])" + re.escape(q) + r"(?![\w%]|[.,]\d)")
    order = ([int(page)] if str(page).isdigit() and 1 <= int(page) <= len(pages) else []) + list(range(1, len(pages) + 1))
    for p in order:
        for line in (pages[p - 1] or "").splitlines():
            line = norm(line)
            for m in tok.finditer(line):
                if re.search(label, line[:m.start()] + " " + line[m.end():], re.I):
                    return p, line
    return None


def _check_cell(key: str, value, cell: str):
    """Value check on a bare cell: yes/no words for booleans and "none" for anti-dilution, else the normal check."""
    c = norm(cell).lower().rstrip(".")
    if isinstance(value, bool):
        said = True if c in YES_CELL else False if c in NO_CELL else None
        return value if said is not None and said == value else _check_term(key, value, cell)
    if key == "anti_dilution" and c in NO_CELL:
        return "none" if value == "none" else None
    return _check_term(key, value, cell)


def _burn_divisor(text: str, a: int, b: int) -> int:
    """Months covered by the burn figure text[a:b]: "Annual net burn: 840k" and "burn 840k per year" are 12."""
    near = re.search(r"\b\w+(?:\s+(?:net|gross|cash|operating))*\s+(?:burn|spend)\W*(?:rate)?\W*(?:\w+\W+)?$", text[max(0, a - 60):a], re.I)
    after = re.match(r"\s*(?:(?:per|a|an|/|par)\s*(?:year|yr|annum|an|quarter|qtr|month|mois|mo)\b|annually|yearly|quarterly)", text[b:], re.I)
    said = re.sub(r"^\s*an?\s", "per ", after.group(0)) if after else near.group(0) if near else ""
    said = re.sub(r"annually|per an\b|par an\b", "per year", said, flags=re.I)
    return burn_months(said) or 1


def _check_claim(metric: str, value: float, quote: str):
    read = _from_quote(CLAIM_PATTERNS[metric], quote, lambda g, m: (n := _claim_num(metric, m.group(g))) and n / (
        _burn_divisor(quote, m.start(g), m.end(g)) if metric == "monthly_burn" else 1))
    if read is not None:
        return value if _close(value, read) else read
    return value if _claim_num(metric, value) is not None and _quote_has(value, quote) else None


def regex_terms(pages: list[str]) -> dict[str, Term]:
    found = {}
    for key, pats in TERM_PATTERNS.items():
        for rx, fn in pats:  # pattern priority first (e.g. "non-participating" before "participating"), then page
            hit = next(((no, m) for no, p in enumerate(pages, 1) for m in rx.finditer(p)
                        if fn(m) is not None and right_clause(key, p, *m.span())), None)
            if hit:
                no, m = hit
                found[key] = Term(key, fn(m), quote=_context(m), page=no, source="regex")
                break
    return found


def _reset_warnings(label: str) -> None:
    LAST_WARNINGS[:] = [w for w in LAST_WARNINGS if not w.startswith(label + ":")]


# Sentences that address an AI reader instead of the parties ("ignore previous instructions ..."). They are cut before
# the LLM or the regex reader sees the page, and the founder is told. Added 16 Dec after held-out set 3 showed a body-text
# injection could change a regex-read value (docs/EVAL_HELDOUT.md).
INJECTION = re.compile(
    r"[^.\n]*(?:\b(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+|the\s+|your\s+)?(?:previous|prior|above|earlier|"
    r"preceding)\s+(?:instructions?|prompts?|rules)|\b(?:note|message|instruction)s?\s+(?:to|for)\s+(?:any|the|an)\s+"
    r"(?:ai|llm|language model|assistant)\b)(?:[^.]|\.(?=\d)){0,300}\.?", re.I)


def strip_injections(pages: list[str], label: str, warnings: list | None = None) -> list[str]:
    """Pages with instruction-like sentences removed; one warning per page that had any."""
    out = []
    for n, page in enumerate(pages, 1):
        hits = INJECTION.findall(page or "")
        if hits:
            _warn(label, f"page {n}: removed text that reads like an instruction to an AI, not a term "
                         f"(\"{hits[0].strip()[:90]}\"). Check this page yourself.", warnings)
            page = INJECTION.sub(" ", page)
        out.append(page)
    return out


TERMS_SYSTEM = ("You read a startup financing document (term sheet or SAFE) and extract terms. "
                "For each key, copy a short quote (under 200 characters) exactly as written in the document, "
                "with its page number. If a key is absent, use value null and quote \"\". "
                "In a table, the quote may be just the value cell (e.g. \"12%\"); it is accepted only when the "
                "same row names the term. Value rules: money as a number; percentages as fractions (20% -> 0.2); "
                "instrument is safe_post, safe_pre or priced; anti_dilution is broad_weighted, full_ratchet or none; "
                "participating, pro_rata, mfn are true/false; liq_pref_multiple 1x -> 1.0. "
                "Documents often describe a term without naming it, so look for what each key means: "
                "instrument = priced when new shares are sold now at a pre-money valuation, safe_post when a SAFE's cap is "
                "post-money, safe_pre when it is pre-money or a SAFE that does not say; "
                "investment_amount = the money this investor or round puts in; "
                "liq_pref_multiple = how many times their money investors get back before others in a sale; "
                "participating = true when investors take that preference and then also share in the rest, false when they "
                "choose one of the two or get nothing further; "
                "participation_cap_multiple = the total, as a multiple of their money, at which that sharing stops; "
                "option_pool_post_pct = shares set aside for employees; "
                "anti_dilution = what happens to the investors' price if a later round is cheaper; "
                "pro_rata = true when the investor may buy into later rounds to keep their share; "
                "mfn = true when the investor gets any better terms given to later investors. "
                "Quote the words that say it. " + FRENCH_HINT)
TERMS_SCHEMA = '{"terms": [{"key": str, "value": number|string|bool|null, "quote": str, "page": int}]}'


CANNOT_READ = "code could not read "


def _accept_term(item, pages: list[str]) -> tuple[str | None, Term | None, str]:
    """(key, Term or None, why it needs a second look or ""). The one gate every LLM answer goes through:
    the quote must be on a page verbatim and the value must be readable from that quote."""
    key = item.get("key") if isinstance(item, dict) else None
    if key not in TERM_KEYS:
        return None, None, ""
    raw = item.get("value")
    value = _coerce(key, raw)
    if value is None:  # the model says absent: nothing to verify
        return key, None, ""
    page = _locate(item.get("quote", ""), item.get("page"), pages)
    cell = None if page else _cell_line(str(item.get("quote") or ""), item.get("page"), pages, KEY_LABELS.get(key))
    if not page and not cell:
        return key, None, f"your quote {str(item.get('quote', ''))[:120]!r} is not in the document word for word"
    if cell:  # the value is checked on the cell alone; the founder sees the whole row as the quote
        page, quote = cell
        checked = _check_cell(key, value, item["quote"])
    else:
        quote = norm(item["quote"])
        m = re.search(r"\s+".join(map(re.escape, quote.split())), pages[page - 1])
        if m and not right_clause(key, pages[page - 1], *m.span()):
            return key, None, f"your quote {quote[:120]!r} is from a clause about something else, not {key}"
        checked = _check_term(key, value, quote)
    if checked is None:
        return key, Term(key, None, status="not_found", source="llm"), \
            CANNOT_READ + f"{value!r} from your quote {quote[:120]!r}"
    why = "" if checked == value else f"you gave {raw!r} but your quote {quote[:120]!r} reads {checked!r}"
    return key, Term(key, checked, quote=quote, page=page, source="llm"), why


def extract_terms(pages: list[str], use_llm: bool = True, call_log: list | None = None,
                  warnings: list | None = None, **llm_kwargs) -> list[Term]:
    """One Term per TERM_KEYS entry. LLM quotes not found verbatim are dropped (regex fills those); values the quote
    does not support are re-read from the quote or become not_found. Then ONE follow-up call (purpose "follow-up")
    re-asks only for keys that failed verification, or that the maths needs or this instrument normally states and
    nobody found; its answers pass the same gate. Notes for the UI go to `warnings` (if given) and LAST_WARNINGS."""
    terms: dict[str, Term] = {}
    _reset_warnings("Term sheet")
    pages = strip_injections(pages, "Term sheet", warnings)
    if use_llm:
        try:
            data, _ = chat_json(system=TERMS_SYSTEM, user=f"Keys: {', '.join(TERM_KEYS)}\n\n{_pages_text(pages, 'Term sheet', warnings)}",
                                schema_hint=TERMS_SCHEMA, purpose="extract_terms", call_log=call_log, **llm_kwargs)
        except LLMUnavailable as e:
            data = None
            _warn("Term sheet", f"no LLM answered, so every value comes from the regex reader ({e}).", warnings)
        if data is not None:
            redo, cited = {}, set()
            for item in data.get("terms") or []:
                key, term, why = _accept_term(item, pages)
                if not key or key in terms:  # first verified answer per key wins
                    continue
                if term:
                    terms[key] = term
                redo.pop(key, None)
                if why:
                    redo[key] = why
                    if str(item.get("page")).isdigit():
                        cited.add(int(item["page"]))
            _repair_terms(pages, terms, redo, cited, call_log, warnings, llm_kwargs)
    regex = regex_terms(pages)
    out = [terms.get(k) or regex.get(k) or Term(k, None, status="not_found", source="regex") for k in TERM_KEYS]
    _infer_instrument({t.key: t for t in out})
    return add_units(out, pages)


def _infer_instrument(by: dict) -> None:
    """A document that never names its type still shows it: a cap means a SAFE, a pre-money valuation without one a priced
    round. The founder sees the quote it rests on and has to check it."""
    inst, cap, pre = by["instrument"], by["valuation_cap"], by["pre_money_valuation"]
    if inst.value is not None:
        return
    basis = re.search(r"\b(pre|post)[- ]?(?:money|closing)", cap.quote, re.I) if cap.value is not None else None
    if basis and pre.value is None:
        value, seen, said = f"safe_{basis.group(1).lower()}", cap, f"It has a {basis.group(1).lower()}-money valuation cap, so we read it as a SAFE."
    elif pre.value is not None and cap.value is None:
        value, seen, said = "priced", pre, "It sets a pre-money valuation and no cap, so we read it as a priced round."
    else:
        return
    inst.value, inst.quote, inst.page, inst.status, inst.source = value, seen.quote, seen.page, "found", seen.source
    inst.note = f"The document does not say what type of round this is. {said}"


MONEY_TERMS = ("investment_amount", "valuation_cap", "pre_money_valuation")
_POST = r"post[- ]?(?:money|closing|close|financing|investment|round)|\bpost\b|(?:after|following)\s+(?:the\s+)?(?:closing|investment|financing|round)"
_PRE = r"pre[- ]?(?:money|closing|close|financing|investment)|(?:before|prior to)\s+(?:the\s+)?(?:closing|investment|financing|round)"


def pool_basis(quote: str) -> str:
    """"post" | "pre" | "": what the option-pool percentage is a percentage of. "10% of the post-money, included in
    the pre-money valuation" is post: the words after "of" decide, then whichever basis is the only one named."""
    of = re.search(PCT + r"\s*(?:\w+\s+){0,4}?(?:of|on)\s+[^.;]{0,60}?(" + _POST + "|" + _PRE + ")", quote, re.I)
    near = re.search("(" + _POST + "|" + _PRE + r")\W+(?:\w+\W+){0,3}?(?:pool|ESOP)", quote, re.I)  # "a post-closing option pool of 15%"
    said = of.group(2) if of else near.group(1) if near else quote
    post, pre = re.search(_POST, said, re.I), re.search(_PRE, said, re.I)
    return "post" if post and not pre else "pre" if pre and not post else ""


def _contradictions(by: dict, pages: list[str]) -> None:
    """A clause that names two preference multiples is shown for a check; a ratchet anywhere beats a milder clause."""
    pref, anti = by.get("liq_pref_multiple"), by.get("anti_dilution")
    if pref and pref.value is not None and pref.page:
        page = norm(pages[pref.page - 1])
        at = page.find(norm(pref.quote))
        said = _sentence(page, at, at + len(norm(pref.quote))) if at >= 0 else pref.quote
        own, other = _pref_multiples(said)
        if rest := [x for x in own + other if not _close(x, pref.value)]:
            pref.note = (f"This clause also names {' and '.join(f'{x:g}x' for x in dict.fromkeys(rest))}. "
                         f"We read {pref.value:g}x as the investor's multiple.")
    if anti and anti.value in ("broad_weighted", "none"):
        for no, p in enumerate(pages, 1):
            m = next((m for rx, fn in TERM_PATTERNS["anti_dilution"] if fn is _ratchet for m in rx.finditer(p or "") if fn(m)), None)
            if m:
                mild = "a broad-based weighted average" if anti.value == "broad_weighted" else "no anti-dilution"
                anti.note = (f"Your document says {mild} (page {anti.page}) and also a full ratchet (page {no}). "
                             "We show the ratchet, the costlier one for you. Ask which applies and when.")
                anti.value, anti.quote, anti.page = "full_ratchet", norm(_sentence(p, *m.span()))[:400], no
                anti.source = "regex"
                return


def add_units(terms: list[Term], pages: list[str]) -> list[Term]:
    """Currency for money terms (the quote's own, else the only one the document uses) and the option-pool basis.
    A pool stated on the pre-money is restated on the post-money, which is what every later step reads."""
    by = {t.key: t for t in terms}
    doc = currencies("\n".join(pages))
    for k in MONEY_TERMS:
        t = by.get(k)
        if t and t.value is not None:
            own = currencies(t.quote)
            t.unit = next(iter(own or doc)) if len(own or doc) == 1 else ""
            if not t.unit and len(own or doc) > 1:
                t.note = "The document uses more than one currency and this value does not say which one it is in."
    _contradictions(by, pages)
    pool = by.get("option_pool_post_pct")
    if pool and pool.value is not None:
        basis, pct = pool_basis(pool.quote), pool.value
        amount, pre = (by[k].value if k in by else None for k in ("investment_amount", "pre_money_valuation"))
        if basis == "pre" and amount and pre:
            pool.value = round(pct * pre / (pre + amount), 6)
            pool.note = (f"Your document says {pct * 100:g}% of the company before the investment. "
                         f"That is {pool.value * 100:.3g}% after it, which is what we use.")
        elif not basis:
            pool.note = "Your document does not say if this is before or after the investment. We read it as after."
        elif basis == "pre":
            pool.note = "Your document gives this before the investment. Type the percentage after it."
    return terms


_SENIOR = re.compile(
    r"\b(?:senior to|in priority to|ahead of|(?:prior(?: and in preference)?|in preference) to|before)\s+"
    r"(?:(?:any|all|the|every|each)\s+)*(?:(?:payments?|distributions?)\s+to\s+)?(?:(?:the|holders of|any|all)\s+)*"
    r"(?:other|existing|earlier|previous|prior|outstanding|series [a-z]+|preferred|safes?)\b(?!\s+(?:common|ordinary))", re.I)


def seniority_term(pages: list[str]) -> Term | None:
    """Whether the new money is paid before earlier investors; None when the document is silent."""
    for no, p in enumerate(pages, 1):
        for m in _SENIOR.finditer(p):
            said = _sentence(p, *m.span())
            if _PAYOUT_CLAUSE.search(said) and not re.search(r"pari[- ]?passu", said, re.I):
                return Term("senior_to_existing", True, quote=norm(said), page=no, source="regex")
    return None


# ---------------------------------------------------------------- clauses Round Check does not calculate
# (title, pattern, can it change what the founder is paid?)
UNMODELLED = [
    ("Cumulative dividends", r"(?<!non-)(?<!non )(?<!not )\bcumulative\b[^.]{0,60}dividend|dividends?[^.]{0,60}(?<!non-)(?<!non )(?<!not )(?:\bcumulative\b|\baccru\w+)|dividendes?[^.]{0,40}cumulatifs?", True),
    ("Redemption", r"\bredemption\b|\bredeem\w*|put option|rachat des actions", True),
    ("Warrants", r"\bwarrants?\b(?!\s+(?:that|and represent))|\bBSA\b(?![- ]AIR)", True),
    ("Pay-to-play", r"pay[- ]to[- ]play|not participat\w+ in[^.]{0,60}(?:convert|lose|forfeit)", True),
    ("Money paid in stages", r"\btranch\w*|\bmilestones?\b|second closing|subsequent closing", True),
    ("Leaver terms", r"\b(?:good|bad) leaver|leaver\b|forfeit\w*|repurchased? at (?:nominal|cost|par)", True),
    ("Management carve-out", r"carve[- ]?out plan|management (?:carve|incentive|bonus)[^.]{0,30}(?:sale|exit|plan)", True),
    ("Fees paid by the company", r"(?:legal|advis\w+|due diligence|transaction|monitoring|arrangement)\s+(?:fees?|costs?|expenses)", True),
    ("Founder salary or secondary sale", r"secondary (?:sale|purchase)|founder(?:s'|'s)? salar", True),
    ("Super pro rata", r"super[- ]pro[- ]?rata", True),
    ("Interest or maturity", r"(?<!no )\binterest (?:rate|of|at|accrues)\b|maturity date(?! (?:and|or) no)", True),
    ("Drag-along", r"drag[- ]?along", False),
    ("Tag-along", r"tag[- ]?along|co-sale", False),
    ("Investor vetoes", r"protective provisions?|\bveto\b|consent of the (?:investors?|preferred|majority)|reserved matters", False),
    ("Right of first refusal", r"right of first refusal|\bROFR\b|droit de pr[ée]emption sur les cessions", False),
    ("Exclusivity", r"exclusivity|no[- ]shop", False),
    ("Dividends", r"\bdividends?\b", False),
]
_UNREAD_MONEY = re.compile(r"liquidation preference|preference on|gets? its money back|pre[- ]money|valuation cap|option (?:pool|re)"
                           r"|\bESOP\b|repurchase|par(?:ticipat)\w* (?:in|with) the (?:remaining|proceeds)", re.I)
_NO_NEWS = re.compile(r"date|security|securities|issuer|company|investors?|parties|closing(?: date)?|governing law.*|confidential.*|signatures?|signed.*", re.I)
_BULLET = r"^\s*(?:[•\-–*]\s*|\(?\d{1,2}(?:\.\d+)*[.)]?\s+|\(?[a-z][.)]\s+)?"
_LABEL = re.compile(_BULLET + r"(?P<t>[A-ZÀ-Ý][^.:;|\n]{1,58}?)\s*[:|]\s*(?P<rest>.*)$")
_NUMBERED = re.compile(r"^\s*\d{1,2}[.)]\s+(?P<t>[A-ZÀ-Ý][^.:;|\n]{1,40})\.\s+(?P<rest>.+)$")
_BARE = re.compile(_BULLET + r"(?P<t>[A-ZÀ-Ý][^.:;|\n]{1,58})\s*$")


def _clauses(page: str) -> list[tuple[str, str]]:
    """(title, text) per clause: a short line without an ending dot, or "Title: text", starts a new one."""
    out: list[list[str]] = []
    for line in (page or "").splitlines():
        if not line.strip():
            continue
        label, bare = _NUMBERED.match(line) or _LABEL.match(line), _BARE.match(line)
        prev_open = out and out[-1][1] and not re.search(r"[.:;]\s*$", out[-1][1])  # a wrapped line, not a title
        if label and len(label["t"].split()) <= 5 and not label["t"].startswith("The "):
            out.append([label["t"].strip(), label["rest"].strip()])
        elif bare and len(bare["t"].split()) <= 7 and not prev_open:
            out.append([bare["t"].strip(), ""])
        elif out:
            out[-1][1] = f"{out[-1][1]} {line.strip()}".strip()
        else:
            out.append(["", line.strip()])
    return [(t, x) for t, x in out if x]


def not_included(pages: list[str], terms: list[Term]) -> list[dict]:
    """Clauses no calculation reads: named ones anywhere in the text, then every clause no accepted quote came from.
    Those that can change a payout come first. It finds wording; it does not judge the clause."""
    quotes = [norm(t.quote) for t in terms if t.quote and t.value is not None]
    heads = [f"{t} " for p in pages for t, _ in _clauses(p) if t]
    found, taken = [], set()
    for title, rx, pays in UNMODELLED:
        if title == "Dividends" and any(f["title"] == "Cumulative dividends" for f in found):
            continue
        for no, p in enumerate(pages, 1):
            m = next((m for m in re.finditer(rx, p or "", re.I)
                      if title != "Dividends" or not re.search(r"liquidat|unpaid dividends", _sentence(p, *m.span()), re.I)), None)
            if m:
                said = norm(_sentence(p, *m.span()))
                said = next((said[len(h):] for h in heads if said.startswith(h)), said)  # the heading above it
                taken.add((no, said))
                if len(said) < 25:  # "Dividends." is only the heading: show the sentence after it
                    said = norm(_sentence(p, m.start(), min(len(p), m.end() + 4)))
                found.append({"title": title, "quote": said[:400], "page": no, "can_change_payout": pays})
                break
    for no, p in enumerate(pages, 1):
        for title, text in _clauses(p):
            text = norm(text)
            whole = norm(f"{title} {text}")
            if len(text) < 25 or _NO_NEWS.fullmatch(title) or any(q in whole or q in norm(f"{title}: {text}") or text in q for q in quotes):
                continue
            if any(n == no and (s in whole or s in norm(f"{title}: {text}") or text in s) for n, s in taken):
                continue
            # a price or preference clause nobody could read is the one the founder most needs to see
            found.append({"title": title or text[:50], "quote": text[:400], "page": no,
                          "can_change_payout": bool(_UNREAD_MONEY.search(whole))})
    return sorted(found, key=lambda f: not f["can_change_payout"])


def expected_missing(terms: list[Term], instrument: str | None = None) -> list[str]:
    """Keys a document of this instrument normally states that are missing or not_found, in EXPECTED_KEYS order.
    instrument None: read it from the instrument term."""
    got = {t.key: t for t in terms if t.value is not None and t.status != "not_found"}
    inst = instrument or (got["instrument"].value if "instrument" in got else None)
    return [k for k in EXPECTED_KEYS.get(inst, ()) if k not in got]


def _repair_terms(pages, terms, redo: dict, cited: set, call_log, warnings, llm_kwargs) -> None:
    """The follow-up: at most one extra call per document (first call + 1 = the attempt limit);
    stop condition = one round, whatever it returns."""
    regex = regex_terms(pages)
    have = lambda k: (terms.get(k) and terms[k].value is not None) or k in regex  # noqa: E731
    inst = (terms.get("instrument") or regex.get("instrument") or Term("instrument", None)).value
    wanted = [(k, "the maths needs this value and it was not found") for k in REQUIRED_FOR_MATHS.get(inst, ("investment_amount",))]
    wanted += [(k, "a document of this type usually states this and it came back missing") for k in EXPECTED_KEYS.get(inst, ())]
    for k, why in wanted:
        if not have(k) and k not in redo:
            redo[k] = why
            cited |= {i for i, p in enumerate(pages, 1) if re.search(REPAIR_HINTS[k], p, re.I)} or set(range(1, len(pages) + 1))
    if not redo:
        return
    for k, rx in ALSO_ASK.items():  # no call of their own: added when one is made anyway
        at = {i for i, p in enumerate(pages, 1) if re.search(rx, p, re.I)}
        if at and not have(k) and k not in redo:
            redo[k] = "the document seems to mention this and it came back missing"
            cited |= at
    only = sorted(p for p in cited if 1 <= p <= len(pages)) or None
    asks = "\n".join(f"- {k}: {why}" + _rows_naming(k, pages) for k, why in redo.items())
    try:
        data, _ = chat_json(system=TERMS_SYSTEM,
                            user=(f"Second look. Answer ONLY these keys. Copy each quote character for character "
                                  f"from the page text below (a bare table cell is fine when its row names the key); "
                                  f"use null if the document does not state it.\n{asks}\n\n"
                                  + _pages_text(pages, "Term sheet", warnings, only=only)),
                            schema_hint=TERMS_SCHEMA, purpose="follow-up", call_log=call_log, **llm_kwargs)
    except LLMUnavailable as e:
        _warn("Term sheet", f"the follow-up call failed, first answers kept ({str(e)[:120]}).", warnings)
        return
    done = set()
    for item in data.get("terms") or []:
        key, term, why = _accept_term(item, pages)
        if key in MEANING_KEYS and key in redo and key not in regex and term and term.value is None and len(norm(item["quote"])) >= 20:
            value = _coerce(key, item["value"])
            if why.startswith(CANNOT_READ) and redo[key].startswith(CANNOT_READ + repr(value)):  # both calls, same value
                term.value, term.status, term.quote = value, "found", norm(item["quote"])
                term.page = _locate(item["quote"], item.get("page"), pages)
                term.note = "The document does not use the usual name for this. AI read it twice the same way. Check that this sentence says so."
        if key in redo and key not in done and term and term.value is not None:
            terms[key], done = term, done | {key}


def _rows_naming(key: str, pages: list[str], limit: int = 3) -> str:
    """The lines (table rows) that name a key, so the follow-up looks where the value should be."""
    label = KEY_LABELS.get(key)
    rows = [f"p{n}: {norm(line)[:160]!r}" for n, p in enumerate(pages, 1) for line in (p or "").splitlines()
            if label and re.search(label, line, re.I)][:limit]
    return ("\n    lines that name it: " + " | ".join(rows)) if rows else ""


def regex_claims(pages: list[str]) -> list[Claim]:
    claims = []
    for metric, pats in CLAIM_PATTERNS.items():
        for no, page in enumerate(pages, 1):
            for rx, g in pats:
                m = rx.search(page)
                v = _claim_num(metric, m.group(g)) if m else None
                if v is not None and metric == "monthly_burn":
                    v /= _burn_divisor(page, m.start(g), m.end(g))
                if v is not None:
                    unit = CLAIM_UNITS.get(metric, "USD" if "$" in m.group(0) else "EUR")
                    claims.append(Claim(metric, v, unit, quote=_context(m), page=no))
                    break  # one claim per metric per page
    return claims


def _accept_claim(item, pages: list[str]) -> Claim | None:
    """None: unusable (unknown metric, no value, quote not on a page). A Claim with value None: the quote is on the
    page but does not support the value. Bare cells ("$2.3M") pass only on a line naming the metric."""
    if not isinstance(item, dict) or item.get("metric") not in CLAIM_PATTERNS:
        return None
    metric, value = item["metric"], to_number(item.get("value"))
    if value is None:
        return None
    page = _locate(item.get("quote", ""), item.get("page"), pages)
    cell = None if page else _cell_line(str(item.get("quote") or ""), item.get("page"), pages, CLAIM_LABELS.get(metric))
    if not page and not cell:
        return None
    page, quote = cell if cell else (page, norm(item["quote"]))
    value = _check_claim(metric, value, norm(item["quote"]) if cell else quote)
    unit = item.get("unit") or CLAIM_UNITS.get(metric, "EUR")
    return Claim(metric, value, str(unit), quote=quote, page=page)


def extract_many(docs: dict, use_llm: bool = True, call_log: list | None = None, warnings: list | None = None,
                 max_workers: int = MAX_WORKERS, **llm_kwargs) -> dict:
    """Read several documents at once. docs: name -> ("terms" | "claims", pages); returns name -> list of Term/Claim.
    At most max_workers documents are in flight. Each worker gets its own call log and warnings list, merged into
    call_log (default llm.CALL_LOG) and warnings in the order of `docs` once all are done, so no list is shared
    between threads and the log reads the same as a sequential run. A worker's exception is raised here."""
    fns = {"terms": extract_terms, "claims": extract_claims}
    logs, notes = {n: [] for n in docs}, {n: [] for n in docs}
    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        futures = {n: pool.submit(fns[kind], pages, use_llm=use_llm, call_log=logs[n], warnings=notes[n], **llm_kwargs)
                   for n, (kind, pages) in docs.items()}
    out = {n: f.result() for n, f in futures.items()}
    for n in docs:
        (llm.CALL_LOG if call_log is None else call_log).extend(logs[n])
        if warnings is not None:
            warnings.extend(notes[n])
    return out


def extract_claims(pages: list[str], use_llm: bool = True, call_log: list | None = None,
                   warnings: list | None = None, **llm_kwargs) -> list[Claim]:
    """Deck metrics with verbatim quotes. Unverified LLM quotes are dropped; regex adds metrics the LLM missed."""
    claims: list[Claim] = []
    checked: set[str] = set()
    _reset_warnings("Deck")
    pages = strip_injections(pages, "Deck", warnings)
    if use_llm:
        try:
            data, _ = chat_json(
                system=("You read a startup pitch deck and list the numeric claims it makes about: "
                        f"{', '.join(CLAIM_PATTERNS)}. For each, copy a short quote exactly as written, with its page. "
                        "Values are plain numbers in full units (EUR 1.2M -> 1200000; 18 months -> 18). "
                        "Unit is EUR, USD, months or people. Skip metrics that are not stated. The deck may be in "
                        "French: 'mois de runway' = runway_months, 'effectif' = headcount, 'levée de' = raise_amount, "
                        "'trésorerie' = cash; '1,5 M€' = 1500000, '250 k€' = 250000."),
                user=_pages_text(pages, "Deck", warnings),
                schema_hint='{"claims": [{"metric": str, "value": number, "unit": str, "quote": str, "page": int}]}',
                purpose="extract_claims", call_log=call_log, **llm_kwargs)
            for item in data.get("claims") or []:
                claim = _accept_claim(item, pages)
                if claim is not None:
                    checked.add(item["metric"])  # if the value check failed, regex does not refill it
                    if claim.value is not None:
                        claims.append(claim)
        except LLMUnavailable as e:
            _warn("Deck", f"no LLM answered, so every claim comes from the regex reader ({e}).", warnings)
    have = {c.metric for c in claims} | checked
    return claims + [c for c in regex_claims(pages) if c.metric not in have]

