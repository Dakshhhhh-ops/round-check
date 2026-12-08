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
