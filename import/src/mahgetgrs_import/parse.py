"""A saved listing page → its rows, and what the page says of itself (SPEC.md §5.2).

The GR site's listing is a server-built ASP.NET page: the table ``SitePH_dgvDocuments``, a row's fields in spans
numbered by the row (``SitePH_dgvDocuments_Label2_<i>`` holds the unique code), the PDF's link in
``SitePH_dgvDocuments_a1_<i>``, the pager's Next as ``SitePH_ucPaging_lnkNext`` (absent on the last page), the
total in ``SitePH_ucPaging_lblTotalRecords``, and the department dropdown ``SitePH_ddlDepartmentType``.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin

from mahgetgrs_import.lib.infos import parse_gr_date

FIELD_RE = re.compile(r"^SitePH_dgvDocuments_(lblSN|Label6|Label1|Label2|Label7|lblFileSize|a1)_(\d+)$")
FIELDS = {"lblSN": "sn", "Label6": "department_listed", "Label1": "title", "Label2": "unique_code",
          "Label7": "gr_date_listed", "lblFileSize": "size_kb", "a1": "href"}


@dataclass
class Row:
    sn: str
    department_listed: str
    title: str
    unique_code: str
    gr_date: str          # ISO, from the listed DD-MM-YYYY; '' if it does not read
    gr_date_listed: str
    size_kb: str
    source_url: str
    page: int = 0
    position: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Page:
    rows: list[Row] = field(default_factory=list)
    has_next: bool = False
    total_records: int | None = None
    options: dict[str, str] = field(default_factory=dict)   # the department dropdown: option code → text


class _Parser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cells: dict[int, dict[str, str]] = {}
        self.capture: tuple[str, int] | str | None = None
        self.text: list[str] = []
        self.has_next = False
        self.total = ""
        self.in_dropdown = False
        self.option_value: str | None = None
        self.options: dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        ident = attrs.get("id") or ""
        if ident == "SitePH_ucPaging_lnkNext":
            self.has_next = True
        if ident == "SitePH_ddlDepartmentType":
            self.in_dropdown = True
        if tag == "option" and self.in_dropdown:
            self.option_value, self.text = attrs.get("value") or "", []
            self.capture = "option"
            return
        if ident == "SitePH_ucPaging_lblTotalRecords":
            self.capture, self.text = "total", []
            return
        match = FIELD_RE.match(ident)
        if not match:
            return
        name, index = FIELDS[match.group(1)], int(match.group(2))
        if name == "href":
            self.cells.setdefault(index, {})["href"] = attrs.get("href") or ""
        else:
            self.capture, self.text = (name, index), []

    def handle_endtag(self, tag):
        if tag == "select":
            self.in_dropdown = False
        if self.capture is None:
            return
        if self.capture == "option" and tag == "option":
            if self.option_value:
                self.options[self.option_value] = _clean("".join(self.text))
            self.capture = None
        elif self.capture == "total" and tag == "span":
            self.total = _clean("".join(self.text))
            self.capture = None
        elif isinstance(self.capture, tuple) and tag == "span":
            name, index = self.capture
            self.cells.setdefault(index, {})[name] = _clean("".join(self.text))
            self.capture = None

    def handle_data(self, data):
        if self.capture is not None:
            self.text.append(data)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def parse_page(html: str, page_url: str, page_number: int = 0) -> Page:
    parser = _Parser()
    parser.feed(html)
    rows = []
    for index in sorted(parser.cells):
        cell = parser.cells[index]
        if not cell.get("unique_code"):
            continue
        listed_date = cell.get("gr_date_listed", "")
        rows.append(Row(
            sn=cell.get("sn", ""), department_listed=cell.get("department_listed", ""), title=cell.get("title", ""),
            unique_code=cell["unique_code"], gr_date=parse_gr_date(listed_date), gr_date_listed=listed_date,
            size_kb=cell.get("size_kb", ""), source_url=urljoin(page_url, cell.get("href", "")) if cell.get("href") else "",
            page=page_number, position=index))
    total = int(parser.total) if parser.total.isdigit() else None
    return Page(rows=rows, has_next=parser.has_next, total_records=total, options=parser.options)
