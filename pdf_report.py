"""Generate formatted PDF reports of available chemistry lab chemicals using ReportLab."""

from __future__ import annotations

import io
from datetime import datetime
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


class NumberedCanvas(canvas.Canvas):
    """Canvas subclass that stamps 'Page X of Y' in the footer on every page."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(total_pages)
            super().showPage()
        super().save()

    def _draw_footer(self, total_pages: int) -> None:
        self.saveState()
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(15 * mm, 14 * mm, A4[0] - 15 * mm, 14 * mm)
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawString(15 * mm, 9.5 * mm, "Chemistry Lab Inventory System")
        self.drawRightString(
            A4[0] - 15 * mm,
            9.5 * mm,
            f"Page {self._pageNumber} of {total_pages}",
        )
        self.restoreState()


def _format_qty(value: float, unit: str) -> str:
    formatted = f"{value:,.4f}".rstrip("0").rstrip(".")
    return f"{formatted} {unit}".strip()


def generate_inventory_pdf(
    chemicals: list[dict[str, Any]],
    *,
    title: str = "Chemistry Lab — Available Chemicals Report",
    scope_label: str = "All Available Chemicals (Quantity > 0)",
) -> bytes:
    """Build a PDF byte buffer listing chemicals, quantities, demand, and status."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=title,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "LabTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=3,
    )
    subtitle_style = ParagraphStyle(
        "LabSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#475569"),
    )
    cell_style = ParagraphStyle(
        "CellText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#0F172A"),
    )
    cell_muted = ParagraphStyle(
        "CellMuted",
        parent=cell_style,
        fontSize=7.5,
        leading=10,
        textColor=colors.HexColor("#64748B"),
    )
    header_cell_style = ParagraphStyle(
        "HeaderCell",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
    )

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Header banner table
    header_table = Table(
        [
            [
                Paragraph(escape(title), title_style),
                Paragraph(
                    f"<b>Generated:</b> {escape(generated_at)}<br/>"
                    f"<b>Scope:</b> {escape(scope_label)}",
                    ParagraphStyle(
                        "MetaRight",
                        parent=subtitle_style,
                        alignment=2,  # right
                    ),
                ),
            ]
        ],
        colWidths=[112 * mm, 68 * mm],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LINEBELOW", (0, 0), (-1, 0), 1.2, colors.HexColor("#0F766E")),
            ]
        )
    )

    total_count = len(chemicals)
    high_count = sum(1 for c in chemicals if c.get("demand") == "High")
    med_count = sum(1 for c in chemicals if c.get("demand") == "Medium")
    low_count = sum(1 for c in chemicals if c.get("demand") == "Low")
    low_stock_count = sum(1 for c in chemicals if c.get("stock_status") == "Low Stock")

    summary_data = [
        [
            Paragraph(f"<b>Chemicals Listed:</b> {total_count}", cell_style),
            Paragraph(f"<b>High Demand:</b> {high_count}", cell_style),
            Paragraph(f"<b>Medium Demand:</b> {med_count}", cell_style),
            Paragraph(f"<b>Low Demand:</b> {low_count}", cell_style),
            Paragraph(f"<b>Low Stock Alerts:</b> {low_stock_count}", cell_style),
        ]
    ]
    summary_table = Table(summary_data, colWidths=[38 * mm, 34 * mm, 38 * mm, 34 * mm, 36 * mm])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    elements: list[Any] = [
        header_table,
        Spacer(1, 4 * mm),
        summary_table,
        Spacer(1, 5 * mm),
    ]

    if not chemicals:
        elements.append(
            Paragraph(
                "No chemicals matched the selected criteria for this report.",
                subtitle_style,
            )
        )
    else:
        demand_colors = {
            "High": "#B91C1C",
            "Medium": "#B45309",
            "Low": "#0F766E",
        }
        status_colors = {
            "In Stock": "#15803D",
            "Low Stock": "#B45309",
            "Out of Stock": "#B91C1C",
        }

        table_rows: list[list[Any]] = [
            [
                Paragraph("#", header_cell_style),
                Paragraph("Chemical Name &amp; Details", header_cell_style),
                Paragraph("Category", header_cell_style),
                Paragraph("Location", header_cell_style),
                Paragraph("Demand", header_cell_style),
                Paragraph("Available Qty", header_cell_style),
                Paragraph("Status", header_cell_style),
            ]
        ]

        for idx, chem in enumerate(chemicals, start=1):
            name_html = f"<b>{escape(str(chem.get('name', '')))}</b>"
            sub_parts = []
            if chem.get("formula"):
                sub_parts.append(f"Formula: {escape(str(chem['formula']))}")
            if chem.get("cas_number"):
                sub_parts.append(f"CAS: {escape(str(chem['cas_number']))}")
            if sub_parts:
                name_html += f"<br/><font size='7.5' color='#64748B'>{' | '.join(sub_parts)}</font>"

            demand = str(chem.get("demand", "Medium"))
            demand_hex = demand_colors.get(demand, "#334155")
            status = str(chem.get("stock_status", "In Stock"))
            status_hex = status_colors.get(status, "#334155")
            qty_str = _format_qty(float(chem.get("quantity", 0)), str(chem.get("unit", "")))

            table_rows.append(
                [
                    Paragraph(str(idx), cell_muted),
                    Paragraph(name_html, cell_style),
                    Paragraph(escape(str(chem.get("category") or "—")), cell_style),
                    Paragraph(escape(str(chem.get("location") or "—")), cell_style),
                    Paragraph(f"<font color='{demand_hex}'><b>{escape(demand)}</b></font>", cell_style),
                    Paragraph(f"<b>{escape(qty_str)}</b>", cell_style),
                    Paragraph(f"<font color='{status_hex}'><b>{escape(status)}</b></font>", cell_style),
                ]
            )

        inventory_table = Table(
            table_rows,
            colWidths=[9 * mm, 55 * mm, 24 * mm, 30 * mm, 18 * mm, 24 * mm, 20 * mm],
            repeatRows=1,
        )
        inventory_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(inventory_table)

    doc.build(elements, canvasmaker=NumberedCanvas)
    return buffer.getvalue()


def _format_timestamp(iso_ts: str) -> str:
    if not iso_ts:
        return "—"
    return iso_ts.replace("T", " ").replace("Z", " UTC")


def generate_chemical_usage_pdf(
    chemical: dict[str, Any],
    history: list[dict[str, Any]],
    *,
    only_taken: bool = False,
) -> bytes:
    """Build a PDF report for a single chemical detailing who used it, for what purpose, and stock movements."""
    chem_name = str(chemical.get("name", "Chemical"))
    unit = str(chemical.get("unit", ""))
    title = f"Chemical Usage Report — {chem_name}"

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=title,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ChemTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=2,
    )
    section_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#0F766E"),
        spaceBefore=4,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ChemSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#475569"),
    )
    cell_style = ParagraphStyle(
        "ChemCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#0F172A"),
    )
    cell_muted = ParagraphStyle(
        "ChemCellMuted",
        parent=cell_style,
        fontSize=7.5,
        leading=10,
        textColor=colors.HexColor("#64748B"),
    )
    header_cell_style = ParagraphStyle(
        "ChemHeaderCell",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
    )

    meta_parts = []
    if chemical.get("formula"):
        meta_parts.append(f"Formula: {chemical['formula']}")
    if chemical.get("cas_number"):
        meta_parts.append(f"CAS: {chemical['cas_number']}")
    if chemical.get("category"):
        meta_parts.append(f"Category: {chemical['category']}")
    if chemical.get("location"):
        meta_parts.append(f"Location: {chemical['location']}")
    meta_line = " | ".join(meta_parts) if meta_parts else "Laboratory Reagent"

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    header_table = Table(
        [
            [
                Paragraph(
                    f"{escape(chem_name)}<br/>"
                    f"<font size='8.5' color='#475569'>{escape(meta_line)}</font>",
                    title_style,
                ),
                Paragraph(
                    f"<b>Chemical Usage Report</b><br/>"
                    f"<b>Generated:</b> {escape(generated_at)}<br/>"
                    f"<b>Status:</b> {escape(str(chemical.get('stock_status', 'In Stock')))}",
                    ParagraphStyle("ChemMetaRight", parent=subtitle_style, alignment=2),
                ),
            ]
        ],
        colWidths=[118 * mm, 62 * mm],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LINEBELOW", (0, 0), (-1, 0), 1.2, colors.HexColor("#0F766E")),
            ]
        )
    )

    taken_entries = [h for h in history if h.get("action") == "consume"]
    other_entries = [h for h in history if h.get("action") != "consume"]
    total_taken = sum(abs(float(h.get("delta", 0))) for h in taken_entries)
    total_restocked = sum(float(h.get("delta", 0)) for h in history if h.get("action") == "restock")

    summary_table = Table(
        [
            [
                Paragraph(
                    f"<b>Available:</b> {escape(_format_qty(float(chemical.get('quantity', 0)), unit))}",
                    cell_style,
                ),
                Paragraph(f"<b>Demand:</b> {escape(str(chemical.get('demand', 'Medium')))}", cell_style),
                Paragraph(f"<b>Times Taken:</b> {len(taken_entries)}", cell_style),
                Paragraph(f"<b>Total Taken:</b> {escape(_format_qty(total_taken, unit))}", cell_style),
                Paragraph(f"<b>Restocked:</b> {escape(_format_qty(total_restocked, unit))}", cell_style),
            ]
        ],
        colWidths=[38 * mm, 30 * mm, 32 * mm, 40 * mm, 40 * mm],
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    elements: list[Any] = [
        header_table,
        Spacer(1, 4 * mm),
        summary_table,
        Spacer(1, 5 * mm),
        Paragraph("Who Used This Chemical (Usage Log)", section_style),
    ]

    if not taken_entries:
        elements.append(
            Paragraph("No usage records yet — nobody has taken this chemical.", subtitle_style)
        )
    else:
        usage_rows: list[list[Any]] = [
            [
                Paragraph("#", header_cell_style),
                Paragraph("Date / Time", header_cell_style),
                Paragraph("Taken By (Name)", header_cell_style),
                Paragraph("Qty Taken", header_cell_style),
                Paragraph("Purpose", header_cell_style),
                Paragraph("Balance After", header_cell_style),
            ]
        ]
        for idx, entry in enumerate(taken_entries, start=1):
            qty_taken = abs(float(entry.get("delta", 0)))
            bal_after = float(entry.get("quantity_after", 0))
            entry_unit = str(entry.get("unit", unit))
            taken_by = str(entry.get("taken_by") or "—")
            purpose = str(entry.get("purpose") or entry.get("note") or "—")

            usage_rows.append(
                [
                    Paragraph(str(idx), cell_muted),
                    Paragraph(escape(_format_timestamp(str(entry.get("created_at", "")))), cell_muted),
                    Paragraph(f"<b>{escape(taken_by)}</b>", cell_style),
                    Paragraph(f"<font color='#B91C1C'><b>-{escape(_format_qty(qty_taken, entry_unit))}</b></font>", cell_style),
                    Paragraph(escape(purpose), cell_style),
                    Paragraph(escape(_format_qty(bal_after, entry_unit)), cell_style),
                ]
            )

        usage_table = Table(
            usage_rows,
            colWidths=[8 * mm, 33 * mm, 36 * mm, 24 * mm, 53 * mm, 26 * mm],
            repeatRows=1,
        )
        usage_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(usage_table)

    if not only_taken and other_entries:
        elements.append(Spacer(1, 6 * mm))
        elements.append(Paragraph("Stock Arrivals &amp; Adjustments", section_style))

        move_rows: list[list[Any]] = [
            [
                Paragraph("#", header_cell_style),
                Paragraph("Date / Time", header_cell_style),
                Paragraph("Action", header_cell_style),
                Paragraph("Change", header_cell_style),
                Paragraph("Balance After", header_cell_style),
                Paragraph("Notes", header_cell_style),
            ]
        ]
        for idx, entry in enumerate(other_entries, start=1):
            delta = float(entry.get("delta", 0))
            sign = "+" if delta > 0 else ""
            entry_unit = str(entry.get("unit", unit))
            bal_after = float(entry.get("quantity_after", 0))
            action_label = str(entry.get("action", "")).capitalize()
            color_hex = "#15803D" if delta >= 0 else "#B91C1C"

            move_rows.append(
                [
                    Paragraph(str(idx), cell_muted),
                    Paragraph(escape(_format_timestamp(str(entry.get("created_at", "")))), cell_muted),
                    Paragraph(escape(action_label), cell_style),
                    Paragraph(f"<font color='{color_hex}'><b>{sign}{escape(_format_qty(delta, entry_unit))}</b></font>", cell_style),
                    Paragraph(escape(_format_qty(bal_after, entry_unit)), cell_style),
                    Paragraph(escape(str(entry.get("note") or "—")), cell_style),
                ]
            )

        move_table = Table(
            move_rows,
            colWidths=[8 * mm, 33 * mm, 22 * mm, 26 * mm, 28 * mm, 63 * mm],
            repeatRows=1,
        )
        move_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(move_table)

    doc.build(elements, canvasmaker=NumberedCanvas)
    return buffer.getvalue()
