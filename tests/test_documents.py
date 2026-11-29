import io
import unittest
import zipfile
from pathlib import Path

import support  # noqa: F401
from documents import read_document, read_path, visible
from paycheck_impact import figures, possible_changes

FIXTURES = Path(__file__).parent / "fixtures"


def workbook(rows, shared):
    strings = "".join(f"<si><t>{text}</t></si>" for text in shared)
    sheet_rows = "".join(
        "<row>" + "".join(
            f'<c t="s"><v>{value}</v></c>' if kind == "s" else f"<c><v>{value}</v></c>" for kind, value in row
        ) + "</row>" for row in rows
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("xl/workbook.xml", "<workbook/>")
        archive.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{strings}</sst>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{sheet_rows}</sheetData></worksheet>',
        )
    return buffer.getvalue()


def pdf(text):
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    body = "%PDF-1.4\n"
    offsets = []
    for number, content in enumerate(objects, 1):
        offsets.append(len(body))
        body += f"{number} 0 obj\n{content}\nendobj\n"
    xref = len(body)
    body += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    body += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    body += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return body.encode()


class DocumentTests(unittest.TestCase):
    def test_html_hides_scripts_and_styles(self):
        self.assertEqual(visible("<style>$100</style><script>var x=5%</script><p>Rate 3%</p>"), "Rate 3%")

    def test_pdf_text_is_extracted(self):
        document = read_document(pdf("The wage base is $184,500 for 2026"), "rates.pdf")
        self.assertIn("$184,500", document.text)
        self.assertFalse(document.tabular)

    def test_corrupt_documents_are_unreadable_not_fatal(self):
        self.assertIsNone(read_document(b"%PDF-\x00\x01", "x.pdf"))
        self.assertIsNone(read_document(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1garbage", "x.xls"))
        self.assertIsNone(read_document(b"PK\x03\x04not a zip", "x.xlsx"))
        self.assertIsNone(read_document(b"binary\x00data", "x.bin"))

    def test_xlsx_cells_are_read_with_shared_strings(self):
        data = workbook([[("s", 0), ("n", "0.0525")], [("s", 1), ("n", "1500")]], ["Rate", "Limit"])
        document = read_document(data, "table.xlsx")
        self.assertTrue(document.tabular)
        self.assertEqual(document.text.splitlines(), ["Rate | 0.0525", "Limit | 1500"])

    def test_legacy_xls_is_read_with_xlrd(self):
        document = read_document((FIXTURES / "pa_register_sample.xls").read_bytes(), "register.xls")
        self.assertTrue(document.tabular)
        self.assertIn("Municipal Nonresident EIT", document.text)

    def test_csv_is_tabular(self):
        document = read_document(b"city,rate\nAkron,2.5\n", "rates.csv")
        self.assertTrue(document.tabular)
        self.assertIn("Akron,2.5", document.text)

    def test_missing_and_oversized_files_are_not_read(self):
        import tempfile
        from documents import MAX_EVIDENCE_BYTES
        with tempfile.TemporaryDirectory() as temp:
            self.assertIsNone(read_path(Path(temp) / "missing.txt"))
            big = Path(temp) / "big.txt"
            with big.open("wb") as file:
                file.truncate(MAX_EVIDENCE_BYTES + 1)
            self.assertIsNone(read_path(big))

    def test_spreadsheet_value_changes_are_reported_as_possible_changes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "before.xlsx").write_bytes(workbook([[("s", 0), ("n", "0.0525")]], ["Rate"]))
            (root / "after.xlsx").write_bytes(workbook([[("s", 0), ("n", "0.055")]], ["Rate"]))
            row = {"url": "https://agency.gov/rates.xlsx", "categories": ["local taxes"],
                   "changes": [{"part": "body", "before": "before.xlsx", "after": "after.xlsx"}]}
            possible, unreadable = possible_changes({"checks": [row]}, root)
            self.assertFalse(unreadable)
            self.assertEqual(possible[0]["removed"], ["0.0525"])
            self.assertEqual(possible[0]["added"], ["0.055"])
            self.assertTrue(possible[0]["tabular"])

    def test_large_tabular_changes_are_capped(self):
        before = " | ".join(str(number) for number in range(100))
        after = " | ".join(str(number + 1000) for number in range(100))
        removed = sorted(figures(before, True) - figures(after, True))
        self.assertEqual(len(removed), 100)
        self.assertEqual(figures("$1,200 and 4% and 2 times the federal minimum wage"), {"$1200", "4%", "2 × minimum wage"})


if __name__ == "__main__":
    unittest.main()
