"""Read the text of changed documents: HTML, PDF, spreadsheets (xls, xlsx) and delimited text."""

import io
import re
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from xml.etree import ElementTree

import xlrd
from pypdf import PdfReader

MAX_EVIDENCE_BYTES = 8 * 1024 * 1024
MAX_EVIDENCE_PAGES = 150
MAX_SHEET_CELLS = 400_000
MAX_UNZIPPED_BYTES = 120 * 1024 * 1024
MARKUP = re.compile(r"<(?:!doctype|html|head|body|main|p\b|div\b|table\b|span\b|h[1-6]\b)", re.I)
SPREADSHEET_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


@dataclass
class Document:
    text: str
    tabular: bool = False


class VisibleText(HTMLParser):
    HIDDEN = {"script", "style", "template", "svg", "head"}
    BLOCK = {"br", "p", "div", "section", "li", "tr", "td", "th", "hr", "h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.HIDDEN:
            self.hidden.append(tag)
        elif not self.hidden and tag in self.BLOCK:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()
        elif not self.hidden and tag in self.BLOCK:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def visible(text):
    if MARKUP.search(text[:12000]):
        parser = VisibleText()
        parser.feed(text)
        text = "".join(parser.parts)
    return " ".join(text.split())


def format_number(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def xls_text(body):
    book = xlrd.open_workbook(file_contents=body, on_demand=True)
    rows = []
    cells = 0
    for index in range(book.nsheets):
        sheet = book.sheet_by_index(index)
        for number in range(sheet.nrows):
            values = [format_number(cell.value) if cell.ctype != xlrd.XL_CELL_EMPTY else "" for cell in sheet.row(number)]
            cells += len(values)
            if cells > MAX_SHEET_CELLS:
                raise ValueError("spreadsheet is too large to read")
            rows.append(" | ".join(values))
    return "\n".join(rows)


def xlsx_text(body):
    archive = zipfile.ZipFile(io.BytesIO(body))
    if sum(info.file_size for info in archive.infolist()) > MAX_UNZIPPED_BYTES:
        raise ValueError("spreadsheet expands beyond the reading limit")
    shared = []
    if "xl/sharedStrings.xml" in archive.namelist():
        root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
        for item in root.iter(SPREADSHEET_NS + "si"):
            shared.append("".join(node.text or "" for node in item.iter(SPREADSHEET_NS + "t")))
    rows = []
    cells = 0
    sheets = sorted(
        (name for name in archive.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name)),
        key=lambda name: int(re.findall(r"\d+", name)[0]),
    )
    for name in sheets:
        root = ElementTree.fromstring(archive.read(name))
        for row in root.iter(SPREADSHEET_NS + "row"):
            values = []
            for cell in row.iter(SPREADSHEET_NS + "c"):
                kind = cell.get("t")
                value = cell.find(SPREADSHEET_NS + "v")
                if kind == "inlineStr":
                    text = "".join(node.text or "" for node in cell.iter(SPREADSHEET_NS + "t"))
                elif value is None or value.text is None:
                    text = ""
                elif kind == "s":
                    text = shared[int(value.text)]
                else:
                    text = value.text
                values.append(text)
            cells += len(values)
            if cells > MAX_SHEET_CELLS:
                raise ValueError("spreadsheet is too large to read")
            rows.append(" | ".join(values))
    return "\n".join(rows)


def delimited_text(body):
    text = body.decode("utf-8-sig", errors="replace")
    return text


def read_document(body, name=""):
    """Return the document's text and whether it is tabular, or None if it cannot be read."""
    suffix = name.lower().rsplit(".", 1)[-1] if "." in name else ""
    try:
        if body.startswith(b"%PDF-"):
            reader = PdfReader(io.BytesIO(body))
            if len(reader.pages) > MAX_EVIDENCE_PAGES:
                return None
            text = " ".join(page.extract_text() or "" for page in reader.pages)
            return Document(visible(text)) if text.strip() else None
        if body.startswith(OLE_MAGIC):
            return Document(xls_text(body), tabular=True)
        if body.startswith(b"PK\x03\x04"):
            if suffix in {"xlsx", "xlsm"} or b"xl/workbook.xml" in body[:4096] or b"xl/" in body[:2048]:
                return Document(xlsx_text(body), tabular=True)
            return None
        if b"\0" in body:
            return None
        if suffix in {"csv", "tsv"}:
            return Document(delimited_text(body), tabular=True)
        return Document(visible(body.decode("utf-8")))
    except Exception:  # noqa: BLE001 - PDF and spreadsheet parsers raise arbitrary errors on hostile or damaged files
        return None


def read_path(path):
    try:
        if path.stat().st_size > MAX_EVIDENCE_BYTES:
            return None
        return read_document(path.read_bytes(), path.name)
    except OSError:
        return None
