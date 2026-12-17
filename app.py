"""Round Check: a guided check of a term sheet / SAFE, a financial model and a deck. Run: streamlit run app.py"""
from __future__ import annotations

import importlib
import io
import logging
import os
import re
from dataclasses import asdict, replace
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from roundcheck import session as S
from roundcheck.types import TERM_KEYS, Term

ROOT = Path(__file__).parent
SAMPLE = ROOT / "sample"
STEPS = ["Files", "Your guesses", "Confirm terms", "Reveal", "Conflicts", "Clauses", "Report"]
EXITS = [2e6, 5e6, 10e6, 20e6, 50e6]
# Editable starting values so the form is never blank; the log records whether the founder changed them
EXAMPLE_GUESSES = (10.0, 5_000_000.0, 12.0)
EXAMPLE_NOTE = "Your guesses were the example values, not your own, so these gaps say little about your intuition."
FOOTER = "Not legal or financial advice. Round Check shows facts and quotes; you decide."

TERM_LABELS = {
    "instrument": "Instrument", "investment_amount": "Investment amount (EUR)",
    "valuation_cap": "SAFE valuation cap (EUR)", "discount": "SAFE discount (%)",
    "pre_money_valuation": "Pre-money valuation (EUR)", "option_pool_post_pct": "Option pool target (% of post-money)",
    "liq_pref_multiple": "Liquidation preference (x invested)", "participating": "Participating preferred",
    "participation_cap_multiple": "Participation cap (x invested)", "anti_dilution": "Anti-dilution",
    "pro_rata": "Pro-rata rights", "mfn": "Most-favoured-nation (MFN) clause",
    "board_seats_investor": "Investor board seats", "founder_vesting_months": "Founder vesting (months)",
}
CHOICE_OPTS = {
    "instrument": {"priced": "Priced round", "safe_post": "Post-money SAFE", "safe_pre": "Pre-money SAFE"},
    "anti_dilution": {"broad_weighted": "Broad-based weighted average", "full_ratchet": "Full ratchet", "none": "None"},
}
SOURCE_LABELS = {"regex": "pattern matching", "llm": "an AI model", "founder": "you"}
BOOL_KEYS = {"participating", "pro_rata", "mfn"}
INT_KEYS = {"board_seats_investor", "founder_vesting_months"}
PCT_KEYS = {"discount", "option_pool_post_pct"}
MULT_KEYS = {"liq_pref_multiple", "participation_cap_multiple"}
SAFE_ONLY = ("valuation_cap", "discount", "mfn")
SAFE_KEYS = ("instrument", "investment_amount", "valuation_cap", "discount", "pro_rata", "mfn")
FILE_LABELS = {"term": "Term sheet", "safe": "Existing SAFE", "model": "Financial model", "deck": "Pitch deck",
               "cap": "Cap table"}
METRIC_LABELS = {"cash": "Cash", "monthly_burn": "Monthly burn", "arr": "ARR", "mrr": "MRR",
                 "runway_months": "Runway", "headcount": "Headcount", "raise_amount": "Raise amount"}
# One plain-English line, shown under a finance term the first time it appears on a screen
GLOSSARY = {
    "liq_pref_multiple": "Liquidation preference: in a sale, the investor gets this multiple of its money back "
                         "before founders and staff get anything.",
    "participating": "Participation: after taking its preference, a participating investor also shares in what is "
                     "left, as if it held ordinary shares too.",
    "option_pool_post_pct": "Pool top-up: options for future hires are created before the new money comes in, so "
                            "only the existing holders are diluted by them.",
    "mfn": "MFN (most favoured nation): if the company later gives another investor better terms, this holder can "
           "take them too.",
    "pro_rata": "Pro rata: the investor's right to buy enough shares in later rounds to keep its percentage.",
}
CLAUSE_KEYS = {"Liquidation preference": "liq_pref_multiple", "Participation": "participating",
               "Option pool": "option_pool_post_pct", "MFN": "mfn", "Pro rata": "pro_rata"}
# Related terms ticked together when every quote verified cleanly (see term_cards)
TERM_GROUPS = {
    "Price and amount": ("instrument", "investment_amount", "valuation_cap", "discount", "pre_money_valuation",
                         "option_pool_post_pct"),
    "Preference": ("liq_pref_multiple", "participating", "participation_cap_multiple"),
    "Governance and rights": ("anti_dilution", "pro_rata", "mfn", "board_seats_investor", "founder_vesting_months"),
}
# What the maths needs per instrument (fallback when extract.expected_missing is not there)
NEEDED = {"priced": ("investment_amount", "pre_money_valuation", "option_pool_post_pct", "liq_pref_multiple"),
          "safe": ("investment_amount", "valuation_cap")}
EXPLAINED: set[str] = set()  # the script re-runs on every interaction, so this resets per screen
MAX_MB = 20  # same as server.maxUploadSize in .streamlit/config.toml; checked again here for direct uploads
# Readable contrast: Streamlit draws captions and quotes at 60 % opacity (about 4.2:1 on this background).
# #52606D on #FAFAF7 is about 6.1:1, above WCAG AA for 14 px text.
CSS = """<style>
[data-testid="stCaptionContainer"] { opacity: 1 !important; color: #52606D !important; }
[data-testid="stMarkdownContainer"] blockquote { border-left-color: #2F5D8A !important; }
[data-testid="stMarkdownContainer"] blockquote, [data-testid="stMarkdownContainer"] blockquote * {
  color: #1F2933 !important; opacity: 1 !important; }
</style>"""

st.set_page_config(page_title="Round Check", page_icon=":material/fact_check:", layout="centered")
ss = st.session_state


class Friendly(Exception):
    """An error whose message is already written for the founder."""


def mod(name: str):
    try:
        return importlib.import_module(f"roundcheck.{name}")
    except ImportError as e:
        raise Friendly(f"The '{name}' part of Round Check is not ready yet ({e}). Reload in a moment.") from None


def eur(x) -> str:
    return "not computed" if x is None else f"€{x:,.0f}"


def eur_short(x) -> str:
    """Compact EUR for wide tables, so 6 columns fit a phone screen."""
    return (f"€{x / 1e6:.1f}M" if abs(x) >= 1e6 else f"€{x / 1e3:.0f}k" if abs(x) >= 1e3 else f"€{x:,.0f}")


def num(x) -> str:
    return "none" if x is None else f"{x:,.2f}".rstrip("0").rstrip(".")


def md_escape(text: str) -> str:
    return re.sub(r"([\\`*_{}\[\]<>()#+\-.!|$~])", r"\\\1", text or "")


def blockquote(text: str) -> str:
    return "\n".join("> " + md_escape(line) for line in (text or "").splitlines() or [""])


def explain(key: str | None):
    if key in GLOSSARY and key not in EXPLAINED:
        EXPLAINED.add(key)
        st.caption(GLOSSARY[key])


def note(msg: str):
    if msg not in ss.notices:
        ss.notices.append(msg)


def init():
    for k, v in DEFAULTS.items():
        ss.setdefault(k, v() if callable(v) else v)
    if "no_llm" not in ss:  # no key anywhere: start in No-LLM mode instead of trying providers that cannot answer
        ss.no_llm = not hosted_providers()


CAP_TEMPLATE = ("name,cls,shares,invested,valuation_cap,discount\n"
                "Founder A,common,4500000,0,,\nFounder B,common,4500000,0,,\nESOP,pool,1000000,0,,\n"
                "Angel 1,safe,0,250000,6000000,0.2\n")


def hosted_providers() -> list[str]:
    """Free hosted providers with a key: typed in the sidebar, an environment variable or st.secrets."""
    try:
        llm = mod("llm")
        keys = llm_kwargs()["api_keys"]
        return list(dict.fromkeys(n for n, _, _, env in llm.PROVIDERS if env and llm._key(n, env, keys)))
    except Exception:  # advisory only
        logging.exception("Could not check the AI keys")
        return []


@st.cache_data(ttl=60, show_spinner=False)
def ollama_running() -> bool:
    """1 s probe, cached for a minute: on Streamlit Community Cloud there is no Ollama and this is False."""
    try:
        return mod("llm").ollama_up()
    except Exception:
        return False


def reading_mode() -> str:
    if ss.get("no_llm"):
        return "No-LLM mode: documents are read by pattern matching on this server; no text goes to an AI model."
    if ss.get("local_only"):
        return "Local only: documents are read by Ollama on this computer; no text leaves it."
    hosted = hosted_providers()
    if hosted:
        return (f"Free AI models ({', '.join(hosted)}) read the documents; pattern matching is the fallback.")
    return ("No AI key is set up, so documents will be read by pattern matching only (the same as No-LLM mode).")


# safe_doc_*: the optional existing-SAFE document; calls: this session's AI call log
DEFAULTS = {"step": 0, "log": S.new_log, "docs": None, "terms": None, "confirmed": None, "safe_doc_terms": None,
            "safe_doc_confirmed": None, "result": None, "conflicts": None, "clauses": None, "notices": list,
            "safe_caps": dict, "calls": list, "wi_plan": None, "wi_rows": None, "wi_n": 0, "clause_cost20": dict}


def reset_all():
    for k in [*DEFAULTS, "unchecked"]:
        ss.pop(k, None)
    init()


def llm_kwargs() -> dict:
    keys = {p: ss.get(f"key_{p}") for p in ("groq", "gemini", "openrouter")}
    return {"api_keys": {k: v.strip() for k, v in keys.items() if v and v.strip()}, "local_only": bool(ss.get("local_only"))}


def run_extract(fn, pages: list[str], what: str):
    """Call an extract.* function; when AI was asked for but did not answer, say so and keep the regex result."""
    use_llm = not ss.get("no_llm")
    calls, warnings = ss.calls, []  # per call: module-level LAST_WARNINGS would mix sessions
    n0 = len(calls)
    try:
        out = fn(pages, use_llm=use_llm, warnings=warnings, **({"call_log": calls, **llm_kwargs()} if use_llm else {}))
    except Exception as e:  # LLM path broke in an unexpected way: retry without it
        if not use_llm:
            raise
        logging.exception("AI extraction of the %s failed", what)
        note(f"AI reading of the {what} failed ({type(e).__name__}); Round Check switched to pattern matching. "
             "Check each value against its quote.")
        return fn(pages, use_llm=False)
    for w in warnings:  # "no LLM answered" is covered by the friendlier note below
        if "no LLM answered" not in w:
            note(f"Reading the {what}: {w.split(': ', 1)[-1]}")
    new = calls[n0:]
    for c in [c for c in new if not c.ok and (getattr(c, "note", "") or c.error)]:
        err = getattr(c, "note", "") or c.error
        why = ("rate-limited (429)" if "429" in err else "not reachable" if "connect" in err.lower()
               else f"failed ({err[:60]})")
        then = "used the next provider" if any(x.ok for x in new) else "used pattern matching"
        note(f"Reading the {what}: {c.provider} {why}; {then}.")
    if use_llm and not any(c.ok for c in calls[n0:]):
        last = calls[-1] if len(calls) > n0 else None  # raw errors stay in the AI call log on the Report step
        why = ("no AI provider is set up" if last is None
               else "Ollama is not running on this computer" if last.provider == "ollama"
               and "connect" in last.error.lower() else f"{last.provider} returned an error")
        note(f"AI reading of the {what} was not available ({why}), so Round Check used pattern matching only. "
             "Check each value against its quote. To use AI, add a free key in the sidebar or start Ollama.")
    return out


# ---------------------------------------------------------------- step 0: files
def read_docs(files: dict, source: str):
    """files: kind -> (filename, bytes). Parses in memory; bytes are not kept."""
    parse = mod("parse")
    docs = {"source": source, "files": {k: v[0] for k, v in files.items() if v}}
    fix = "Fix the file and upload it again, or try the sample company to see how Round Check works."
    # the uploaders' type= lists already refuse wrong extensions, in the browser and on the server
    for name, data in [v for v in files.values() if v]:
        if not data:
            raise Friendly(f"{name} is empty (0 bytes). {fix}")
        if len(data) > MAX_MB * 1024 * 1024:
            raise Friendly(f"{name} is {len(data) / 1024 / 1024:.0f} MB; the limit is {MAX_MB} MB per file. "
                           "Save a smaller copy (for example without embedded images) and upload it again.")

    def step(kind, fn):
        name = files[kind][0]
        try:
            return fn(io.BytesIO(files[kind][1]))
        except (ValueError, KeyError) as e:
            raise Friendly(f"Could not read {name}: {e} {fix}") from None
        except Exception:
            logging.exception("Could not read %s", name)
            raise Friendly(f"Could not read {name}. It may be damaged or password-protected: open it, save a "
                           f"fresh copy as {Path(name).suffix.upper().lstrip('.')} and upload it again. "
                           "Or try the sample company first.") from None

    def doc_pages(kind):
        return step(kind, parse.docx_pages if files[kind][0].lower().endswith(".docx") else parse.pdf_pages)

    docs["term_pages"] = doc_pages("term")
    docs["safe_pages"] = doc_pages("safe") if files.get("safe") else []
    docs["facts"] = step("model", parse.read_model)
    docs["deck_pages"] = step("deck", parse.pdf_pages) if files.get("deck") else []
    docs["cap"], docs["safe_terms"] = step(
        "cap", lambda b: S.parse_cap_table(b.read().decode("utf-8-sig", errors="replace")))
    if not any(h.cls == "common" for h in docs["cap"]):
        raise Friendly("The cap table needs at least one holder with cls 'common' (for example Founder A). "
                       "Download the cap-table template on this page to see the layout.")
    if not sum(h.shares for h in docs["cap"]):
        raise Friendly("The cap table has no shares: every row has 0 in the shares column. "
                       "Fill in the shares each holder owns today and upload it again.")
    if not docs["facts"]:
        note("No cash, burn or other metrics were found in the model: Round Check looks for labels such as "
             "'Cash' or 'Monthly burn' with a number to their right. You can type cash and burn on the Reveal "
             "step instead, and the deck-vs-model check will have less to compare.")
    ss.docs = docs
    ss.log = {**ss.log, "files": docs["files"], "cap_table": [asdict(h) for h in docs["cap"]]}


def step_files():
    st.header("Start")
    if ss.docs:
        d = ss.docs
        st.success(f"Files read ({d['source']}).")
        st.markdown("\n".join(f"- **{FILE_LABELS[k]}**: {md_escape(v)}" for k, v in d["files"].items()))
        st.caption(f"Term sheet: {len(d['term_pages'])} page(s) · Existing SAFE: {len(d['safe_pages'])} page(s) · "
                   f"Model: {len(d['facts'])} metric(s) found · Deck: {len(d['deck_pages'])} page(s) · "
                   f"Cap table: {len(d['cap'])} holder(s)")
        if st.button("Use different files (starts over)"):
            reset_all()
            st.rerun()
        return
    if st.button("Try the sample company", type="primary", width="stretch"):
        names = {"term": "term_sheet.pdf", "safe": "safe.pdf", "model": "model.xlsx", "deck": "deck.pdf",
                 "cap": "cap_table.csv"}
        missing = [n for n in names.values() if not (SAMPLE / n).exists()]
        if missing:
            raise Friendly(f"Sample files are missing ({', '.join(missing)}). "
                           "Run `python sample/make_sample.py` once, then try again.")
        read_docs({k: (n, (SAMPLE / n).read_bytes()) for k, n in names.items()}, "sample company")
        ss.step = 1  # one click from the opening screen to the first checkpoint
        st.rerun()
    st.caption("Nordlys Robotics SAS is made up: a seed term sheet, an earlier SAFE held by Angel 1, a financial "
               "model, a pitch deck and a cap table. No upload or key needed; about 7 short steps.")
    st.write("Round Check reads your round documents, then asks you to guess the key numbers before it shows "
             "the maths. You check every value it reads and make every decision yourself.")
    st.caption(f"Reading mode: {reading_mode()} Change it in the sidebar (on a phone, the » button at the top left).")
    with st.expander("Or upload your own files"):
        upload_form()


def upload_form():
    term = st.file_uploader("Term sheet or SAFE (PDF or DOCX)", type=["pdf", "docx"])
    model = st.file_uploader("Financial model (XLSX)", type=["xlsx"])
    safe = st.file_uploader("Existing SAFE already signed (PDF or DOCX, optional)", type=["pdf", "docx"],
                            help="A SAFE that converts in this round. Its cap, discount and MFN are checked too.")
    deck = st.file_uploader("Pitch deck (PDF, optional)", type=["pdf"])
    cap = st.file_uploader("Cap table (CSV with columns name, cls, shares, invested)", type=["csv"],
                           help="cls is one of common, pool, preferred, safe. Use labels like "
                                "'Founder A' or 'Angel 1', not real names.")
    st.download_button("Download a cap-table template (CSV)", CAP_TEMPLATE, "cap_table_template.csv", "text/csv")
    st.caption(f"Use labels like \"Founder A\", not real names. Text PDFs only: scanned PDFs cannot be read. "
               f"Up to {MAX_MB} MB per file.")
    needed = [lb for lb, f in (("Term sheet or SAFE", term), ("Financial model", model), ("Cap table", cap)) if not f]
    if needed:
        st.info("Still needed before Round Check can read your files: " + ", ".join(needed) + ". "
                "The existing SAFE and the deck are optional.")
    if st.button("Read my files", type="primary", disabled=bool(needed)):
        files = {k: (f.name, f.getvalue()) if f else None
                 for k, f in {"term": term, "safe": safe, "model": model, "deck": deck, "cap": cap}.items()}
        with st.spinner("Reading your files..."):
            read_docs(files, "your files")
        ss.step = 1
        st.rerun()


# ---------------------------------------------------------------- step 1: guesses
def step_guesses():
    st.header("Your guesses")
    g = ss.log.get("guesses")
    if g:
        st.success(f"Guesses locked at {g['locked_at']} UTC for {g['holder']}. They can no longer change.")
        c = st.columns(3)
        c[0].metric("Dilution", f"{g['dilution_pts']:.1f} pts")
        c[1].metric("Payout at a €20M exit", eur(g["payout_20m"]))
        c[2].metric("Runway after the round", f"{g['runway_months']:.1f} months")
        if g.get("example_values"):
            st.warning(EXAMPLE_NOTE)
        return
    st.write("Before Round Check shows any results, write down what you expect. "
             "Comparing your guess with the maths shows where your intuition and the terms differ.")
    cap = ss.docs["cap"]
    commons = [h.name for h in cap if h.cls == "common"]
    holder = st.selectbox("Which cap-table holder are you?", commons,
                          index=commons.index("Founder A") if "Founder A" in commons else 0)
    total = sum(h.shares for h in cap)
    own = sum(h.shares for h in cap if h.name == holder) / total * 100 if total else 0
    st.info(f"From your cap table: {holder} owns {own:.2f} % of the company today (fully diluted).")
    ex = EXAMPLE_GUESSES
    with st.form("guesses"):
        st.markdown("**Example values are filled in: change them to your own guess.** Rough is fine.")
        dil = st.number_input("Dilution: how many percentage points of ownership will you lose in this round?",
                              min_value=0.0, max_value=100.0, value=ex[0], step=0.5, format="%.1f",
                              help=f"Example: going from {own:.0f} % to {max(own - 8, 0):.0f} % is 8 points.")
        pay = st.number_input("Payout to you if the company is sold for €20M after this round (EUR)",
                              min_value=0.0, value=ex[1], step=100_000.0, format="%.0f")
        run = st.number_input("Runway after the round, in months (cash plus new money, at today's burn)",
                              min_value=0.0, value=ex[2], step=1.0, format="%.1f")
        st.caption("Once locked, these guesses cannot be edited. Tab moves to the next box. If you keep the "
                   "examples, the reveal and the report say so.")
        if st.form_submit_button("Lock my guesses and continue", type="primary"):
            if None in (dil, pay, run):
                st.error("Fill in all three guesses before locking: " + ", ".join(
                    n for n, v in (("dilution", dil), ("payout", pay), ("runway", run)) if v is None) + " is empty.")
            else:
                ss.log = {**ss.log, "guesses": S.lock_guesses(holder, dil, pay, run,
                                                              example_values=(dil, pay, run) == ex)}
                ss.step += 1  # locking is this step's only job: go straight to Confirm terms
                st.rerun()


# ---------------------------------------------------------------- step 2: terms
def _num(v):
    if isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def term_input(t: Term, p: str = ""):
    k, v, label, key = t.key, t.value, TERM_LABELS.get(t.key, t.key), f"{p}t_{t.key}"
    if k in CHOICE_OPTS:
        opts = list(CHOICE_OPTS[k])
        return st.selectbox(label, opts, index=opts.index(v) if v in opts else None, key=key,
                            format_func=CHOICE_OPTS[k].get, placeholder="Choose a value")
    if k in BOOL_KEYS:
        return st.selectbox(label, [True, False], index={True: 0, False: 1}.get(v) if isinstance(v, bool) else None,
                            key=key, format_func=lambda b: "Yes" if b else "No", placeholder="Choose a value")
    n = _num(v)
    if k in INT_KEYS:
        out = st.number_input(label, min_value=0, step=1, value=int(n) if n is not None else None, key=key)
        return None if out is None else int(out)
    if k in PCT_KEYS:
        out = st.number_input(label, min_value=0.0, max_value=100.0, step=0.5, format="%.2f",
                              value=n * 100 if n is not None else None, key=key)
        return None if out is None else out / 100
    if k in MULT_KEYS:
        return st.number_input(label, min_value=0.0, step=0.25, format="%.2f", value=n, key=key)
    out = st.number_input(label, min_value=0.0, step=10_000.0, format="%.0f", value=n, key=key)
    if out is not None:  # the box cannot show thousands separators
        st.caption(f"= {eur(out)}")
    return out


def _same(a, b) -> bool:
    na, nb = _num(a), _num(b)
    if na is not None and nb is not None:
        return abs(na - nb) < 1e-9
    return a == b


def clean(t: Term) -> bool:
    """Quote verified and the value read from it. A yes/no or category that regex inferred from a keyword is
    low confidence (a negation nearby can flip it), so it keeps its own tick."""
    low = t.source == "regex" and (t.key in BOOL_KEYS or t.key in CHOICE_OPTS)
    return t.status == "found" and bool(t.quote) and t.value is not None and not low


def term_cards(terms: list[Term], p: str) -> tuple[dict, int, dict]:
    """Cards grouped by related terms. Clean, unedited values share one tick per group; edited, low-confidence
    and not-found values keep their own tick. Returns (values, terms reviewed, {group: keys its tick covered})."""
    values, done, na, ticks = {}, 0, [], {}
    for gi, (gname, keys) in enumerate(TERM_GROUPS.items()):
        ts = [t for t in terms if t.key in keys]
        if not ts:
            continue
        grouped = []
        with st.container(border=True):
            st.markdown(f"#### {gname}")
            for t in ts:
                found = t.status != "not_found" and t.quote
                if t.key in SAFE_ONLY and not found and values.get("instrument", (None,))[0] == "priced":
                    values[t.key] = (None, True)  # a SAFE-only term a priced document does not state
                    done += 1
                    na.append(TERM_LABELS[t.key])
                    continue
                with st.container(border=True):
                    badge = (f":green-badge[found · page {t.page}]" if found else ":orange-badge[not found]")
                    st.markdown(f"**{TERM_LABELS.get(t.key, t.key)}** {badge}")
                    explain(t.key)
                    if found:
                        st.markdown(blockquote(t.quote))
                        st.caption(f"Page {t.page} · read by {SOURCE_LABELS.get(t.source, t.source)}")
                    val = term_input(t, p)
                    if clean(t) and _same(val, t.value):
                        grouped.append(t.key)
                        values[t.key] = (val, False)
                        continue
                    if clean(t):
                        st.caption("You changed this value, so it needs its own tick.")
                    elif found:
                        st.caption("Read from a keyword, not a number in the quote: check it on its own.")
                    absent = (not found) and st.checkbox("Not in this document", key=f"{p}nd_{t.key}")
                    ok = st.checkbox("I checked this value", key=f"{p}rv_{t.key}")
                    if ok and val is None and not absent:
                        st.caption(":orange[Type a value or tick \"Not in this document\".]")
                    values[t.key] = (val, absent)
                    done += ok and (val is not None or absent)
            if grouped:
                names = ", ".join(TERM_LABELS[k] for k in grouped)
                if st.checkbox(f"I checked these {len(grouped)} values against their quotes: {names}",
                               key=f"{p}grp_{gi}"):
                    done += len(grouped)
                    ticks[gname] = grouped
    if na:
        st.info(f"N/A for a priced round (not in this document): {', '.join(na)}.")
    return values, done, ticks


def missing_terms(terms: list[Term]) -> list[str]:
    """Keys the document seems to state but extraction did not find."""
    inst = next((t.value for t in terms if t.key == "instrument"), None)
    fn = getattr(mod("extract"), "expected_missing", None)
    if fn:
        try:
            return list(fn(terms, inst))
        except Exception:  # the check is advisory: fall back to the maths' own needs
            logging.exception("expected_missing failed")
    need = NEEDED["safe" if str(inst or "").startswith("safe") else "priced"]
    return [t.key for t in terms if t.status == "not_found" and t.key in need]


def confirm(terms: list[Term], values: dict) -> list[Term]:
    out = []
    for t in terms:
        val, absent = values[t.key]
        if absent:
            out.append(Term(t.key, None, t.quote, t.page, "not_found", "founder"))
        elif _same(val, t.value):
            out.append(Term(t.key, val, t.quote, t.page, "confirmed", t.source))
        else:
            out.append(Term(t.key, val, t.quote, t.page, "edited", "founder"))
    return out


def read_terms(pages: list[str], what: str, keys) -> list[Term]:
    found = {t.key: t for t in run_extract(mod("extract").extract_terms, pages, what)}
    return [found.get(k) or Term(k, None, status="not_found", source="regex") for k in keys]


def step_terms():
    st.header("Confirm terms")
    files = ss.docs["files"]
    has_safe = bool(ss.docs["safe_pages"])
    if ss.confirmed:
        st.success("Terms confirmed. These values are used for all the maths.")
        groups = [(files["term"], ss.confirmed)] + ([(files["safe"], ss.safe_doc_confirmed)] if has_safe else [])
        st.dataframe(pd.DataFrame([{"Document": name, "Term": TERM_LABELS.get(t.key, t.key),
                                    "Value": "not in this document" if t.value is None else str(t.value),
                                    "Status": t.status, "Page": t.page} for name, ts in groups for t in ts]),
                     hide_index=True, width="stretch")
        if st.button("Re-open terms (clears the maths and later decisions)"):
            ss.confirmed, ss.safe_doc_confirmed, ss.result, ss.conflicts, ss.clauses = None, None, None, None, None
            ss.log = {**ss.log, "terms": [], "maths": None, "decisions": []}
            st.rerun()
        return
    if ss.terms is None or (has_safe and ss.safe_doc_terms is None):
        with st.spinner("Reading the documents. AI reading can take a minute or more; No-LLM mode in the sidebar "
                        "is instant."):
            ss.terms = read_terms(ss.docs["term_pages"], "term sheet", TERM_KEYS)
            if has_safe:
                ss.safe_doc_terms = read_terms(ss.docs["safe_pages"], "existing SAFE", SAFE_KEYS)
        st.rerun()
    st.write("Each value below was read from your document. Compare it with the quote and fix it if needed. "
             "Values whose quote checked out cleanly share one tick per group; changed, keyword-read and *not "
             "found* values have their own tick. *Not found* needs a value or \"Not in this document\".")
    missing = missing_terms(ss.terms) + (missing_terms(ss.safe_doc_terms) if has_safe else [])
    if missing:
        n = len(missing)
        st.warning(f"{n} term{'s' if n != 1 else ''} the document seems to state {'were' if n != 1 else 'was'} "
                   f"not found, please check {'them' if n != 1 else 'it'}: "
                   + ", ".join(dict.fromkeys(TERM_LABELS.get(k, k) for k in missing)) + ".")
    st.subheader(f"From the term sheet ({files['term']})")
    values, done, ticks = term_cards(ss.terms, "")
    total, all_ticks = len(ss.terms), {files["term"]: ticks}
    if has_safe:
        st.subheader(f"From the existing SAFE ({files['safe']})")
        st.caption("This SAFE converts in the round. Its cap and discount are used when the cap table has none.")
        safe_values, safe_done, all_ticks[files["safe"]] = term_cards(ss.safe_doc_terms, "safe_")
        done, total = done + safe_done, total + len(ss.safe_doc_terms)
    st.progress(done / total, text=f"{done} of {total} terms reviewed")
    if st.button("Confirm all reviewed terms and see the maths", type="primary", disabled=done < total):
        ss.confirmed = confirm(ss.terms, values)
        ss.safe_doc_confirmed = confirm(ss.safe_doc_terms, safe_values) if has_safe else None
        at = S.now_iso()
        by = {(doc, k): f"group tick: {g}" for doc, gs in all_ticks.items() for g, ks in gs.items() for k in ks}
        na = {(files["term"], k): "n/a for a priced round" for k in SAFE_ONLY
              if values[k] == (None, True) and not ss.get(f"nd_{k}")}
        by = {**na, **by}
        ss.log = {**ss.log,
                  "terms": [{**asdict(t), "document": name, "confirmed_at": at,
                             "checked_by": by.get((name, t.key), "own tick")}
                            for name, ts in ((files["term"], ss.confirmed),
                                             (files.get("safe"), ss.safe_doc_confirmed or []))
                            for t in ts],
                  "term_group_ticks": [{"document": doc, "group": g, "terms": ks, "at": at}
                                       for doc, gs in all_ticks.items() for g, ks in gs.items()]}
        ss.step += 1  # confirming is this step's only job: go straight to the reveal
        st.rerun()
    if done < total:
        st.caption(f"The confirm button unlocks when every group and card is ticked ({total - done} to go). "
                   "There is no approve-all.")


# ---------------------------------------------------------------- step 3: reveal
def compute(over: dict | None = None, safe_over: dict | None = None, drop_safes: bool = False) -> dict:
    """The round maths on the confirmed terms. over / safe_over replace term values (clause counterfactuals).
    drop_safes leaves out the earlier SAFEs that convert in this round (guess-gap attribution only)."""
    maths = mod("maths")
    t = {**{x.key: x.value for x in ss.confirmed}, **(over or {})}
    cap, assumptions = list(ss.docs["cap"]), []
    amount = _num(t.get("investment_amount"))
    inst = t.get("instrument") or ("safe_post" if t.get("valuation_cap") and not t.get("pre_money_valuation")
                                   else "priced")
    if not t.get("instrument"):
        assumptions.append(f"No instrument was confirmed; calculated as: {CHOICE_OPTS['instrument'][inst]}.")

    def need(*keys):
        missing = [TERM_LABELS[k] for k in keys if _num(t.get(k)) is None]
        if missing:
            raise Friendly(f"The maths needs: {', '.join(missing)}. Go back to Confirm terms, re-open them "
                           "and type the value from your document.")

    # Earlier SAFEs in the cap table with no shares yet convert together in this round
    pending = [] if drop_safes else [h for h in cap if h.cls == "safe" and h.shares <= 0]
    base = [h for h in cap if not (h.cls == "safe" and h.shares <= 0)]
    doc = {**{x.key: x.value for x in ss.safe_doc_confirmed or []}, **(safe_over or {})}
    earlier = []
    pre_doc = doc.get("instrument") == "safe_pre"
    # every pre-money SAFE converting in this round (the cap-table SAFEs with a known cap are taken as post-money)
    pre_amounts = ([h.invested for h in pending if pre_doc and h.name not in ss.docs["safe_terms"]]
                   + ([amount] if inst == "safe_pre" and amount else []))
    for h in pending:
        known = ss.docs["safe_terms"].get(h.name)
        scap = (known or {}).get("valuation_cap") or _num(doc.get("valuation_cap")) or ss.safe_caps.get(h.name)
        if not scap:
            raise Friendly(f"{h.name} holds a SAFE with no shares yet. Enter its valuation cap above "
                           "so it can be converted in this round.")
        disc = known["discount"] if known else (_num(doc.get("discount")) or 0.0)
        if safe_over and "discount" in safe_over:
            disc = safe_over["discount"]
        if pre_doc and not known:
            scap = maths.effective_post_money_cap(scap, pre_amounts)
            assumptions.append(f"{h.name}'s SAFE is pre-money: approximate. Calculated as post-money with an "
                               f"effective cap of €{scap:,.0f} (pre-money cap + all pre-money SAFE amounts).")
        earlier.append((h.name, h.invested, scap, disc))
        src = "the cap table" if known else ("the existing SAFE document" if _num(doc.get("valuation_cap"))
                                             else "the value typed above")
        assumptions.append(f"{h.name}'s SAFE (€{h.invested:,.0f}, cap €{scap:,.0f}"
                           + (f", discount {disc:.0%}" if disc else "") + f", from {src}) converts in this round.")

    if inst.startswith("safe"):
        need("investment_amount", "valuation_cap")
        vcap = float(t["valuation_cap"])
        if inst == "safe_pre":
            vcap = maths.effective_post_money_cap(vcap, pre_amounts)
            assumptions.append(f"Pre-money SAFE: approximate. Calculated as a post-money SAFE with an effective cap "
                               f"of €{vcap:,.0f} (pre-money cap €{float(t['valuation_cap']):,.0f} + all pre-money "
                               f"SAFE amounts €{sum(pre_amounts):,.0f}).")
        res = maths.convert_post_money_safes(base, [*earlier, ("New SAFE investor", amount, vcap,
                                                               _num(t.get("discount")) or 0.0)])
    else:
        need("investment_amount", "pre_money_valuation")
        pre = float(t["pre_money_valuation"])
        pool = _num(t.get("option_pool_post_pct"))
        liq = _num(t.get("liq_pref_multiple"))

        def run(round_price):
            conv = maths.convert_post_money_safes(base, earlier, round_price) if earlier else None
            out = maths.priced_round(conv.post if conv else base, pre, amount, pool or 0.0,
                                     1.0 if liq is None else liq, bool(t.get("participating")),
                                     _num(t.get("participation_cap_multiple")))
            out.notes = (conv.notes if conv else []) + out.notes
            return out

        res = run(None)
        if any(d for *_, d in earlier):
            # shortcut: one re-run with the round price from the cap-only pass; exact when the cap applies
            res = run(res.price_per_share)
        if pool is None:
            assumptions.append("No option-pool target in the document: no pool top-up calculated.")
        if liq is None:
            assumptions.append("No liquidation preference in the document: calculated as 1x non-participating.")
    holder = ss.log["guesses"]["holder"]
    table = maths.waterfall_table(res.post, EXITS)
    facts = {f.metric: f for f in ss.docs["facts"]}
    total = sum(h.shares for h in ss.docs["cap"])
    before = {}  # ownership from the uploaded cap table, before any SAFE converts
    for h in ss.docs["cap"]:
        before[h.name] = before.get(h.name, 0.0) + h.shares / total
    return {"instrument": inst, "res": res, "holder": holder, "table": table, "assumptions": assumptions,
            "facts": facts, "amount": amount, "before": before,
            "dilution_pts": maths.dilution(before, res.ownership_after, holder) * 100,
            "payout_20m": next(row for row in table if row["exit"] == 20e6).get(holder, 0.0)}


def off_by(guess, actual) -> float | None:
    return None if actual is None else abs(guess - actual) / abs(actual) if actual else 0.0


def far_off(rel) -> bool:
    return rel is not None and round(rel, 2) >= 0.2  # same rounding as the "% off" label


def driver_paths(r: dict, runway: float | None, cash, burn) -> dict:
    """For each guessed metric: (start value, [(term, value after adding that term)]), headline term first.
    Every value comes from compute() with the later terms neutralised; no LLM is involved."""
    no_pref = {"liq_pref_multiple": 0.0, "participating": False, "participation_cap_multiple": None}
    if r["instrument"] == "priced":
        layers = [("the new investor's stake", compute({**no_pref, "option_pool_post_pct": 0.0}, drop_safes=True)),
                  ("the earlier SAFE converting", compute({**no_pref, "option_pool_post_pct": 0.0})),
                  ("the option-pool top-up", compute(no_pref)),
                  ("the liquidation preference and participation", r)]
    else:
        layers = [("the new SAFE", compute(drop_safes=True)), ("the earlier SAFE converting", r)]
    own0 = r["before"].get(r["holder"], 0.0)
    out = {"dilution_pts": (0.0, [(n, x["dilution_pts"]) for n, x in layers]),
           "payout_20m": (own0 * 20e6, [(n, x["payout_20m"]) for n, x in layers])}
    if runway is not None:
        out["runway_months"] = (0.0, [("the new money from this round", r["amount"] / burn),
                                      ("the cash already in the bank", runway)])
    return out


def show_gap(col, label, guess, actual, fmt, why: dict | None = None):
    with col.container(border=True):
        st.markdown(f"**{label}**")
        st.markdown(f"Your guess: {fmt(guess)}")
        st.markdown(f"#### Maths: {fmt(actual) if actual is not None else 'not computed'}")
        rel = off_by(guess, actual)
        if rel is None:
            return
        if abs(guess - actual) < 1e-9:
            st.markdown(":green-background[Guess matches the maths]")
            return
        text = f"Gap: guess {fmt(abs(guess - actual))} too {'high' if guess > actual else 'low'} ({rel:.0%} off)"
        st.markdown(f":orange-background[**{text}**]" if far_off(rel) else f":gray-background[{text}]")
        if why and why["driver"]:
            st.markdown(f"Most of the gap: **{why['driver']}** ({fmt(why['share'])} of it).")
            explain(next((k for w, k in (("pool", "option_pool_post_pct"), ("preference", "liq_pref_multiple"))
                          if w in why["driver"]), None))
        elif why:
            st.caption("No single term in this round explains the gap: your guess is past what every term "
                       "together does.")


def step_reveal():
    st.header("Reveal: your guesses vs the maths")
    no_cap = not any(x.key == "valuation_cap" and x.value for x in ss.safe_doc_confirmed or [])
    for h in [h for h in ss.docs["cap"] if h.cls == "safe" and h.shares <= 0 and no_cap
              and h.name not in ss.docs["safe_terms"]]:
        ss.safe_caps[h.name] = st.number_input(f"Valuation cap of {h.name}'s SAFE (EUR, from that SAFE document)",
                                               min_value=0.0, step=100_000.0, format="%.0f",
                                               value=ss.safe_caps.get(h.name), key=f"safecap_{h.name}")
    r = compute()
    res, g, maths = r["res"], ss.log["guesses"], mod("maths")
    f = r["facts"]
    cash = f["cash"].value if "cash" in f else None
    burn = f["monthly_burn"].value if "monthly_burn" in f else None
    if cash is None or burn is None:
        st.warning("Cash or monthly burn was not found in the model. Type them to compute runway.")
        c = st.columns(2)
        cash = cash if cash is not None else c[0].number_input("Cash today (EUR)", min_value=0.0, value=None,
                                                               step=10_000.0, format="%.0f", key="cash_typed")
        burn = burn if burn is not None else c[1].number_input("Monthly burn (EUR)", min_value=0.0, value=None,
                                                               step=1_000.0, format="%.0f", key="burn_typed")
    runway = maths.runway_months(cash, r["amount"], burn) if cash is not None and burn else None
    r["runway_months"] = runway

    gaps = [("Your dilution", g["dilution_pts"], r["dilution_pts"], lambda x: f"{x:.1f} pts"),
            ("Your payout at a €20M exit", g["payout_20m"], r["payout_20m"], eur),
            ("Runway after the round", g["runway_months"], runway, lambda x: f"{x:.1f} months")]
    far = sum(far_off(off_by(gu, ac)) for _, gu, ac, _ in gaps)
    st.subheader(f"{far} of {len(gaps)} guesses are 20 % or more away from the maths")
    if g.get("example_values"):
        st.warning(EXAMPLE_NOTE)
    try:
        paths = driver_paths(r, runway, cash, burn)
    except (ValueError, Friendly):  # attribution is extra: the reveal still shows without it
        logging.exception("Guess-gap attribution failed")
        paths = {}
    whys, gap_log = [], []
    for key, (label, guess, actual, fmt) in zip(("dilution_pts", "payout_20m", "runway_months"), gaps):
        why = S.gap_driver(guess, *paths[key]) if key in paths and actual is not None else None
        whys.append(why)
        gap_log.append({"metric": key, "guess": guess, "maths": actual,
                        "gap": None if actual is None else guess - actual,
                        "main_driver": why and why["driver"], "driver_share": why and why["share"],
                        "terms": why and why["parts"]})
    for col, (label, guess, actual, fmt), why in zip(st.columns(3), gaps, whys):
        show_gap(col, label, guess, actual, fmt, why)
    st.caption("The main driver is computed by adding the terms one at a time (headline term first) and taking "
               "the term whose step covers most of the distance between your guess and the maths.")
    for a in r["assumptions"]:
        st.info(a)

    st.subheader("Ownership before and after")
    before = r["before"]
    names = list(dict.fromkeys([*before, *res.ownership_after]))
    st.dataframe(pd.DataFrame([{"Holder": n, "Before (%)": before.get(n, 0) * 100,
                                "After (%)": res.ownership_after.get(n, 0) * 100,
                                "Change (pts)": (res.ownership_after.get(n, 0) - before.get(n, 0)) * 100}
                               for n in names]),
                 hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="%.2f")
                                for c in ("Before (%)", "After (%)", "Change (pts)")})

    st.subheader("Who gets what at each exit value")
    long = [{"Exit": f"€{row['exit'] / 1e6:g}M", "Holder": k, "Payout (EUR)": v}
            for row in r["table"] for k, v in row.items() if k != "exit"]
    df = pd.DataFrame(long)
    wide = df.pivot(index="Holder", columns="Exit", values="Payout (EUR)")[[f"€{e / 1e6:g}M" for e in EXITS]]
    st.caption("Columns are the sale price of the company; cells are what each holder receives, after "
               "liquidation preferences. Rounded: exact figures are in the decision log.")
    st.dataframe(wide.map(eur_short).reset_index(), hide_index=True, width="stretch")
    order = [f"€{e / 1e6:g}M" for e in EXITS]
    chart = alt.Chart(df[df["Payout (EUR)"] > 0]).mark_bar().encode(
        x=alt.X("Exit:N", sort=order, title="Exit value", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Payout (EUR):Q", stack="zero", title="Payout (EUR)",
                axis=alt.Axis(labelExpr="'€' + datum.value / 1e6 + 'M'")),
        color=alt.Color("Holder:N", scale=alt.Scale(scheme="tableau10"),
                        legend=alt.Legend(orient="bottom", columns=3)),
        tooltip=["Exit", "Holder", alt.Tooltip("Payout (EUR):Q", format=",.0f")],
    ).properties(height=320, title="Payout per holder at each exit value").configure_axis(
        labelFontSize=14, titleFontSize=14).configure_legend(labelFontSize=14, titleFontSize=14).configure_title(
        fontSize=16)
    st.altair_chart(chart, width="stretch")

    st.subheader("Runway bought")
    if runway is None:
        st.caption("Runway not computed: cash and monthly burn are needed.")
    else:
        st.markdown(f"(cash {eur(cash)} + round {eur(r['amount'])}) / burn {eur(burn)} per month = "
                    f"**{runway:.1f} months**. The new money alone covers {r['amount'] / burn:.1f} months.")
        cells = [f"{METRIC_LABELS[m]}: {f[m].cell}" for m in ("cash", "monthly_burn") if m in f]
        if cells:
            st.caption("From the model: " + " · ".join(cells))

    with st.expander("How this was calculated"):
        st.markdown("\n".join(f"{i}. {md_escape(n)}" for i, n in enumerate(res.notes, 1)))
        doc = (maths.__doc__ or "").split("Modelling choices", 1)
        if len(doc) == 2:
            st.markdown("**Modelling choices**")
            st.text(doc[1].split(":", 1)[-1].strip())
        st.caption("Dilution here = your ownership before minus after, in percentage points.")

    ss.result = r
    ss.log = {**ss.log, "maths": {
        "instrument": r["instrument"], "holder": r["holder"], "dilution_pts": r["dilution_pts"],
        "payout_20m": r["payout_20m"], "runway_months": runway, "price_per_share": res.price_per_share,
        "new_pool_shares": res.new_pool_shares, "ownership_before": before,
        "ownership_after": res.ownership_after, "waterfall": r["table"], "assumptions": r["assumptions"],
        "notes": res.notes}, "guess_gaps": gap_log}


# ---------------------------------------------------------------- steps 4-5: decision cards
def decision_cards(kind: str, items: list, label, render, extra):
    """Show resolved items as a list and the first unresolved one as a card. One at a time, no resolve-all."""
    labels = [label(i) for i in items]
    subjects = [lb if labels.count(lb) == 1 else f"{lb} ({n + 1})" for n, lb in enumerate(labels)]
    done = S.decided(ss.log, kind)
    n_done = sum(s in done for s in subjects)
    st.progress(n_done / max(len(items), 1), text=f"{n_done} of {len(items)} decided")
    for d in [d for d in ss.log["decisions"] if d["kind"] == kind]:
        st.markdown(f"- **{md_escape(d['subject'])}**: {d['choice_label']} — {md_escape(d['reason'])}")
    todo = [n for n, s in enumerate(subjects) if s not in done]
    if not todo:
        st.success("All decided.")
        return
    idx = todo[0]
    item = items[idx]
    with st.container(border=True):
        render(item)
        opts = S.CHOICES[kind]
        choice = st.radio("Your decision", list(opts), format_func=opts.get, index=None, key=f"{kind}_c_{idx}",
                          horizontal=True)
        cell = None
        if choice == "deck_right":
            cell = st.text_input("Model cell that needs fixing (for example Summary!C7)", key=f"{kind}_cell_{idx}")
        reason = st.text_area("Your reason (at least 10 characters)", key=f"{kind}_r_{idx}", height=80)
        if st.button("Save this decision", type="primary", key=f"{kind}_save_{idx}"):
            try:
                more = {**extra(item), **({"model_cell_to_fix": cell.strip()} if cell else {})}
                ss.log = S.add_decision(ss.log, kind, subjects[idx], choice or "", reason, more)
                st.rerun()
            except ValueError as e:
                st.error(str(e))


def step_conflicts():
    st.header("Deck vs model")
    if not ss.docs["deck_pages"]:
        ss.conflicts = []
        st.info("No deck was uploaded, so there is nothing to compare. Continue to the clauses.")
        return
    if ss.conflicts is None:
        with st.spinner("Reading the deck and comparing it with the model. AI reading can take a minute or more."):
            claims = run_extract(mod("extract").extract_claims, ss.docs["deck_pages"], "deck")
            rec = mod("reconcile")
            ss.conflicts = rec.reconcile(claims, ss.docs["facts"], ss.confirmed)
            ss.unchecked = rec.unchecked(claims, ss.docs["facts"], ss.confirmed)
            ss.log = {**ss.log, "not_checked": ss.unchecked}
        st.rerun()
    if ss.get("unchecked"):
        st.caption("Not checked (missing data in the deck or model): "
                   + ", ".join(METRIC_LABELS.get(m, m) for m in ss.unchecked))
    if not ss.conflicts:
        st.success("No differences above 5 % were found between the deck and the model.")
        return
    st.write("Each card shows a number the deck states and the matching number in the model. "
             "Decide which one is right and say why.")

    def render(c):
        sev = {"high": "red", "medium": "orange", "low": "gray"}.get(c.severity, "gray")
        gap = {"high": "more than 20 % apart", "medium": "5 to 20 % apart"}.get(c.severity, "small gap")
        st.markdown(f"**{METRIC_LABELS.get(c.metric, c.metric)}** :{sev}-badge[{gap}]")
        a, b = st.columns(2)
        with a:
            st.markdown("**Deck**" + (f" · page {c.deck_page}" if c.deck_page else ""))
            st.markdown(blockquote(c.deck_quote or "(no quote)"))
            st.markdown(f"Deck says: **{num(c.deck_value)}**")
        with b:
            st.markdown(f"**Model** · {md_escape(c.model_cell.replace(',', ', ')) or 'computed'}")
            st.markdown(f"Model says: **{num(c.model_value)}**")
            st.caption(md_escape(c.explanation))
        if c.context:
            st.markdown((":violet-badge[basis differs] " if c.basis_differs else "") + md_escape(c.context))

    decision_cards("conflict", ss.conflicts, lambda c: METRIC_LABELS.get(c.metric, c.metric), render,
                   lambda c: {"deck_quote": c.deck_quote, "deck_page": c.deck_page, "model_cell": c.model_cell,
                              "deck_value": c.deck_value, "model_value": c.model_value, "context": c.context})


def clause_cost(c) -> str:
    """Founder payout at each exit and ownership with the public-standard term swapped in. "" when not modelled."""
    cl = mod("clauses")
    swap = cl.standard_swap(c.clause)
    r0 = ss.result
    if not (c.differs and swap and r0):
        return ""
    over, label = swap
    holder, scenario = r0["holder"], ""
    try:
        if "anti_dilution" in over:  # only visible in a down round: model one next to the other
            if r0["instrument"] != "priced":
                return ""
            maths, res = mod("maths"), r0["res"]
            kw = {"conversion_price": res.price_per_share, "new_amount": r0["amount"]}
            a = maths.down_round(res.post, "Investor 1", method="full_ratchet", **kw)
            b = maths.down_round(res.post, "Investor 1", method="broad_weighted", **kw)
            t0, t1, own0, own1 = (maths.waterfall_table(a.post, EXITS), maths.waterfall_table(b.post, EXITS),
                                  a.ownership_after, b.ownership_after)
            scenario = (f" (scenario: a next round at half this round's price raising another "
                        f"EUR {r0['amount']:,.0f})")
        else:
            r1 = compute(None, over) if c.clause.endswith("(existing SAFE)") else compute(over)
            t0, t1, own0, own1 = r0["table"], r1["table"], r0["res"].ownership_after, r1["res"].ownership_after
    except (ValueError, Friendly):
        logging.exception("Clause cost for %s could not be computed", c.clause)
        return ""
    deltas = [(x["exit"], y.get(holder, 0.0) - x.get(holder, 0.0)) for x, y in zip(t0, t1)]
    if not scenario:  # the down-round scenario is not this round: kept out of the report's 20M total
        ss.clause_cost20[c.clause] = dict(deltas).get(20e6)
    return cl.cost_line(label, holder, deltas, (own1.get(holder, 0.0) - own0.get(holder, 0.0)) * 100, scenario)


def step_clauses():
    st.header("Clauses vs public standards")
    if ss.clauses is None:
        compare = mod("clauses").compare
        ss.clause_cost20 = {}
        ss.clauses = [replace(c, cost=clause_cost(c)) for c in
                      compare(ss.confirmed) + [replace(c, clause=f"{c.clause} (existing SAFE)")
                                               for c in compare(ss.safe_doc_confirmed or [])]]
    if not ss.clauses:
        st.info("No clauses to compare were found in the confirmed terms.")
        return
    differing = [c for c in ss.clauses if c.differs]
    matching = [c for c in ss.clauses if not c.differs]
    if matching:
        with st.container(border=True):
            st.markdown(f"**{len(matching)} clause{'s' if len(matching) != 1 else ''} match the public standard** "
                        ":green-badge[matches standard]")
            for c in matching:
                st.markdown(f"- **{md_escape(c.clause)}**" + (f" (page {c.page})" if c.page else "")
                            + f": {md_escape(c.what_changes)}")
                explain(CLAUSE_KEYS.get(c.clause.replace(" (existing SAFE)", "")))
            done = S.acknowledged(ss.log)
            if st.checkbox("I read these and they match the standard", key="ack_matching", value=done,
                           disabled=done) and not done:
                ss.log = S.acknowledge_matching(ss.log, [c.clause for c in matching])
                st.rerun()
            if done:
                st.caption(f"Acknowledged at {next(d['at'] for d in ss.log['decisions'] if d['kind'] == 'ack')} UTC.")
    if not differing:
        st.success("No clause differs from the public standard.")
        return
    st.write("Each card below differs from a public standard. Read both and record your call with a reason.")

    def render(c):
        st.markdown(f"**{md_escape(c.clause)}** " + (":orange-badge[differs from standard]" if c.differs
                                                     else ":green-badge[matches standard]"))
        explain(CLAUSE_KEYS.get(c.clause.replace(" (existing SAFE)", "")))
        a, b = st.columns(2)
        with a:
            st.markdown("**Public standard**")
            st.markdown(md_escape(c.standard))
            if c.standard_source:
                st.markdown(f"[Source]({c.standard_source})")
        with b:
            st.markdown("**Your document**" + (f" · page {c.page}" if c.page else ""))
            st.markdown(blockquote(c.found_quote) if c.found_quote else "_Not stated in the document._")
        st.markdown(f"What changes: {md_escape(c.what_changes)}")
        if c.cost:
            st.info(c.cost)

    decision_cards("clause", differing, lambda c: c.clause, render,
                   lambda c: {"quote": c.found_quote, "page": c.page, "what_changes": c.what_changes,
                              "standard_source": c.standard_source, "differs": c.differs, "cost": c.cost})


# ---------------------------------------------------------------- step 6a: what-if negotiation agent
def step_whatif():
    W, r0 = mod("whatif"), ss.result
    if not r0:
        return
    st.subheader("What if you counter?")
    st.caption("Ask in your own words. A free AI model turns your question into term changes "
               "(pattern matching in No-LLM mode), each tied to your own words. You check them, then the same round "
               "maths as the reveal runs once per scenario. The model never produces a number.")
    cur, inst, holder = {x.key: x.value for x in ss.confirmed}, r0["instrument"], r0["holder"]
    hint = ("What if the cap is 12M with no discount?" if inst.startswith("safe")
            else "What if participation is capped at 2x, or 1x non-participating?")
    q = st.text_input("Your what-if question", key="wi_q", placeholder=hint)
    if st.button("Read my question", key="wi_read"):
        use_llm = not ss.get("no_llm")
        ss.wi_plan = W.plan(q, inst, cur, use_llm=use_llm, **({"call_log": ss.calls, **llm_kwargs()} if use_llm else {}))
        ss.wi_rows, ss.wi_n = None, ss.wi_n + 1
    plan = ss.wi_plan
    if plan:
        for msg in plan.problems:
            st.warning(msg)
        if plan.scenarios:
            how = {"llm": "AI model", "llm+repair": "AI model, after one self-correction", "regex": "pattern matching"}
            with st.container(border=True):
                st.markdown(f"**Round Check read your question as** ({how.get(plan.source, plan.source)}):")
                for sc in plan.scenarios:
                    st.markdown(f"- **{md_escape(sc.name)}**: " + "; ".join(
                        f"{md_escape(W.describe(c.key, c.value))} (from “{md_escape(c.from_question)}”)"
                        for c in sc.changes))
                ok = st.checkbox("These are the changes I meant", key=f"wi_ok_{ss.wi_n}")
                if st.button("Run the maths", key="wi_run", type="primary", disabled=not ok):
                    ss.wi_rows = W.run(plan.scenarios, compute, r0, holder, EXITS)
    rows = ss.wi_rows
    if rows:
        base = {"Scenario": "As written", "Your ownership": f"{r0['res'].ownership_after.get(holder, 0.0):.1%}",
                "Change": "", **{f"€{e / 1e6:g}M exit": "" for e in EXITS}}
        table = [base]
        for r in rows:
            if "error" in r:
                st.error(f"{r['name']}: could not be calculated ({r['error']})")
                continue
            table.append({"Scenario": r["name"], "Your ownership": f"{r['ownership']:.1%}",
                          "Change": f"{r['ownership_delta_pts']:+.2f} pts",
                          **{f"€{e / 1e6:g}M exit": f"€{d:+,.0f}" for e, d in r["payout_deltas"].items()}})
        st.caption(f"{holder}'s payout change against the terms as written, at each exit value.")
        st.dataframe(pd.DataFrame(table), hide_index=True, width="stretch")
        good = [r for r in rows if "error" not in r]
        if good:
            st.write("Add a scenario to your negotiate list, with your reason. This is optional.")
            decision_cards("whatif", good, lambda r: r["name"], lambda r: st.info(W.effect_line(r, holder)),
                           lambda r: {"changes": r["changes"], "effect": W.effect_line(r, holder), "question": q})
    with st.expander("Which term moves your payout most?"):
        sens = W.sensitivity(compute, r0, inst, cur, holder, 20e6)
        if not sens:
            st.caption("No term in this round can be moved one step in the model.")
        else:
            st.caption(f"One change at a time, against the terms as written: {holder}'s payout at a €20M exit. "
                       "These are facts about the maths, not advice on what to ask for.")
            st.dataframe(pd.DataFrame([{"Change": r["name"], "Payout at €20M exit": f"€{r['payout_deltas'][20e6]:+,.0f}",
                                        "Your ownership": f"{r['ownership_delta_pts']:+.2f} pts"} for r in sens]),
                         hide_index=True, width="stretch")


# ---------------------------------------------------------------- step 6: report
def report_summary():
    """One screen on top of the report. Plain elements: a bordered container here kept stale children in AppTest."""
    m, holder = ss.log.get("maths") or {}, ss.log["guesses"]["holder"]
    st.subheader(f"Summary for {md_escape(holder)}")
    c = st.columns(3)
    c[0].metric("Dilution", "not computed" if m.get("dilution_pts") is None else f"{m['dilution_pts']:.1f} pts")
    c[1].metric("Payout at a €20M exit", eur(m.get("payout_20m")))
    c[2].metric("Runway", "not computed" if m.get("runway_months") is None else f"{m['runway_months']:.1f} months")
    differing = [c.clause for c in ss.clauses or [] if c.differs]
    costed = {k: ss.clause_cost20[k] for k in differing if ss.clause_cost20.get(k) is not None}
    total = sum(costed.values())
    lines = [f"Deck vs model conflicts: **{len(ss.conflicts or [])}**.",
             f"Clauses that differ from the public standard: **{len(differing)}**."]
    if costed:
        amt = ("the same" if abs(total) < 0.5 else f"€{abs(total):,.0f} {'more' if total > 0 else 'less'}")
        lines.append(f"With the standard terms instead, {md_escape(holder)} would receive **{amt}** at a €20M exit "
                     f"(sum over {len(costed)} costed clause{'s' if len(costed) != 1 else ''}).")
    if missing := [k for k in differing if k not in costed]:
        lines.append(f"Not costed in this total: {md_escape(', '.join(missing))}.")
    if ss.log["guesses"].get("example_values"):
        lines.append(f"_{EXAMPLE_NOTE}_")
    st.markdown("  \n".join(lines))


def downloads():
    md = S.negotiate_markdown(ss.log)
    full = {**ss.log, "ai_calls": [asdict(c) for c in ss.calls], "notices": ss.notices,
            "disclaimer": FOOTER, "exported_at": S.now_iso()}
    st.markdown("**Take it with you.** The negotiate list is for your reply to the investor and your lawyer; "
                f"the decision log keeps all {len(ss.log['decisions'])} decisions, your locked guesses, the "
                "confirmed terms and the maths. Nothing is kept here after you close the tab.")
    a, b = st.columns(2)
    a.download_button("Download negotiate list (Markdown)", md, "round-check-negotiate-list.md", "text/markdown",
                      width="stretch")
    b.download_button("Download decision log (JSON)", S.to_json(full), "round-check-decision-log.json",
                      "application/json", width="stretch")
    return md


def step_report():
    st.header("Report")
    report_summary()
    md = downloads()
    step_whatif()
    st.subheader("Your guesses vs the maths")
    m = ss.log.get("maths") or {}
    rows = S.guess_gaps(ss.log["guesses"], m)

    def fmt(x, unit):
        return "not computed" if x is None else eur(x) if unit == "EUR" else f"{x:,.1f} {unit}"
    st.dataframe(pd.DataFrame([{"Metric": r["metric"], "Your guess": fmt(r["guess"], r["unit"]),
                                "Maths": fmt(r["maths"], r["unit"])
                                + ("" if r["gap_rel"] is None else f" ({abs(r['gap_rel']):.0%} off)")}
                               for r in rows]),
                 hide_index=True, width="stretch")
    drivers = [g for g in ss.log.get("guess_gaps") or [] if g.get("main_driver")]
    if drivers:
        st.caption("Main driver of each gap: " + "; ".join(
            f"{dict(dilution_pts='dilution', payout_20m='payout at €20M', runway_months='runway')[g['metric']]}: "
            f"{g['main_driver']}" for g in drivers) + ".")

    st.subheader("Your decisions")
    rows = S.decisions_table(ss.log)
    if rows:  # item, choice and reason first so they stay on screen on a phone
        st.dataframe(pd.DataFrame(rows)[["Item", "Your choice", "Reason", "Type", "At (UTC)"]], hide_index=True,
                     width="stretch")
    else:
        st.caption("No conflicts or differing clauses needed a decision.")

    with st.expander("Preview the negotiate list"):
        st.markdown(re.sub(r"^(#{1,2}) ", lambda h: "#" * (len(h[1]) + 3) + " ", md, flags=re.M))

    calls = ss.calls

    st.subheader("AI calls")
    if calls:
        st.dataframe(pd.DataFrame([{"Provider": c.provider, "Model": c.model, "Purpose": c.purpose,
                                    "Prompt tokens": c.prompt_tokens, "Completion tokens": c.completion_tokens,
                                    "OK": c.ok, "Error": c.error[:80]} for c in calls]),
                     hide_index=True, width="stretch")
    else:
        st.caption("No AI calls were made in this session: values were read by pattern matching.")


# ---------------------------------------------------------------- shell
def gate(step: int) -> str | None:
    """Why Next is blocked, or None."""
    return {
        0: None if ss.docs else "Load the sample or read your files first.",
        1: None if ss.log.get("guesses") else "Lock your guesses first.",
        2: None if ss.confirmed else "Confirm every term first.",
        3: None if ss.result else "The maths has to run first.",
        4: None if ss.conflicts is not None and len(S.decided(ss.log, "conflict")) >= len(ss.conflicts)
        else "Decide every conflict first.",
        5: None if ss.clauses is not None
        and len(S.decided(ss.log, "clause")) >= sum(c.differs for c in ss.clauses)
        and (S.acknowledged(ss.log) or all(c.differs for c in ss.clauses))
        else "Decide every differing clause and tick the matching-clauses card first.",
    }.get(step)


def sidebar():
    with st.sidebar:
        st.markdown("### Round Check")
        st.caption("Files are processed in memory for this session only and are not stored.")
        st.toggle("No-LLM mode (no AI)", key="no_llm",
                  help="Reads documents with pattern matching only. No text is sent to any AI model.")
        local = not ss.get("no_llm") and ollama_running()
        if not local and ss.get("local_only"):
            ss.local_only = False
        st.toggle("Local only (Ollama)", key="local_only", disabled=not local,
                  help="Uses a model running on this computer through Ollama. "
                       + ("" if ollama_running() else "Ollama is not running here, so this is off."))
        st.caption(reading_mode())
        with st.expander("Free AI keys (optional)"):
            st.caption("Kept in this browser session's memory only; never saved or logged."
                       + (" Switch off No-LLM mode to use a key." if ss.get("no_llm") else ""))
            for p, label in (("groq", "Groq API key"), ("gemini", "Gemini API key"), ("openrouter", "OpenRouter API key")):
                st.text_input(label, type="password", key=f"key_{p}", disabled=bool(ss.get("no_llm") or ss.get("local_only")))
        calls = ss.get("calls") or []
        used = sorted({c.provider for c in calls if c.ok}) or ["none"]
        st.caption(f"This session: {len(calls)} AI call{'s' if len(calls) != 1 else ''} · "
                   f"{sum(c.prompt_tokens + c.completion_tokens for c in calls):,} tokens · "
                   f"provider: {', '.join(used)} · €0")
        st.divider()
        if st.button("Start over"):
            reset_all()
            st.rerun()
        st.caption(FOOTER)


def main():
    st.html(CSS)
    init()
    sidebar()
    step = ss.step
    st.title("Round Check")
    # one progress indicator: step number, the step names (current one bold) and the bar
    st.progress((step + 1) / len(STEPS), text=f"**Step {step + 1} of {len(STEPS)}: {STEPS[step].lower()}** · "
                + " › ".join(f"**{s}**" if i == step else s for i, s in enumerate(STEPS)))
    for n in ss.notices:
        st.warning(n)
    try:
        [step_files, step_guesses, step_terms, step_reveal, step_conflicts, step_clauses, step_report][step]()
    except Friendly as e:
        st.error(str(e))
    except ValueError as e:
        st.error(f"{e}\n\nCheck the confirmed terms and your files, then try again.")
    except Exception as e:  # never show a traceback to the founder; the server log keeps it
        logging.exception("Round Check step %s failed", step)
        st.error(f"Something went wrong on this step ({type(e).__name__}). Your guesses and decisions are kept. "
                 "Try again, switch on No-LLM mode in the sidebar, or start over with the sample.")
    st.divider()
    back, _, nxt = st.columns([1, 2, 1])
    if step > 0 and back.button("Back", width="stretch"):
        ss.step -= 1
        st.rerun()
    if step < len(STEPS) - 1:
        why = gate(step)
        if nxt.button(f"Next: {STEPS[step + 1].lower()}", type="primary", disabled=bool(why), width="stretch"):
            ss.step += 1
            st.rerun()
        if why:
            st.caption(why)
    st.caption(FOOTER)


main()
