"""PDF (via Qt QTextDocument/QPrinter) and Excel (via openpyxl) export utilities."""

from __future__ import annotations

import html
from decimal import Decimal
from pathlib import Path
from typing import Sequence

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter

from app.i18n import is_rtl


def export_table_to_excel(
    filepath: str | Path,
    sheet_title: str,
    header_lines: Sequence[str],
    columns: Sequence[str],
    rows: Sequence[Sequence[object]],
    numeric_cols: set[int] | None = None,
    rtl: bool = False,
) -> Path:
    """Export tabular accounting data to a formatted .xlsx file."""
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title[:31]
    ws.views.sheetView[0].rightToLeft = rtl

    title_font = Font(name="Calibri", size=13, bold=True, color="1E3A5F")
    sub_font = Font(name="Calibri", size=10, italic=True, color="475569")
    hdr_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    hdr_fill = PatternFill("solid", fgColor="1E3A5F")
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    row_idx = 1
    for i, line in enumerate(header_lines):
        cell = ws.cell(row=row_idx, column=1, value=line)
        cell.font = title_font if i == 0 else sub_font
        row_idx += 1

    row_idx += 1
    for col_idx, col_name in enumerate(columns, start=1):
        c = ws.cell(row=row_idx, column=col_idx, value=col_name)
        c.font = hdr_font
        c.fill = hdr_fill
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = border
    ws.row_dimensions[row_idx].height = 24
    row_idx += 1

    numeric_cols = numeric_cols or set()
    for r in rows:
        for col_idx, val in enumerate(r, start=1):
            # Excel preserves only 15 significant digits in numeric cells.
            if isinstance(val, Decimal) and val.adjusted() >= 13:
                val = format(val, "f")
            c = ws.cell(row=row_idx, column=col_idx, value=val)
            c.border = border
            if (col_idx - 1) in numeric_cols and isinstance(val, (int, float, Decimal)):
                c.number_format = "#,##0.00"
                c.alignment = Alignment(horizontal="right", vertical="center")
            else:
                c.alignment = Alignment(
                    horizontal="right" if rtl else "left",
                    vertical="center",
                    wrap_text=True,
                )
        row_idx += 1

    for col_idx in range(1, len(columns) + 1):
        max_len = len(str(columns[col_idx - 1]))
        for r in rows[:200]:
            if col_idx - 1 < len(r):
                max_len = max(max_len, len(str(r[col_idx - 1] or "")))
        col_letter = ws.cell(row=1, column=col_idx).column_letter
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 45)

    out = Path(filepath)
    wb.save(out)
    return out


def export_html_to_pdf(
    filepath: str | Path,
    title: str,
    subtitle: str,
    columns: Sequence[str],
    rows: Sequence[Sequence[str]],
    lang: str = "ar",
    numeric_cols: set[int] | None = None,
    landscape: bool = False,
) -> Path:
    """Render an HTML table into a clean PDF supporting Arabic RTL and FR/EN LTR."""
    rtl = is_rtl(lang)
    direction = "rtl" if rtl else "ltr"
    text_align = "right" if rtl else "left"
    numeric_cols = numeric_cols or set()

    th_html = "".join(f"<th>{html.escape(str(c))}</th>" for c in columns)
    tr_html_list: list[str] = []
    for row in rows:
        tds = []
        for idx, val in enumerate(row):
            cls = ' class="num"' if idx in numeric_cols else ""
            tds.append(f"<td{cls}>{html.escape(str(val))}</td>")
        tr_html_list.append(f"<tr>{''.join(tds)}</tr>")

    body_html = f"""
    <!DOCTYPE html>
    <html dir="{direction}">
    <head>
    <meta charset="utf-8"/>
    <style>
        body {{
            font-family: 'Segoe UI', 'Tahoma', 'Arial', sans-serif;
            font-size: 9pt;
            color: #1e293b;
            direction: {direction};
        }}
        .header {{
            border-bottom: 2px solid #1e3a5f;
            padding-bottom: 6px;
            margin-bottom: 12px;
        }}
        h1 {{
            margin: 0 0 4px 0;
            font-size: 14pt;
            color: #1e3a5f;
        }}
        .sub {{
            font-size: 9pt;
            color: #475569;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 8px;
        }}
        th {{
            background-color: #1e3a5f;
            color: #ffffff;
            padding: 5px 6px;
            border: 1px solid #1e3a5f;
            text-align: {text_align};
            font-weight: bold;
        }}
        td {{
            padding: 4px 6px;
            border: 1px solid #cbd5e1;
            text-align: {text_align};
        }}
        tr:nth-child(even) td {{
            background-color: #f8fafc;
        }}
        td.num {{
            text-align: left;
            direction: ltr;
            font-family: 'Consolas', 'Segoe UI', monospace;
        }}
    </style>
    </head>
    <body>
        <div class="header">
            <h1>{html.escape(title)}</h1>
            <div class="sub">{html.escape(subtitle)}</div>
        </div>
        <table>
            <thead><tr>{th_html}</tr></thead>
            <tbody>{''.join(tr_html_list)}</tbody>
        </table>
    </body>
    </html>
    """

    out = Path(filepath)
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(out))
    orientation = (
        QPageLayout.Orientation.Landscape if landscape else QPageLayout.Orientation.Portrait
    )
    printer.setPageLayout(
        QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4),
            orientation,
            QMarginsF(10, 10, 10, 10),
        )
    )
    doc = QTextDocument()
    doc.setHtml(body_html)
    doc.print_(printer)
    return out
