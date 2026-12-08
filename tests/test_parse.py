import openpyxl
import pytest

from roundcheck.parse import docx_pages, pdf_pages, read_model, to_number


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
