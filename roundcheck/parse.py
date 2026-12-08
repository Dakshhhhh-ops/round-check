"""Turn uploaded files into text pages (PDF, DOCX) and model facts (XLSX)."""
from __future__ import annotations

import re

from .types import Fact

# A number with optional thousand groups / decimals and an optional scale suffix.
NUM = (r"\d+(?:[,.   ]\d{3})*(?:[.,]\d+)?"
       r"(?:\s?(?:%|percent|thousand|millions?|billions?|milliards?|mds?|bn|mn|mm|b|m|k)(?![a-z]))?")
_NUM_RE = re.compile(r"(?P<n>\d+(?:[,.   ]\d{3})*(?:[.,]\d+)?)"
                     r"(?:\s?(?P<s>%|percent|thousand|millions?|billions?|milliards?|mds?|bn|mn|mm|b|m|k)(?![a-z]))?", re.I)
_SCALE = {"%": 0.01, "percent": 0.01, "k": 1e3, "thousand": 1e3, "m": 1e6, "mm": 1e6, "mn": 1e6,
          "million": 1e6, "millions": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9, "billions": 1e9,
          "md": 1e9, "mds": 1e9, "milliard": 1e9, "milliards": 1e9}


def to_number(text) -> float | None:
    """First number in text, scaled: '€2,000,000'->2e6, '2M'->2e6, '2 million'->2e6, '20%'->0.2, '450k€'->450000.

    French forms too: '1 500 000 €', '1,5 M€', '250 k€', '20 %', '1,2 Md€'.
    """
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        return float(text)
    m = _NUM_RE.search(str(text or ""))
    if not m:
        return None
    n = re.sub(r"[   ]", "", m.group("n"))
    if "," in n and "." in n:  # the last separator is the decimal mark
        n = n.replace(",", "") if n.rfind(".") > n.rfind(",") else n.replace(".", "").replace(",", ".")
    elif "," in n:
        n = n.replace(",", "") if re.fullmatch(r"\d{1,3}(,\d{3})+", n) else n.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3}){2,}", n):  # 2.000.000
        n = n.replace(".", "")
    return float(n) * _SCALE.get((m.group("s") or "").lower(), 1.0)


MIN_FONT_SIZE = 3  # points; smaller text is unreadable to a person, so it cannot back a quote


def _visible(obj) -> bool:
    """Drop chars a reader cannot see (tiny or white), so hidden text never passes the verbatim quote check."""
    if obj.get("object_type") != "char":
        return True
    if (obj.get("size") or 0) < MIN_FONT_SIZE:
        return False
    c = obj.get("non_stroking_color")
    c = tuple(c) if isinstance(c, (list, tuple)) else (c,) if isinstance(c, (int, float)) else None
    white = c is not None and ((len(c) in (1, 3) and all(v == 1 for v in c)) or (len(c) == 4 and all(v == 0 for v in c)))
    return not white


def pdf_pages(file) -> list[str]:
    """Visible text of each page (path or file-like). Raises ValueError for scanned / text-less PDFs."""
    import pdfplumber
    with pdfplumber.open(file) as pdf:
        pages = [p.filter(_visible).extract_text() or "" for p in pdf.pages]
    if not any(p.strip() for p in pages):
        raise ValueError("This PDF has no text layer (scanned image?). Upload a text PDF or a DOCX; OCR is not supported.")
    return pages


def docx_pages(file) -> list[str]:
    """Whole DOCX as one page: paragraphs, then table rows."""
    import docx
    d = docx.Document(file)
    lines = [p.text for p in d.paragraphs]
    for t in d.tables:
        lines += [" | ".join(c.text for c in row.cells) for row in t.rows]
    text = "\n".join(lines)
    if not text.strip():
        raise ValueError("This DOCX contains no text.")
    return [text]


# Order matters: "cash burn" / "cash runway" must hit burn / runway before cash.
LABELS = [
    ("runway_months", re.compile(r"runway", re.I), "months"),
    ("monthly_burn", re.compile(r"burn", re.I), "EUR"),
    ("raise_amount", re.compile(r"round size|\braise\b|raising|amount raised|fundrais", re.I), "EUR"),
    ("arr", re.compile(r"\bARR\b|annual recurring revenue", re.I), "EUR"),
    ("mrr", re.compile(r"\bMRR\b|monthly recurring revenue", re.I), "EUR"),
    ("headcount", re.compile(r"headcount|\bFTEs?\b|employees", re.I), "people"),
    ("cash", re.compile(r"\bcash\b|bank balance|tr[ée]sorerie", re.I), "EUR"),
]


def _cell_number(v) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    return to_number(s) if re.fullmatch(r"[-–(]?\s*[€$£]?\s*" + NUM + r"\s*(?:€|EUR|USD|\$)?\)?", s, re.I) else None


def _label_scale(label: str) -> float:
    if re.search(r"\(\s*(?:k|k€|€k|keur|thousands?)\s*\)|in thousands|\bk€", label, re.I):
        return 1e3
    if re.search(r"\(\s*(?:m|m€|€m|meur|millions?)\s*\)|in millions|\bm€", label, re.I):
        return 1e6
    return 1.0


def read_model(xlsx) -> list[Fact]:
    """Label search over every sheet of a financial model (openpyxl, cached values).

    Rule: for a cell whose text matches a metric label, take the numeric cells to its right on the same row;
    one value -> that value; several (a time series) -> the rightmost, i.e. the latest period column.
    Only the first matching row per metric is kept (sheet order, then row order).
    Units in the label ("(k€)", "in thousands") or the value ("1.2M") are applied. Burn is stored positive.
    """
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, data_only=True)
    facts: dict[str, Fact] = {}
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for i, cell in enumerate(row):
                if not isinstance(cell.value, str) or len(cell.value) > 60:  # labels, not notes
                    continue
                metric = next(((m, u) for m, rx, u in LABELS if rx.search(cell.value)), None)
                if not metric or metric[0] in facts:
                    continue
                nums = [(c, n) for c in row[i + 1:] if (n := _cell_number(c.value)) is not None]
                if not nums:
                    continue
                c, n = nums[-1]
                n *= _label_scale(cell.value) if metric[1] == "EUR" else 1.0
                if metric[0] == "monthly_burn":
                    n = abs(n)
                facts[metric[0]] = Fact(metric=metric[0], value=n, unit=metric[1],
                                        cell=f"{ws.title}!{c.coordinate}", label=cell.value.strip())
    return list(facts.values())
