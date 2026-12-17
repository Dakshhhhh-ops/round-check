import csv
import json
from pathlib import Path

import pdfplumber
from openpyxl import load_workbook

SAMPLE = Path(__file__).parent.parent / "sample"
GOLD = json.loads((SAMPLE / "gold.json").read_text(encoding="utf-8"))


def pages(name):
    with pdfplumber.open(SAMPLE / name) as pdf:
        return [p.extract_text() or "" for p in pdf.pages]


def test_pdfs_have_text_and_every_gold_quote_is_verbatim():
    deck = pages("deck.pdf")
    assert len(deck) == 8
    for c in GOLD["claims"]:
        assert c["quote"] in deck[c["page"] - 1]
    for name, kind in (("term_sheet.pdf", "term_sheet"), ("safe.pdf", "safe")):
        text = pages(name)
        for t in GOLD["terms"][kind]:
            assert t["quote"] in text[t["page"] - 1], t["quote"]
    assert 2 <= len(pages("term_sheet.pdf")) <= 3


def test_model_reads_with_data_only():
    ws = load_workbook(SAMPLE / "model.xlsx", data_only=True)["Summary"]
    for f in GOLD["facts"]:
        cell = ws[f["cell"].split("!")[1]]
        assert cell.value == f["value"]
        assert ws.cell(row=cell.row, column=1).value == f["label"]
    monthly = load_workbook(SAMPLE / "model.xlsx", data_only=True)["Monthly"]
    assert monthly.max_row == 13 and monthly["D13"].value == 100_000


def test_cap_table_and_gold_maths():
    rows = list(csv.DictReader(open(SAMPLE / "cap_table.csv", encoding="utf-8")))
    assert [r["holder"] for r in rows] == ["Founder A", "Founder B", "ESOP", "Angel 1"]
    m = GOLD["maths"]
    assert m["runway"]["with_round_months"] == (1_100_000 + 2_000_000) / 100_000
    assert m["waterfall"]["investor_payouts"]["20000000"] == 6_000_000  # 3x cap binds
    p = m["priced_round"]
    assert abs(p["investor_shares"] / p["total_post_shares"] - 0.20) < 1e-6
    assert abs((p["new_pool_shares"] + 1_000_000) / p["total_post_shares"] - 0.12) < 1e-6


def test_generator_runs(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_sample", SAMPLE / "make_sample.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "OUT", tmp_path)
    mod.main()
    assert json.loads((tmp_path / "gold.json").read_text(encoding="utf-8")) == GOLD


def test_maths_engine_matches_gold_on_sample():
    # the app's call order: convert the SAFE first, then the priced round
    from roundcheck import maths
    from roundcheck.types import Holder
    g = json.loads((SAMPLE / "gold.json").read_text(encoding="utf-8"))["maths"]
    cap = [Holder("Founder A", "common", 4.5e6), Holder("Founder B", "common", 4.5e6), Holder("ESOP", "pool", 1e6)]
    safe = maths.convert_post_money_safe(cap, 250_000, 6e6, 0.2, None, investor_name="Angel 1")
    r = maths.priced_round(safe.post, 8e6, 2e6, 0.12, 1.0, True, 3.0)
    assert abs(r.ownership_after["Founder A"] - g["priced_round"]["founder_a_after_round"]) < 1e-6
    for exit_value, expected in g["waterfall"]["investor_payouts"].items():
        assert abs(maths.waterfall(r.post, float(exit_value))["Investor 1"] - expected) < 1.0, exit_value


def _script(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent.parent / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_sample_read_in_parallel_equals_one_by_one():
    """extract_many (2 workers) must give the same terms and claims as reading each document alone."""
    from roundcheck.extract import extract_claims, extract_many, extract_terms
    ts, safe, deck = pages("term_sheet.pdf"), pages("safe.pdf"), pages("deck.pdf")
    got = extract_many({"ts": ("terms", ts), "safe": ("terms", safe), "deck": ("claims", deck)}, use_llm=False)
    assert got["ts"] == extract_terms(ts, use_llm=False) and got["safe"] == extract_terms(safe, use_llm=False)
    assert got["deck"] == extract_claims(deck, use_llm=False)


def test_eval_scripts_accept_set_4_and_workers():
    h = _script("eval_heldout")
    assert h.parse_args(["--set", "4", "--hosted", "--label", "x"]).set == "4"
    assert _script("eval_sample").parse_args(["--workers", "1"]).workers == 1


def test_heldout4_gold_is_verbatim_in_what_the_app_reads():
    from roundcheck.extract import norm
    from roundcheck.parse import docx_pages, pdf_pages
    ev = Path(__file__).resolve().parent.parent / "eval"
    gold = json.loads((ev / "heldout4_gold.json").read_text(encoding="utf-8"))
    assert any(d["file"].endswith(".docx") for d in gold.values())
    for d in gold.values():
        text = norm(" ".join((docx_pages if d["file"].endswith(".docx") else pdf_pages)(ev / d["file"])))
        items = d["gold"].values() if d["kind"] == "terms" else [g[1:] for g in d["gold"]]
        assert all(norm(e) in text for _, e in items)
