# ________________________________________________________________________________________________________________
# export data

import csv
from io import BytesIO, StringIO
from django.http import HttpResponse
from openpyxl import Workbook  # pip install openpyxl
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
)  # pip install reportlab
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import landscape
from xml.sax.saxutils import escape

def export_data(request, data_source, headers, filename):
    """
    Export data to CSV, Excel, or PDF.
    
    Args:
        data_source: Either a QuerySet or a list of dictionaries
        headers: List of [field_name, display_label] pairs
        filename: Base filename for the export
    """
    fmt = request.GET.get("format", "csv").lower()
    col_names = [h[0] for h in headers]
    col_labels = [h[1] for h in headers]
    
    # Handle both QuerySet and list of dicts
    if hasattr(data_source, 'values_list'):
        # It's a QuerySet
        rows = list(data_source.values_list(*col_names))
    else:
        # It's a list of dictionaries
        rows = []
        for item in data_source:
            row = [item.get(col, '') for col in col_names]
            rows.append(row)
    
    if fmt == "csv":
        sio = StringIO()
        w = csv.writer(sio)
        w.writerow(col_labels)
        for r in rows:
            w.writerow(r)
        resp = HttpResponse(sio.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
        return resp
    
    if fmt in ("xlsx", "excel"):
        wb = Workbook()
        ws = wb.active
        ws.append(col_labels)
        for r in rows:
            ws.append(list(r))
        bio = BytesIO()
        wb.save(bio)
        resp = HttpResponse(
            bio.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = f'attachment; filename="{filename}.xlsx"'
        return resp
    
    if fmt == "pdf":
        from reportlab.platypus import LongTable

        def pdf_safe(value, max_len=180):
            """
            Make values safe for PDF table cells.
            - convert None to empty string
            - normalize whitespace/newlines
            - truncate very long content so one row does not exceed page height
            """
            if value is None:
                return ""

            text = str(value).replace("\r\n", "\n").replace("\r", "\n")
            text = " ".join(text.split())  # collapse whitespace/newlines

            if len(text) > max_len:
                text = text[:max_len] + " ..."
            return text

        bio = BytesIO()
        doc = SimpleDocTemplate(
            bio,
            pagesize=landscape(A4),
            leftMargin=24,
            rightMargin=24,
            topMargin=24,
            bottomMargin=24,
        )

        styles = getSampleStyleSheet()
        cell_style = styles["BodyText"]
        cell_style.fontSize = 7
        cell_style.leading = 9

        header_style = styles["BodyText"]
        header_style.fontSize = 8
        header_style.leading = 10

        available_width = landscape(A4)[0] - doc.leftMargin - doc.rightMargin
        col_width = available_width / len(col_labels)

        data = [[Paragraph(str(c), header_style) for c in col_labels]]
        for r in rows:
            data.append([
                Paragraph(pdf_safe(x), cell_style)
                for x in r
            ])

        tbl = LongTable(
            data,
            repeatRows=1,
            colWidths=[col_width] * len(col_labels),
            splitByRow=1,
            repeatCols=0,
        )

        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6eaf2")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0c1420")),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#c8d0e0")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8f9fb")]),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )

        doc.build([tbl])
        resp = HttpResponse(bio.getvalue(), content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{filename}.pdf"'
        return resp
    
    return HttpResponse("Unsupported format", status=400)