"""Round Check: a guided check of a term sheet / SAFE, a financial model and a deck. Run: streamlit run app.py"""
from __future__ import annotations

import importlib
import io
import re
from dataclasses import asdict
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
BOOL_KEYS = {"participating", "pro_rata", "mfn"}
INT_KEYS = {"board_seats_investor", "founder_vesting_months"}
PCT_KEYS = {"discount", "option_pool_post_pct"}
MULT_KEYS = {"liq_pref_multiple", "participation_cap_multiple"}
METRIC_LABELS = {"cash": "Cash", "monthly_burn": "Monthly burn", "arr": "ARR", "mrr": "MRR",
                 "runway_months": "Runway", "headcount": "Headcount", "raise_amount": "Raise amount"}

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


def md_escape(text: str) -> str:
    return re.sub(r"([\\`*_{}\[\]<>()#+\-.!|$~])", r"\\\1", text or "")


def blockquote(text: str) -> str:
    return "\n".join("> " + md_escape(line) for line in (text or "").splitlines() or [""])


def note(msg: str):
    if msg not in ss.notices:
        ss.notices.append(msg)


def init():
    defaults = {"step": 0, "log": S.new_log(), "docs": None, "terms": None, "confirmed": None, "result": None,
                "conflicts": None, "clauses": None, "notices": [], "safe_caps": {}}
    for k, v in defaults.items():
        ss.setdefault(k, v)


def reset_all():
    for k in ["step", "log", "docs", "terms", "confirmed", "result", "conflicts", "clauses", "notices", "safe_caps", "unchecked"]:
        ss.pop(k, None)
    init()


def llm_kwargs() -> dict:
    keys = {p: ss.get(f"key_{p}") for p in ("groq", "gemini", "openrouter")}
    return {"api_keys": {k: v.strip() for k, v in keys.items() if v and v.strip()}, "local_only": bool(ss.get("local_only"))}


def run_extract(fn, pages: list[str], what: str):
    """Call an extract.* function; when AI was asked for but did not answer, say so and keep the regex result."""
    use_llm = not ss.get("no_llm")
    calls = getattr(mod("llm"), "CALL_LOG", []) if use_llm else []
    n0 = len(calls)
    try:
        out = fn(pages, use_llm=use_llm, **(llm_kwargs() if use_llm else {}))
    except Exception as e:  # LLM path broke in an unexpected way: retry without it
        if not use_llm:
            raise
        note(f"AI reading of the {what} failed ({type(e).__name__}); Round Check switched to regex mode. "
             "Check each value against its quote.")
        return fn(pages, use_llm=False)
    if use_llm and not any(c.ok for c in calls[n0:]):
        why = "no AI provider is set up" if len(calls) == n0 else (calls[-1].error or "provider error")[:120]
        note(f"AI reading of the {what} was not available ({why}), so Round Check used regex matching only. "
             "Check each value against its quote. Add a free key in the sidebar to use AI.")
    return out


# ---------------------------------------------------------------- step 0: files
def read_docs(files: dict, source: str):
    """files: kind -> (filename, bytes). Parses in memory; bytes are not kept."""
    parse = mod("parse")
    docs = {"source": source, "files": {k: v[0] for k, v in files.items() if v}}

    def step(kind, fn):
        name = files[kind][0]
        try:
            return fn(io.BytesIO(files[kind][1]))
        except (ValueError, KeyError) as e:
            raise Friendly(f"Could not read {name}: {e}") from None
        except Exception as e:
            raise Friendly(f"Could not read {name} ({type(e).__name__}). Check it is a valid, unprotected "
                           f"{Path(name).suffix.upper().lstrip('.')} file and try again.") from None

    tname = files["term"][0].lower()
    docs["term_pages"] = step("term", parse.docx_pages if tname.endswith(".docx") else parse.pdf_pages)
    docs["facts"] = step("model", parse.read_model)
    docs["deck_pages"] = step("deck", parse.pdf_pages) if files.get("deck") else []
    docs["cap"], docs["safe_terms"] = step(
        "cap", lambda b: S.parse_cap_table(b.read().decode("utf-8-sig", errors="replace")))
    if not any(h.cls == "common" for h in docs["cap"]):
        raise Friendly("The cap table needs at least one holder with cls 'common' (for example Founder A).")
    if not docs["facts"]:
        note("No cash, burn or other metrics were found in the model by label search. "
             "You can type cash and burn on the Reveal step.")
    ss.docs = docs
    ss.log = {**ss.log, "files": docs["files"], "cap_table": [asdict(h) for h in docs["cap"]]}


def step_files():
    st.header("Start")
    if ss.docs:
        d = ss.docs
        st.success(f"Files read ({d['source']}).")
        st.markdown("\n".join(f"- **{k.title()}**: {md_escape(v)}" for k, v in d["files"].items()))
        st.caption(f"Term sheet: {len(d['term_pages'])} page(s) · Model: {len(d['facts'])} metric(s) found · "
                   f"Deck: {len(d['deck_pages'])} page(s) · Cap table: {len(d['cap'])} holder(s)")
        if st.button("Use different files (starts over)"):
            reset_all()
            st.rerun()
        return
    st.write("Round Check reads your round documents, then asks you to guess the key numbers before it shows "
             "the maths. You check every value it reads and make every decision yourself.")
    mode = st.radio("How do you want to start?",
                    ["Try the sample company (Nordlys Robotics, synthetic)", "Upload my own files"])
    if mode.startswith("Try"):
        st.caption("Nordlys Robotics SAS is made up: a term sheet, a financial model, a pitch deck and a cap table.")
        if st.button("Load the sample company", type="primary"):
            names = {"term": "term_sheet.pdf", "model": "model.xlsx", "deck": "deck.pdf", "cap": "cap_table.csv"}
            missing = [n for n in names.values() if not (SAMPLE / n).exists()]
            if missing:
                raise Friendly(f"Sample files are missing ({', '.join(missing)}). "
                               "Run `python sample/make_sample.py` once, then try again.")
            read_docs({k: (n, (SAMPLE / n).read_bytes()) for k, n in names.items()}, "sample company")
            st.rerun()
        return
    term = st.file_uploader("Term sheet or SAFE (PDF or DOCX)", type=["pdf", "docx"])
    model = st.file_uploader("Financial model (XLSX)", type=["xlsx"])
    deck = st.file_uploader("Pitch deck (PDF, optional)", type=["pdf"])
    cap = st.file_uploader("Cap table (CSV with columns name, cls, shares, invested)", type=["csv"],
                           help="cls is one of common, pool, preferred, safe. Use labels like "
                                "'Founder A' or 'Angel 1', not real names.")
    st.caption("Use labels like \"Founder A\", not real names. Text PDFs only: scanned PDFs cannot be read.")
    ready = bool(term and model and cap)
    if st.button("Read my files", type="primary", disabled=not ready):
        files = {k: (f.name, f.getvalue()) if f else None
                 for k, f in {"term": term, "model": model, "deck": deck, "cap": cap}.items()}
        read_docs(files, "your files")
        st.rerun()
    if not ready:
        st.caption("Term sheet, model and cap table are needed; the deck is optional.")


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
        return
    st.write("Before Round Check reads the documents, write down what you expect. "
             "Comparing your guess with the maths shows where your intuition and the terms differ.")
    cap = ss.docs["cap"]
    commons = [h.name for h in cap if h.cls == "common"]
    holder = st.selectbox("Which cap-table holder are you?", commons,
                          index=commons.index("Founder A") if "Founder A" in commons else 0)
    total = sum(h.shares for h in cap)
    own = sum(h.shares for h in cap if h.name == holder) / total * 100 if total else 0
    st.info(f"From your cap table: {holder} owns {own:.2f} % of the company today (fully diluted).")
    with st.form("guesses"):
        dil = st.number_input("Dilution: how many percentage points of ownership will you lose in this round?",
                              min_value=0.0, max_value=100.0, value=None, step=0.5, format="%.1f",
                              help=f"Example: going from {own:.0f} % to {max(own - 8, 0):.0f} % is 8 points.")
        pay = st.number_input("Payout to you if the company is sold for €20M after this round (EUR)",
                              min_value=0.0, value=None, step=100_000.0, format="%.0f")
        run = st.number_input("Runway after the round, in months (cash plus new money, at today's burn)",
                              min_value=0.0, value=None, step=1.0, format="%.1f")
        st.caption("Once locked, these guesses cannot be edited. Rough is fine.")
        if st.form_submit_button("Lock my guesses", type="primary"):
            if None in (dil, pay, run):
                st.error("Fill in all three guesses before locking.")
            else:
                ss.log = {**ss.log, "guesses": S.lock_guesses(holder, dil, pay, run)}
                st.rerun()


# ---------------------------------------------------------------- step 2: terms
def _num(v):
    if isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def term_input(t: Term):
    k, v, label, key = t.key, t.value, TERM_LABELS.get(t.key, t.key), f"t_{t.key}"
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
    return st.number_input(label, min_value=0.0, step=10_000.0, format="%.0f", value=n, key=key)


def _same(a, b) -> bool:
    na, nb = _num(a), _num(b)
    if na is not None and nb is not None:
        return abs(na - nb) < 1e-9
    return a == b


def step_terms():
    st.header("Confirm terms")
    if ss.confirmed:
        st.success("Terms confirmed. These values are used for all the maths.")
        st.dataframe(pd.DataFrame([{"Term": TERM_LABELS.get(t.key, t.key),
                                    "Value": "not in this document" if t.value is None else str(t.value),
                                    "Status": t.status, "Page": t.page} for t in ss.confirmed]),
                     hide_index=True, width="stretch")
        if st.button("Re-open terms (clears the maths and later decisions)"):
            ss.confirmed, ss.result, ss.conflicts, ss.clauses = None, None, None, None
            ss.log = {**ss.log, "terms": [], "maths": None, "decisions": []}
            st.rerun()
        return
    if ss.terms is None:
        with st.spinner("Reading the term sheet. AI reading can take a minute or more; No-LLM mode in the sidebar is instant."):
            found = {t.key: t for t in run_extract(mod("extract").extract_terms, ss.docs["term_pages"], "term sheet")}
        ss.terms = [found.get(k) or Term(k, None, status="not_found", source="regex") for k in TERM_KEYS]
        st.rerun()
    st.write("Each value below was read from your document. Compare it with the quote, fix it if needed, and tick "
             "the box. Values marked *not found* need a value or \"not in this document\".")
    values, done = {}, 0
    for t in ss.terms:
        with st.container(border=True):
            found = t.status != "not_found" and t.quote
            badge = (f":green-badge[found · page {t.page}]" if found else ":orange-badge[not found]")
            st.markdown(f"**{TERM_LABELS.get(t.key, t.key)}** {badge}")
            if found:
                st.markdown(blockquote(t.quote))
                st.caption(f"Page {t.page} · read by {t.source}")
            val = term_input(t)
            absent = (not found) and st.checkbox("Not in this document", key=f"nd_{t.key}")
            ok = st.checkbox("I checked this value", key=f"rv_{t.key}")
            if ok and val is None and not absent:
                st.caption(":orange[Type a value or tick \"Not in this document\".]")
            values[t.key] = (val, absent)
            done += ok and (val is not None or absent)
    st.progress(done / len(ss.terms), text=f"{done} of {len(ss.terms)} terms reviewed")
    if st.button("Confirm all reviewed terms", type="primary", disabled=done < len(ss.terms)):
        out = []
        for t in ss.terms:
            val, absent = values[t.key]
            if absent:
                out.append(Term(t.key, None, t.quote, t.page, "not_found", "founder"))
            elif _same(val, t.value):
                out.append(Term(t.key, val, t.quote, t.page, "confirmed", t.source))
            else:
                out.append(Term(t.key, val, t.quote, t.page, "edited", "founder"))
        ss.confirmed = out
        ss.log = {**ss.log, "terms": [{**asdict(t), "confirmed_at": S.now_iso()} for t in out]}
        st.rerun()
    if done < len(ss.terms):
        st.caption("The confirm button unlocks when every card is ticked. There is no approve-all.")


# ---------------------------------------------------------------- step 3: reveal
def compute() -> dict:
    maths = mod("maths")
    t = {x.key: x.value for x in ss.confirmed}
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

    if inst.startswith("safe"):
        need("investment_amount", "valuation_cap")
        if inst == "safe_pre":
            assumptions.append("Pre-money SAFE calculated with post-money SAFE maths, so ownership is approximate.")
        res = maths.convert_post_money_safe(cap, amount, float(t["valuation_cap"]), _num(t.get("discount")) or 0.0)
    else:
        need("investment_amount", "pre_money_valuation")
        pre = float(t["pre_money_valuation"])
        pool = _num(t.get("option_pool_post_pct"))
        liq = _num(t.get("liq_pref_multiple"))
        pending = [h for h in cap if h.cls == "safe" and h.shares <= 0]  # SAFEs not yet converted to shares
        safe_terms = {}
        for h in pending:
            known = ss.docs.get("safe_terms", {}).get(h.name, {})
            scap = known.get("valuation_cap") or ss.safe_caps.get(h.name) or _num(t.get("valuation_cap"))
            if not scap:
                raise Friendly(f"{h.name} holds a SAFE with no shares yet. Enter its valuation cap above "
                               "so it can be converted before the round.")
            safe_terms[h.name] = (scap, known.get("discount") or 0.0)

        def run(round_price):
            c = cap
            for h in pending:
                scap, disc = safe_terms[h.name]
                c = maths.convert_post_money_safe([x for x in c if x is not h], h.invested, scap, disc,
                                                  round_price if disc else None, investor_name=h.name).post
            return maths.priced_round(c, pre, amount, pool or 0.0, 1.0 if liq is None else liq,
                                      bool(t.get("participating")), _num(t.get("participation_cap_multiple")))

        res = run(None)
        if any(d for _, d in safe_terms.values()):
            # shortcut: one re-run with the round price from the cap-only pass; exact when the cap applies
            res = run(res.price_per_share)
        for name, (scap, disc) in safe_terms.items():
            inv = next(h.invested for h in pending if h.name == name)
            assumptions.append(f"{name}'s SAFE (€{inv:,.0f}) converts before the round at the lower of the "
                               f"€{scap:,.0f} cap price" + (f" and the round price less {disc:.0%}" if disc else "")
                               + ".")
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
            "payout_20m": maths.waterfall(res.post, 20e6).get(holder, 0.0)}


def show_gap(col, label, guess, actual, fmt):
    with col.container(border=True):
        st.markdown(f"**{label}**")
        st.markdown(f"Your guess: {fmt(guess)}")
        st.markdown(f"#### Maths: {fmt(actual) if actual is not None else 'not computed'}")
        if actual is None:
            return
        gap, rel = guess - actual, (guess - actual) / abs(actual) if actual else 0
        text = f"Gap {'+' if gap >= 0 else '-'}{fmt(abs(gap))}" + (f" ({abs(rel):.0%} off)" if actual else "")
        st.markdown(f":orange-background[{text}]" if abs(rel) > 0.2 else f":gray[{text}]")


def step_reveal():
    st.header("Reveal: your guesses vs the maths")
    no_cap = not any(x.key == "valuation_cap" and x.value for x in ss.confirmed)
    for h in [h for h in ss.docs["cap"] if h.cls == "safe" and h.shares <= 0 and no_cap
              and h.name not in ss.docs.get("safe_terms", {})]:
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

    cols = st.columns(3)
    show_gap(cols[0], "Dilution", g["dilution_pts"], r["dilution_pts"], lambda x: f"{x:.1f} pts")
    show_gap(cols[1], "Payout at €20M exit", g["payout_20m"], r["payout_20m"], eur)
    show_gap(cols[2], "Runway after round", g["runway_months"], runway, lambda x: f"{x:.1f} months")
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
    st.dataframe(wide.reset_index(), hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="euro") for c in wide.columns})
    order = [f"€{e / 1e6:g}M" for e in EXITS]
    chart = alt.Chart(df[df["Payout (EUR)"] > 0]).mark_bar().encode(
        x=alt.X("Exit:N", sort=order, title="Exit value"),
        y=alt.Y("Payout (EUR):Q", stack="zero", title="Payout (EUR)"),
        color=alt.Color("Holder:N", scale=alt.Scale(scheme="tableau10")),
        tooltip=["Exit", "Holder", alt.Tooltip("Payout (EUR):Q", format=",.0f")],
    ).properties(height=320, title="Payout per holder after liquidation preferences")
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
        "notes": res.notes}}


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
        st.markdown(f"**{METRIC_LABELS.get(c.metric, c.metric)}** :{sev}-badge[{c.severity}]")
        a, b = st.columns(2)
        with a:
            st.markdown("**Deck**" + (f" · page {c.deck_page}" if c.deck_page else ""))
            st.markdown(blockquote(c.deck_quote or "(no quote)"))
            st.caption(f"Value: {c.deck_value:,.2f}" if c.deck_value is not None else "Value: none")
        with b:
            st.markdown(f"**Model** · {md_escape(c.model_cell) or 'computed'}")
            st.markdown(f"Value: {c.model_value:,.2f}" if c.model_value is not None else "Value: none")
            st.caption(md_escape(c.explanation))

    decision_cards("conflict", ss.conflicts, lambda c: METRIC_LABELS.get(c.metric, c.metric), render,
                   lambda c: {"deck_quote": c.deck_quote, "deck_page": c.deck_page, "model_cell": c.model_cell,
                              "deck_value": c.deck_value, "model_value": c.model_value})


def step_clauses():
    st.header("Clauses vs public standards")
    if ss.clauses is None:
        ss.clauses = mod("clauses").compare(ss.confirmed)
    if not ss.clauses:
        st.info("No clauses to compare were found in the confirmed terms.")
        return
    st.write("Each card puts a clause from your document next to a public standard. Read both and record your call.")

    def render(c):
        st.markdown(f"**{md_escape(c.clause)}** " + (":orange-badge[differs from standard]" if c.differs
                                                     else ":green-badge[matches standard]"))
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

    decision_cards("clause", ss.clauses, lambda c: c.clause, render,
                   lambda c: {"quote": c.found_quote, "page": c.page, "what_changes": c.what_changes,
                              "standard_source": c.standard_source, "differs": c.differs})


# ---------------------------------------------------------------- step 6: report
def step_report():
    st.header("Report")
    st.subheader("Your guesses vs the maths")
    m = ss.log.get("maths") or {}
    rows = S.guess_gaps(ss.log["guesses"], m)
    st.dataframe(pd.DataFrame([{"Metric": r["metric"], "Unit": r["unit"], "Your guess": r["guess"],
                                "Maths": r["maths"], "Gap": r["gap"],
                                "Off by": None if r["gap_rel"] is None else f"{abs(r['gap_rel']):.0%}"}
                               for r in rows]),
                 hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="localized") for c in ("Your guess", "Maths", "Gap")})

    st.subheader("Negotiate list")
    md = S.negotiate_markdown(ss.log)
    with st.expander("Preview", expanded=True):
        st.markdown(md)
    st.download_button("Download negotiate list (Markdown)", md, "round-check-negotiate-list.md", "text/markdown")

    try:
        calls = list(mod("llm").CALL_LOG)
    except Friendly:
        calls = []
    full = {**ss.log, "ai_calls": [asdict(c) for c in calls], "notices": ss.notices,
            "disclaimer": FOOTER, "exported_at": S.now_iso()}
    st.subheader("Decision log")
    st.caption(f"{len(ss.log['decisions'])} decisions, your locked guesses, the confirmed terms and the maths.")
    st.download_button("Download decision log (JSON)", S.to_json(full), "round-check-decision-log.json",
                       "application/json")

    st.subheader("AI calls")
    if calls:
        st.dataframe(pd.DataFrame([{"Provider": c.provider, "Model": c.model, "Purpose": c.purpose,
                                    "Prompt tokens": c.prompt_tokens, "Completion tokens": c.completion_tokens,
                                    "OK": c.ok, "Error": c.error[:80]} for c in calls]),
                     hide_index=True, width="stretch")
    else:
        st.caption("No AI calls were made in this session: values were read by regex matching.")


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
        5: None if ss.clauses is not None and len(S.decided(ss.log, "clause")) >= len(ss.clauses)
        else "Decide every clause first.",
    }.get(step)


def sidebar():
    with st.sidebar:
        st.markdown("### Round Check")
        st.caption("Files are processed in memory for this session only and are not stored.")
        st.toggle("No-LLM mode (regex only)", key="no_llm",
                  help="Reads documents with pattern matching only. Nothing leaves this machine.")
        st.toggle("Local only (Ollama)", key="local_only", disabled=bool(ss.get("no_llm")),
                  help="Uses a model running on this computer through Ollama, if it is installed.")
        with st.expander("Free AI keys (optional)"):
            st.caption("Kept in this browser session's memory only; never saved or logged.")
            for p, label in (("groq", "Groq API key"), ("gemini", "Gemini API key"), ("openrouter", "OpenRouter API key")):
                st.text_input(label, type="password", key=f"key_{p}", disabled=bool(ss.get("no_llm") or ss.get("local_only")))
        st.divider()
        if st.button("Start over"):
            reset_all()
            st.rerun()
        st.caption(FOOTER)


def main():
    init()
    sidebar()
    step = ss.step
    st.title("Round Check")
    st.progress(step / (len(STEPS) - 1),
                text=" › ".join(f"**{s}**" if i == step else s for i, s in enumerate(STEPS)))
    for n in ss.notices:
        st.warning(n)
    try:
        [step_files, step_guesses, step_terms, step_reveal, step_conflicts, step_clauses, step_report][step]()
    except Friendly as e:
        st.error(str(e))
    except ValueError as e:
        st.error(f"{e}\n\nCheck the confirmed terms and your files, then try again.")
    except Exception as e:  # never show a traceback to the founder
        st.error(f"Something went wrong on this step ({type(e).__name__}). Your guesses and decisions are kept. "
                 "Try again, switch on No-LLM mode in the sidebar, or start over with the sample.")
    st.divider()
    back, _, nxt = st.columns([1, 2, 1])
    if step > 0 and back.button("Back", width="stretch"):
        ss.step -= 1
        st.rerun()
    if step < len(STEPS) - 1:
        why = gate(step)
        if nxt.button("Next", type="primary", disabled=bool(why), width="stretch"):
            ss.step += 1
            st.rerun()
        if why:
            st.caption(why)
    st.caption(FOOTER)


main()
