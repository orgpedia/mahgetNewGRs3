"""A saved listing page → its rows, and what the page says of itself (SPEC.md §5.2).

The GR site (https://gr.maharashtra.gov.in/gr since December 24, 2026) is a server-built page: ``<html lang="en">``
or ``"mr"``, then a table of 10 GRs, each row seven cells (``<td data-l="…">``, the label in the page's language): the
listing's own number, the department, the title, the unique code, the GR date (DD-MM-YYYY), the size ("480 KB"), and
the links to the PDF, ``/gr/<code>/mr`` and, for most GRs before December 24, 2026, ``/gr/<code>/en`` (the same
file). The status line holds the total and the page ("Total items: 1,81,218 · Page 1 of 18122"; in Marathi "पान 1
पैकी 18122"), the pager's Next is the link with ``rel="next"`` (none on the last page), and the department list is the
``<select name="dept">`` (option value → name).
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin

from mahgetgrs_import.lib.infos import parse_gr_date

CELLS = ("sn", "department_listed", "title", "unique_code", "gr_date_listed", "size_kb", "links")
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
PDF_LINK_RE = re.compile(r"/gr/[^/?#]+/(mr|en)$")


@dataclass
class Row:
    sn: str
    department_listed: str
    title: str
    unique_code: str
    gr_date: str          # ISO, from the listed DD-MM-YYYY; '' if it does not read
    gr_date_listed: str
    size_kb: str
    source_url: str       # the PDF: the Marathi link, else the English one
    page: int = 0
    position: int = 0
    pdf_mr: str = ""
    pdf_en: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Page:
    rows: list[Row] = field(default_factory=list)
    has_next: bool = False
    total_records: int | None = None
    options: dict[str, str] = field(default_factory=dict)   # the department list: option value → name
    lang: str = ""            # <html lang>
    page_number: int = 0      # the page the site says it is
    total_pages: int = 0


class _Parser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lang = ""
        self.rows: list[dict] = []
        self.in_tbody = False
        self.row: dict | None = None
        self.cell = -1
        self.text: list[str] = []
        self.in_cell = False
        self.skip = 0            # inside a span.sr (the screen reader's words) in the links' cell
        self.has_next = False
        self.in_status = False
        self.status: list[str] = []
        self.in_dept = False
        self.option_value: str | None = None
        self.options: dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "html":
            self.lang = (attrs.get("lang") or "").strip().lower()
        elif tag == "a" and "next" in (attrs.get("rel") or "").split() and "page=" in (attrs.get("href") or ""):
            self.has_next = True
        elif tag == "p" and attrs.get("role") == "status":
            self.in_status, self.status = True, []
        elif tag == "select" and (attrs.get("name") == "dept" or attrs.get("id") == "dept"):
            self.in_dept = True
        elif tag == "option" and self.in_dept:
            self.option_value, self.text = attrs.get("value") or "", []
        elif tag == "tbody":
            self.in_tbody = True
        elif tag == "tr" and self.in_tbody:
            self.row, self.cell = {"links": []}, -1
        elif tag == "td" and self.row is not None:
            self.cell += 1
            self.in_cell, self.text = True, []
        elif tag == "a" and self.row is not None and self.in_cell and self.cell < len(CELLS) and CELLS[self.cell] == "links":
            self.row["links"].append(attrs.get("href") or "")
        elif tag == "span" and self.in_cell and "sr" in (attrs.get("class") or "").split():
            self.skip += 1

    def handle_endtag(self, tag):
        if tag == "p" and self.in_status:
            self.in_status = False
        elif tag == "select":
            self.in_dept = False
        elif tag == "option" and self.option_value is not None:
            if self.option_value:
                self.options[self.option_value] = _clean("".join(self.text))
            self.option_value = None
        elif tag == "span" and self.skip:
            self.skip -= 1
        elif tag == "td" and self.in_cell:
            self.in_cell = False
            if 0 <= self.cell < len(CELLS) and CELLS[self.cell] != "links":
                self.row[CELLS[self.cell]] = _clean("".join(self.text))
        elif tag == "tr" and self.row is not None:
            if self.cell >= len(CELLS) - 1:
                self.rows.append(self.row)
            self.row = None
        elif tag == "tbody":
            self.in_tbody = False

    def handle_data(self, data):
        if self.in_status:
            self.status.append(data)
        if (self.in_cell and not self.skip) or self.option_value is not None:
            self.text.append(data)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _numbers(text: str) -> list[int]:
    """The numbers in a status line, Indian grouping read whole: "1,81,218 · Page 1 of 18122" → [181218, 1, 18122]."""
    return [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", text.translate(DIGITS))]


def parse_page(html: str, page_url: str, page_number: int = 0) -> Page:
    parser = _Parser()
    parser.feed(html)
    rows = []
    for position, cell in enumerate(parser.rows):
        if not cell.get("unique_code"):
            continue
        pdf = {"mr": "", "en": ""}
        for href in cell["links"]:
            match = PDF_LINK_RE.search(href)
            if match and not pdf[match.group(1)]:
                pdf[match.group(1)] = urljoin(page_url, href)
        listed_date = cell.get("gr_date_listed", "")
        rows.append(Row(
            sn=cell.get("sn", ""), department_listed=cell.get("department_listed", ""), title=cell.get("title", ""),
            unique_code=cell["unique_code"], gr_date=parse_gr_date(listed_date), gr_date_listed=listed_date,
            size_kb=cell.get("size_kb", ""), source_url=pdf["mr"] or pdf["en"], page=page_number, position=position,
            pdf_mr=pdf["mr"], pdf_en=pdf["en"]))
    numbers = _numbers(" ".join(parser.status))
    return Page(rows=rows, has_next=parser.has_next, total_records=numbers[0] if numbers else None,
                options=parser.options, lang=parser.lang, page_number=numbers[-2] if len(numbers) >= 3 else 0,
                total_pages=numbers[-1] if len(numbers) >= 3 else 0)
