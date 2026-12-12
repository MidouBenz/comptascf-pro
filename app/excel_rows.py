"""Strict single-sheet XLSX reader. Keep original row numbers and decimal spellings."""

from contextlib import closing
from datetime import date, datetime, time
from decimal import Decimal
from io import BytesIO
from xml.etree.ElementTree import iterparse
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.utils.cell import coordinate_to_tuple
from openpyxl.utils.datetime import WINDOWS_EPOCH
from openpyxl.xml.constants import SHEET_MAIN_NS

from app.i18n import tr


class ExcelError(ValueError):
    def __init__(self, key, detail="", row=None):
        self.key, self.detail, self.row = key, detail, row
        super().__init__(self.message("en"))

    def message(self, lang):
        prefix = f"{tr('excel_row', lang)} {self.row} · " if self.row else ""
        return prefix + tr(self.key, lang) + (f" — {self.detail}" if self.detail else "")


def text(value):
    return "" if value is None else str(value).strip()


def norm(value):
    return text(value).lower().replace("_", " ").replace("-", " ")


def calendar_date(value, row):
    if isinstance(value, datetime) and value.time() == time.min:
        value = value.date()
    if type(value) is date:
        return value.isoformat()
    raw = text(value)
    if raw[4:5] == raw[7:8] == "/":
        raw = raw.replace("/", "-")
    try:
        if date.fromisoformat(raw).isoformat() == raw:
            return raw
    except ValueError:
        pass
    raise ExcelError("excel_date", raw, row)


def _numeric_cells(source, sheet):
    # openpyxl converts numeric XML through binary64. That can hide a fractional
    # centime or change a large amount. Read the original <v> from the same bytes.
    ns = "{" + SHEET_MAIN_NS + "}"
    numbers = {}
    previous = (0, 0)
    with ZipFile(BytesIO(source)) as archive, archive.open(sheet._worksheet_path) as stream:
        for _, node in iterparse(stream):
            if node.tag == ns + "mergeCell":
                raise ExcelError("excel_structure", node.get("ref"))
            if node.tag == ns + "c":
                ref = node.get("r")
                position = coordinate_to_tuple(ref)
                if position <= previous or position[0] > 1048576 or position[1] > 16384:
                    raise ExcelError("excel_structure", ref)
                previous = position
                if node.find(ns + "f") is not None or node.get("t") == "e":
                    raise ExcelError("excel_formula", ref)
                kind = node.get("t", "n")
                if kind not in ("s", "inlineStr", "b", "n", "d", "str"):
                    raise ExcelError("excel_structure", ref)
                raw = node.findtext(ns + "v")
                if kind == "n" and raw:
                    numbers[ref] = raw
                if kind == "d" and raw:
                    # Excel ISO date cells may include an explicit midnight.
                    calendar_date(raw.removesuffix("T00:00:00"), position[0])
                node.clear()
    return numbers


def _values(source):
    with closing(load_workbook(BytesIO(source), read_only=True, data_only=False)) as book:
        if len(book.sheetnames) != 1 or len(book.worksheets) != 1:
            raise ExcelError("excel_structure")
        sheet = book.worksheets[0]
        numbers = _numeric_cells(source, sheet)
        sheet.reset_dimensions()  # never truncate data to a stale worksheet dimension
        for index, cells in enumerate(sheet.iter_rows(), 1):
            values = {}
            for column, cell in enumerate(cells):
                value = cell.value
                if not text(value):
                    continue
                if cell.row != index or cell.column != column + 1:
                    raise ExcelError("excel_structure", cell.coordinate, index)
                raw = numbers.pop(cell.coordinate, None)
                if raw is not None:
                    if cell.is_date:
                        serial = Decimal(raw)
                        if serial % 1 or (book.epoch == WINDOWS_EPOCH and serial == 60):
                            raise ExcelError("excel_date", cell.coordinate, index)
                    else:
                        value = raw
                values[column] = value
            if values:
                yield index, values
        if numbers:
            raise ExcelError("excel_structure", next(iter(numbers)))


def read_rows(source, aliases, required):
    fields = {alias: name for name, names in aliases.items() for alias in names | {norm(name)}}
    columns = {}
    rows = []
    try:
        for index, values in _values(source):
            if not columns:
                for col, value in values.items():
                    field = fields.get(norm(value))
                    if not field or field in columns.values():
                        raise ExcelError("excel_column", value, index)
                    columns[col] = field
                missing = set(required) - set(columns.values())
                if missing:
                    raise ExcelError("excel_missing", ", ".join(sorted(missing)), index)
                continue
            if values.keys() - columns.keys():
                raise ExcelError("excel_column", row=index)
            rows.append((index, {field: values.get(col) for col, field in columns.items()}))
    except ExcelError:
        raise
    except Exception as exc:
        # Bad ZIP, XML and unsupported workbooks have different library exceptions.
        raise ExcelError("excel_structure", str(exc)) from exc
    if not rows:
        raise ExcelError("excel_empty")
    return rows
