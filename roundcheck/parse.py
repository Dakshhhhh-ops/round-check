"""Turn uploaded files into text pages (PDF, DOCX) and model facts (XLSX)."""
from __future__ import annotations

import re
from calendar import monthrange
from datetime import date, datetime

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


def _light(c) -> float | None:
    """Relative luminance (WCAG, 0 black to 1 white) of a grey, RGB or CMYK colour with parts from 0 to 1."""
    c = tuple(c) if isinstance(c, (list, tuple)) else (c,) if isinstance(c, (int, float)) else ()
    if not all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in c) or len(c) not in (1, 3, 4):
        return None
    rgb = [(1 - v) * (1 - c[3]) for v in c[:3]] if len(c) == 4 else list(c) * (3 if len(c) == 1 else 1)
    return sum(w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for w, v in zip((0.2126, 0.7152, 0.0722), rgb))


PALE, PALE_COLOUR = 0.475, 0.75  # luminance with under 2:1 (grey) and 1.3:1 (gold, orange... stand out) contrast on white


def _pale(c) -> bool:
    light = _light(c)
    c = c if isinstance(c, (list, tuple)) else ()
    vivid = (len(c) == 3 and max(c) - min(c) > 0.35) or (len(c) == 4 and max(c[:3]) - min(c[:3]) > 0.35)
    return light is not None and light > (PALE_COLOUR if vivid else PALE)


def _readable(page):
    """Char filter for one page: _visible, and no pale text unless it sits on a dark box."""
    dark = [r for r in page.rects if r.get("fill") and (v := _light(r.get("non_stroking_color"))) is not None and v < 0.2]

    def keep(obj):
        if not _visible(obj):
            return False
        # a one-part colour is a grey only in a grey colour space: elsewhere 1 means full ink
        c = obj.get("non_stroking_color")
        parts = len(c) if isinstance(c, (list, tuple)) else 1
        if obj.get("object_type") != "char" or not _pale(c) or (
                parts == 1 and str(obj.get("ncs")) not in ("DeviceGray", "CalGray", "ICCBased", "None")):
            return True
        x, y = (obj["x0"] + obj["x1"]) / 2, (obj["top"] + obj["bottom"]) / 2
        return any(r["x0"] <= x <= r["x1"] and r["top"] <= y <= r["bottom"] for r in dark)
    return keep


def pdf_pages(file) -> list[str]:
    """Visible text of each page (path or file-like). Raises ValueError for scanned / text-less PDFs."""
    import pdfplumber
    with pdfplumber.open(file) as pdf:
        pages = [p.filter(_readable(p)).extract_text() or "" for p in pdf.pages]
    if not any(p.strip() for p in pages):
        raise ValueError("This PDF has no text layer (scanned image?). Upload a text PDF or a DOCX; OCR is not supported.")
    return pages


def _docx_text(p) -> str:
    """A Word paragraph without the runs a reader cannot see: hidden, tiny, or pale and not on dark shading."""
    def seen(run):
        f = run.font
        if f.hidden or (f.size is not None and f.size.pt < MIN_FONT_SIZE):
            return False
        if f.color is None or f.color.rgb is None or not _pale([v / 255 for v in f.color.rgb]):
            return True
        fills = run._r.xpath("./w:rPr/w:shd/@w:fill | ancestor::w:p[1]/w:pPr/w:shd/@w:fill | ancestor::w:tc[1]/w:tcPr/w:shd/@w:fill")
        return any(re.fullmatch(r"[0-9a-fA-F]{6}", x) and _light([int(x[i:i + 2], 16) / 255 for i in (0, 2, 4)]) < 0.2 for x in fills)
    return "".join(r.text for part in p.iter_inner_content() for r in getattr(part, "runs", [part]) if seen(r))


def docx_pages(file) -> list[str]:
    """Whole DOCX as one page: the visible text of its paragraphs, then of its table rows."""
    import docx
    d = docx.Document(file)
    lines = [_docx_text(p) for p in d.paragraphs]
    for t in d.tables:
        lines += [" | ".join("\n".join(map(_docx_text, c.paragraphs)) for c in row.cells) for row in t.rows]
    text = "\n".join(lines)
    if not text.strip():
        raise ValueError("This DOCX contains no text.")
    return [text]


# Order matters: "cash burn" / "cash runway" must hit burn / runway before cash.
LABELS = [
    ("runway_months", re.compile(r"runway", re.I), "months"),
    ("monthly_burn", re.compile(r"burn(?!\s*multiple)", re.I), "EUR"),
    ("raise_amount", re.compile(r"round size|\braise\b|raising|amount raised|fundrais", re.I), "EUR"),
    ("arr", re.compile(r"\bARR\b|annual recurring revenue", re.I), "EUR"),
    ("mrr", re.compile(r"\bMRR\b|monthly recurring revenue", re.I), "EUR"),
    ("headcount", re.compile(r"headcount|\bFTEs?\b|employees", re.I), "people"),
    ("cash", re.compile(r"\bcash\b(?!\s*-?\s*(?:in|out)?flow)|bank balance|tr[ée]sorerie", re.I), "EUR"),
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


# ---------- which column is "today"? ----------
_MONTHS = [re.compile(rf"(?<![a-zà-ÿ])(?:{m})(?![a-zà-ÿ])", re.I) for m in (
    "jan(?:uary|vier|v)?", "feb(?:ruary)?|f[ée]v(?:rier|r)?", "mar(?:ch|s)?", "apr(?:il)?|avr(?:il)?", "may|mai",
    "june?|juin", "july?|juil(?:let)?", "aug(?:ust)?|ao[uû]t", "sept?(?:ember|embre)?", "oct(?:ober|obre)?",
    "nov(?:ember|embre)?", "d[ée]c(?:ember|embre)?")]
_ISO_MONTH = re.compile(r"(?<!\d)20\d\d[-/.](0?[1-9]|1[0-2])(?!\d)|(?<!\d)(0?[1-9]|1[0-2])[-/.]20\d\d(?!\d)")
_YEAR = re.compile(r"(?<!\d)(20\d\d)(?!\d)")
_SHORT_YEAR = re.compile(r"(?:[a-zà-ÿ]{3}|\bFY|\b[QTH][1-4])[\s'’.\-/]*([2-4]\d)(?!\d)", re.I)  # "Jan 26", "FY26", "Q1'26"
_TOTAL = re.compile(r"\b(?:totals?|sum|average|avg|mean|median|ytd|ltm|ttm|cumulative|cumul|moyenne|somme|variance|change"
                    r"|delta|growth|cagr)\b|%", re.I)
_FORECAST = re.compile(r"\b(?:forecasts?|fcst|projected|projections?|budget|plan|planned|targets?|estimates?|estimated"
                       r"|expected|pr[ée]vision(?:s|nel)?)\b|(?<=\d)[EFB]\b", re.I)
_ACTUAL = re.compile(r"\b(?:actuals?|current|today|now|latest|r[ée]el)\b|(?<=\d)A\b", re.I)
MONTH, PART_YEAR, YEAR, OTHER, TOTAL = range(5)  # what a column covers


def _period(head: str) -> tuple[int, int | None]:
    """(what the column covers, its last month as year * 12 + month when the header says it)."""
    if _TOTAL.search(head):
        return TOTAL, None
    y = _YEAR.search(head) or _SHORT_YEAR.search(head)
    year = int(y.group(1)) % 100 + 2000 if y else None
    iso = _ISO_MONTH.search(head)
    month = int(iso.group(1) or iso.group(2)) if iso else next((n for n, rx in enumerate(_MONTHS, 1) if rx.search(head)), None)
    if month or re.search(r"\b(?:month|mois|week|m|w)\s?\d{1,3}\b", head, re.I):
        return MONTH, year * 12 + month if year and month else None
    if q := re.search(r"\b([QTH])([1-4])\b", head, re.I):
        return PART_YEAR, year * 12 + int(q.group(2)) * (6 if q.group(1).upper() == "H" else 3) if year else None
    if year or re.search(r"\bFY|\by(?:ea)?r?\s?\d\b|full year|\bannual\b", head, re.I):
        return YEAR, year * 12 + 12 if year else None
    return OTHER, None


def _is_year(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 1990 <= v <= 2100 and v == int(v)


def _years_row(row) -> bool:
    """Do this row's numbers head columns (2025 | 2026)? Next to a metric label they must count up by one."""
    nums = [c.value for c in row if isinstance(c.value, (int, float)) and not isinstance(c.value, bool)]
    if not nums or not all(_is_year(v) for v in nums):
        return False
    labelled = any(_metric(c.value) for c in row)
    return not labelled or (len(nums) > 1 and all(b - a == 1 for a, b in zip(nums, nums[1:])))


def _head_text(v, years: bool) -> str:
    """Header text of one cell; "" when it is a value, a bare unit or a note."""
    if isinstance(v, (datetime, date)):
        whole = v.day in (1, monthrange(v.year, v.month)[1])  # first or last day: the month is what matters
        return v.strftime("%b %Y" if whole else "%d %b %Y")
    if _is_year(v) and years:
        return str(int(v))
    s = " ".join(v.split()) if isinstance(v, str) else ""
    if re.fullmatch(r"20\d\d", s):
        return s
    if not re.search(r"\w", s) or len(s) > 40 or _cell_number(s) is not None:
        return ""
    return "" if re.fullmatch(r"\(?(?:in )?(?:[km]?\s?(?:€|\$|£|eur|usd|gbp)\s?[km]?|n/?a|tbd)\)?", s, re.I) else s


def _header(rows, years: list[bool], merged: dict, r: int, col: int) -> str:
    """Nearest header above row r, plus the year or "Actual" / "Forecast" row that sits directly on top of it."""
    def text(k):
        c = rows[k][col]
        v = merged.get((c.row, c.column), c.value)
        return _head_text(v, (c.row, c.column) in merged or years[k])

    k = next((k for k in range(r - 1, -1, -1) if text(k)), None)
    if k is None:
        return ""
    parts = [text(k)]
    while k and (t := text(k - 1)) and len(t) <= 20 and (_FORECAST.search(t) or _ACTUAL.search(t) or _YEAR.fullmatch(t)):
        parts.append(t)
        k -= 1
    return " ".join(parts)


def _currency(cell, label: str) -> str:
    """From the cell's number format, then its text, then the row label. Two different ones are no answer."""
    fmt = re.sub(r"\[\$([^\]-]*)[^\]]*\]", r"\1", cell.number_format or "")  # [$€-407] -> €, [$-409] is only a locale
    for s in (fmt, cell.value if isinstance(cell.value, str) else "", label):
        hits = {cur for cur, rx in (("EUR", r"€|\b[km]?eur(?:os?)?\b"), ("USD", r"\bUS\$|(?<![a-z])\$|\busd\b"),
                                    ("GBP", r"£|\bgbp\b")) if re.search(rx, s, re.I)}
        if hits:
            return hits.pop() if len(hits) == 1 else "unknown"
    return "unknown"


def burn_months(text: str) -> int | None:
    """How many months a burn figure covers, when its label or header says so."""
    for months, rx in ((1, r"month|mensuel|\bmois\b|/\s?mo?\b"), (12, r"\bannual|\byearly\b|per (?:year|annum)|/\s?(?:y|yr|year)\b|\bp\.?\s?a\b|\bannuel"),
                       (3, r"\bquarter|/\s?(?:q|qtr)\b|trimestr"), (6, r"\bhalf[- ]?year|semestr")):
        if re.search(rx, text, re.I):
            return months
    return None


def _burn_period(label: str, head: str) -> tuple[int, bool]:
    """(months to divide a burn figure by, does the sheet say so). A quarter or year column may hold a sum or a rate."""
    if said := burn_months(label):
        return said, True
    covers, _ = _period(head)
    if covers == YEAR:
        return 12, False
    if covers == PART_YEAR:
        return (6 if re.search(r"\bH[12]\b", head, re.I) else 3), False
    return burn_months(head) or 1, covers != TOTAL or bool(re.search(r"average|avg|mean|median|moyenne|%", head, re.I))


def _pick(cols: list[tuple[int, int | None, str]], today: date) -> tuple[int, bool]:
    """(index of the column to use, is it certain) for one row. cols: (covers, last month, header), left to right.

    Certain: one column; the last one marked "Actual"; the last unmarked one before the forecast starts; or months
    that all carry a year and are all over. Anything else does not say which column is today.
    """
    if len(cols) == 1:
        return 0, True
    now = today.year * 12 + today.month
    ends = [e for _, e, _ in cols]
    marks = ["A" if _ACTUAL.search(h) else "F" if _FORECAST.search(h) else "-" for *_, h in cols]
    shape = "".join(marks)
    past = [i for i, e in enumerate(ends) if e is not None and e <= now and marks[i] != "F"]
    last = len(cols) - 1
    if None not in ends:  # by date, so newest-first sheets work too
        best = max(past, key=lambda i: ends[i]) if past else max(range(len(cols)), key=lambda i: ends[i])
    else:
        best = max((i for i in range(len(cols)) if marks[i] != "F"), default=last)
    if "A" in shape and "-" not in shape:
        real = [i for i, m in enumerate(marks) if m == "A"]
        best = max(real, key=lambda i: (ends[i] if None not in ends else 0, i))
        sure = True
    elif re.fullmatch(r"-+F+", shape):
        best = shape.index("F") - 1
        sure = ends[best] is None or ends[best] <= now
    else:
        sure = "F" not in shape and None not in ends and max(ends) < now
    # a quarter or a year may hold a sum, and its end is not today
    return best, sure and cols[best][0] not in (PART_YEAR, YEAR)


def _metric(v) -> tuple[str, str] | None:
    if not isinstance(v, str) or len(v) > 60:  # labels, not notes
        return None
    return next(((m, u) for m, rx, u in LABELS if rx.search(v)), None)


def _disagree(found: list[Fact]) -> bool:
    return len({round(f.value, 2) for f in found}) > 1 or len({f.currency for f in found} - {"unknown"}) > 1


def read_model(xlsx, today: date | None = None) -> list[Fact]:
    """Label search over every sheet of a financial model (openpyxl, cached values). One Fact per metric.

    For each cell whose text matches a metric label, the numeric cells to its right on the same row are read with the
    header above them. Total, average and YTD columns are dropped when the row has any other column, and years when
    it has months. `_pick` then takes the latest real period. The first matching row (sheet order, then row order) is
    the default; when rows or columns disagree and nothing says which one is today, `candidates` lists them all.
    Units in the label ("(k€)", "in thousands") or the value ("1.2M") are applied. Burn is stored positive
    and per month: an annual, half-year or quarterly figure is divided, and the column text shows the division.
    """
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, data_only=True)
    today = today or date.today()
    found: dict[str, tuple[Fact, list[Fact]]] = {}  # metric -> (default, every plausible reading)
    ask: set[str] = set()  # metrics to confirm even when every reading agrees
    for ws in wb.worksheets:
        rows = list(ws.iter_rows())
        years = [_years_row(row) for row in rows]
        merged = {at: ws.cell(g.min_row, g.min_col).value for g in ws.merged_cells.ranges for row in g.rows for at in row}
        for r, row in enumerate(rows):
            if years[r]:  # "Cash plan | 2025 | 2026" is a header
                continue
            for i, cell in enumerate(row):
                if not (metric := _metric(cell.value)):
                    continue
                name, unit = metric
                read, cols, said = [], [], []
                for j in range(i + 1, len(row)):
                    if _metric(row[j].value):  # the next table on the same row
                        break
                    if (n := _cell_number(row[j].value)) is None:
                        continue
                    n *= _label_scale(cell.value) if unit == "EUR" else 1.0
                    head = _header(rows, years, merged, r, j)
                    note, stated = head, True
                    if name == "monthly_burn":
                        months, stated = _burn_period(cell.value, head)
                        if months > 1:
                            note, n = f"{head + ', ' if head else ''}{abs(n):,.0f} ÷ {months} months", n / months
                    read.append(Fact(metric=name, value=abs(n) if name == "monthly_burn" else n, unit=unit,
                                     cell=f"{ws.title}!{row[j].coordinate}", label=cell.value.strip(), column=note,
                                     currency=_currency(row[j], cell.value) if unit == "EUR" else "unknown"))
                    cols.append((*_period(head), head))
                    said.append(stated)
                if not read:
                    continue
                finest = min(k for k, *_ in cols)
                keep = [x for x, (k, *_) in enumerate(cols) if k == finest or (k == OTHER and finest < OTHER)]
                best, sure = _pick([cols[x] for x in keep], today)
                if not all(said[x] for x in keep):
                    ask.add(name)
                read = [read[x] for x in keep]
                default, seen = found.setdefault(name, (read[best], []))
                seen += [read[best]] if sure else read
    for f, seen in found.values():
        if _disagree(seen) or f.metric in ask:
            f.candidates = [{"value": c.value, "cell": c.cell, "label": c.label, "column": c.column,
                             "sheet": c.cell.rpartition("!")[0], "currency": c.currency} for c in seen]
    return [f for f, _ in found.values()]
