from dataclasses import asdict
from datetime import date, datetime

import openpyxl
import pytest

from roundcheck.parse import docx_pages, pdf_pages, read_model, to_number
from roundcheck.types import Fact


@pytest.mark.parametrize("text,expected", [
    ("€2,000,000", 2_000_000), ("2M", 2_000_000), ("2 million", 2_000_000), ("20%", 0.2),
    ("450k€", 450_000), ("1.2M", 1_200_000), ("$10,000,000.", 10_000_000), ("2.000.000 €", 2_000_000),
    ("1 200 000 EUR", 1_200_000), ("2,5 M€", 2_500_000), ("18 months", 18), ("no number", None),
    ("1 500 000 €", 1_500_000), ("1,5 M€", 1_500_000), ("250 k€", 250_000), ("20 %", 0.2),
    ("1\u00a0500\u00a0000 €", 1_500_000), ("€4.2B", 4.2e9), ("1,2 Md€", 1.2e9), ("18 mois", 18),
])
def test_to_number(text, expected):
    assert to_number(text) == pytest.approx(expected) if expected is not None else to_number(text) is None


def test_read_model(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws.append(["Metric", "Jan", "Feb", "Mar"])
    ws.append(["Cash at bank", 1_300_000, 1_200_000, 1_100_000])   # time series -> rightmost (Mar)
    ws.append(["Net burn (k€)", -100, -100, -100])                  # label unit + sign
    ws.append(["Headcount (FTE)", 12])
    ws.append(["ARR", "1.2M"])                                      # unit in value
    ws.append(["A long note that mentions cash but is not a label at all, so it is ignored", 5])
    other = wb.create_sheet("Funding")
    other["B3"] = "Round size"
    other["D3"] = 2_000_000
    path = tmp_path / "m.xlsx"
    wb.save(path)

    facts = {f.metric: f for f in read_model(path)}
    assert facts["cash"].value == 1_100_000 and facts["cash"].cell == "Summary!D2"
    assert facts["monthly_burn"].value == 100_000 and facts["monthly_burn"].cell == "Summary!D3"
    assert facts["headcount"].value == 12 and facts["headcount"].unit == "people"
    assert facts["arr"].value == 1_200_000
    assert facts["raise_amount"].cell == "Funding!D3"


def test_docx_pages(tmp_path):
    import docx
    d = docx.Document()
    d.add_paragraph("Pre-money valuation of €8,000,000.")
    d.save(tmp_path / "t.docx")
    assert docx_pages(tmp_path / "t.docx") == ["Pre-money valuation of €8,000,000."]


def test_pdf_without_text_raises(tmp_path):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()  # blank page = no text layer, like a scan
    pdf.output(str(tmp_path / "blank.pdf"))
    with pytest.raises(ValueError, match="no text layer"):
        pdf_pages(tmp_path / "blank.pdf")


def test_pdf_hidden_text_dropped(tmp_path):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(0, 10, "Visible cap 8,000,000.")
    pdf.ln()
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 10, "White cap 1,000.")
    pdf.ln()
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", size=1)
    pdf.cell(0, 10, "Tiny cap 2,000.")
    pdf.output(str(tmp_path / "h.pdf"))
    text = pdf_pages(tmp_path / "h.pdf")[0]
    assert "Visible cap" in text and "White" not in text and "Tiny" not in text


TODAY = date(2026, 12, 18)


def model(tmp_path, *rows, more=None, fmt=None):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Summary"
    for row in rows:
        ws.append(row)
    for name, extra in (more or {}).items():
        sheet = wb.create_sheet(name)
        for row in extra:
            sheet.append(row)
    if fmt:
        for row in ws.iter_rows(min_row=2, min_col=2):
            for c in row:
                c.number_format = fmt
    wb.save(tmp_path / "m.xlsx")
    return {f.metric: f for f in read_model(tmp_path / "m.xlsx", TODAY)}


def cells(f):
    return [c["cell"] for c in f.candidates]


def test_total_column_is_never_the_value_and_undated_months_are_asked(tmp_path):
    f = model(tmp_path, ["", "Jan", "Feb", "Mar", "Total"], ["Cash", 1.1e6, 1.0e6, 0.9e6, 3.0e6],
              ["Monthly burn", 1e5, 1e5, 1e5, 3e5])
    assert f["cash"].value == 0.9e6 and f["cash"].column == "Mar" and f["cash"].ambiguous
    assert cells(f["cash"]) == ["Summary!B2", "Summary!C2", "Summary!D2"]
    assert f["cash"].candidates[0] == {"value": 1.1e6, "cell": "Summary!B2", "label": "Cash", "column": "Jan",
                                       "sheet": "Summary", "currency": "unknown"}
    assert f["monthly_burn"].value == 1e5 and not f["monthly_burn"].ambiguous  # every month agrees
    assert Fact(**asdict(f["cash"])) == f["cash"]  # plain data: survives a save file


@pytest.mark.parametrize("last", ["FY2026", "Total 2026", "YTD", "Average", 2026, "2026"])
def test_year_end_columns_are_dropped_when_there_are_months(tmp_path, last):
    f = model(tmp_path, ["", datetime(2026, 10, 1), datetime(2026, 11, 30), last], ["Cash", 1.2e6, 1.1e6, 5e6])
    assert (f["cash"].value, f["cash"].column, f["cash"].ambiguous) == (1.1e6, "Nov 2026", False)  # both months are over


def test_two_sheets_that_disagree_are_asked_and_equal_ones_are_not(tmp_path):
    rows = [["", "Value"], ["Cash", 1.1e6]]
    f = model(tmp_path, *rows, more={"Bank": [["", "Value"], ["Cash balance", 0.8e6]]})
    assert f["cash"].value == 1.1e6 and cells(f["cash"]) == ["Summary!B2", "Bank!B2"]
    assert not model(tmp_path, *rows, more={"Bank": rows})["cash"].ambiguous


@pytest.mark.parametrize("head,column,asked", [
    (["Oct 2026", "Nov 2026", "Jan 2027"], "Nov 2026", True),        # runs past today, nothing marks the forecast
    (["Jan 2027", "Nov 2026", "Oct 2026"], "Nov 2026", True),        # newest first
    (["Nov 2026", "Oct 2026", "Sep 2026"], "Nov 2026", False),
    (["Oct 2026 Actual", "Nov 2026 Actual", "Jan 2027 Forecast"], "Nov 2026 Actual", False),
    (["Oct", "Nov", "Dec (forecast)"], "Nov", False),
    (["Forecast Jan", "Feb", "Mar"], "Mar", True),                   # the mark may cover the columns after it
    (["2025A", "2026E", "2027E"], "2025A", True),                    # a year's last month is not today
    (["Current", "Target", "Budget"], "Current", False),
    (["", "", ""], "", True),
])
def test_forecast_models(tmp_path, head, column, asked):
    f = model(tmp_path, ["", *head], ["Cash", 3e6, 2e6, 1e6])["cash"]
    assert (f.column, f.ambiguous) == (column, asked)


def test_actual_and_year_rows_above_the_months_are_read(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    for row in (["", "Actual", None, "Forecast"], ["", "Jan", "Feb", "Mar"], ["Cash", 3e6, 2e6, 1e6]):
        ws.append(row)
    ws.merge_cells("B1:C1")
    wb.save(tmp_path / "a.xlsx")
    f = read_model(tmp_path / "a.xlsx", TODAY)[0]
    assert (f.value, f.column, f.ambiguous) == (2e6, "Feb Actual", False)
    f = model(tmp_path, ["Cash plan", 2025, 2026, 2027], ["Cash", 3e6, 2e6, 1e6])["cash"]
    assert (f.cell, f.column, f.ambiguous) == ("Summary!C2", "2026", True)  # row 1 holds headers, not cash


@pytest.mark.parametrize("fmt,label,value,currency", [
    ("$#,##0", "Cash", 1e6, "USD"), ("[$$-409]#,##0", "Cash", 1e6, "USD"), ("[$€-407]#,##0", "Cash", 1e6, "EUR"),
    ("General", "Cash (USD)", 1e6, "USD"), ("General", "Cash (k€)", 1e3, "EUR"), ("General", "Cash", "£1,000,000", "GBP"),
    ("[$-409]#,##0", "Cash", 1e6, "unknown"), ("General", "Cash EUR/USD", 1e6, "unknown"),
])
def test_currency(tmp_path, fmt, label, value, currency):
    f = model(tmp_path, ["", "Value"], [label, value], fmt=fmt)["cash"]
    assert (f.value, f.currency, f.ambiguous) == (1e6, currency, False)


def test_single_values_never_ask_and_neighbours_are_not_mixed_in(tmp_path):
    f = model(tmp_path, ["Metric", "Value"], ["Cash", 1.1e6, "Burn", 1e5], ["Net cash flow", -1e5], ["Burn multiple", 1.4])
    assert f["cash"].value == 1.1e6 and f["monthly_burn"].value == 1e5  # two tables side by side
    assert not any(x.ambiguous for x in f.values())


@pytest.mark.parametrize("label, head, value, ask", [
    ("Annual burn", "Value", 70_000, False), ("Net burn p.a.", "", 70_000, False), ("Quarterly burn", "Value", 280_000, False),
    ("Burn", "Q3 2026", 280_000, True), ("Burn", "H1 2026", 140_000, True), ("Burn", "FY2026", 70_000, True),
    ("Monthly burn", "Q3 2026", 840_000, False), ("Burn", "Nov 2026", 840_000, False), ("Burn", "Value", 840_000, False),
    ("Burn", "Total", 840_000, True), ("Burn", "Average", 840_000, False),
])
def test_burn_is_always_per_month(tmp_path, label, head, value, ask):
    f = model(tmp_path, ["", head], [label, 840_000])["monthly_burn"]
    assert (f.value, f.ambiguous) == (value, ask)
    assert ("÷" in f.column) is (value != 840_000)


def test_equal_quarters_are_still_confirmed(tmp_path):
    f = model(tmp_path, ["", "Q1 2026", "Q2 2026", "Q3 2026"], ["Cash burn", 3e5, 3e5, 3e5])["monthly_burn"]
    assert f.value == 1e5 and f.ambiguous and f.column == "Q3 2026, 300,000 ÷ 3 months"


def test_pale_text_is_hidden_text(tmp_path):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", size=12)
    for grey, text in ((0, "Pre-money valuation: EUR 8,000,000"), (225, "Pre-money valuation: EUR 80,000,000"), (190, "pale note"),
                       (120, "readable grey footnote")):
        pdf.set_text_color(grey)
        pdf.cell(0, 10, text, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(255, 176, 0)
    pdf.cell(0, 10, "gold ARR 600k", new_x="LMARGIN", new_y="NEXT")
    pdf.set_fill_color(20, 30, 80)
    pdf.set_text_color(230, 230, 200)
    pdf.cell(0, 10, "pale on a dark band", fill=True)
    pdf.output(str(tmp_path / "p.pdf"))
    text = pdf_pages(tmp_path / "p.pdf")[0]
    assert "8,000,000" in text and "80,000,000" not in text and "pale note" not in text
    assert "readable grey footnote" in text and "pale on a dark band" in text and "gold ARR" in text


def test_hidden_text_in_word_is_dropped(tmp_path):
    import docx
    from docx.shared import Pt, RGBColor
    d = docx.Document()
    p = d.add_paragraph("Valuation: 8M")
    for text, change in ((" pale", lambda f: setattr(f.color, "rgb", RGBColor(225, 225, 225))), (" tiny", lambda f: setattr(f, "size", Pt(1))),
                         (" vanished", lambda f: setattr(f, "hidden", True)), (" blue", lambda f: setattr(f.color, "rgb", RGBColor(0, 0, 200)))):
        change(p.add_run(text).font)
    d.add_table(1, 1).cell(0, 0).paragraphs[0].add_run("80M").font.color.rgb = RGBColor(230, 230, 230)
    d.save(tmp_path / "d.docx")
    assert docx_pages(tmp_path / "d.docx")[0].split() == ["Valuation:", "8M", "blue"]
