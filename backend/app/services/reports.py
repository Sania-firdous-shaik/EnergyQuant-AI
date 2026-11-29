"""Render a research result without recomputing or inventing metrics."""

from io import BytesIO
import re
from xml.sax.saxutils import escape, quoteattr


def format_value(value):
    if value is None:
        return "Unavailable"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        return f"{value:,.4f}".rstrip("0").rstrip(".")
    if isinstance(value, list):
        return ", ".join(map(str, value)) or "None"
    return str(value)


def report_markdown(metadata, source, result):
    lines = [f"# EnergyQuant AI | {metadata['kind'].title()} research report", "",
             f"Run {metadata['id']} created at {metadata['created_at']}.",
             "", "## Dataset and quality", "",
             f"Version {metadata['dataset_id']} from {source.source}.",
             f"Coverage {source.quality['start']} to {source.quality['latest']} UTC.",
             f"Source intervals {source.quality['rows']:,}. Missing intervals {source.quality['missing_intervals']:,}.",
             "", "## Reproducibility", ""]
    lines.extend(f"- {key.replace('_', ' ').capitalize()} - {format_value(value)}"
                 for key, value in metadata["config"].items())
    settlement = result.get("settlement", {})
    report_values = {**settlement, **result, "comparison": result.get("comparison") or result.get("comparisons")}
    for kind in ("metrics", "baseline_metrics", "comparison", "execution", "risk", "stress", "robustness"):
        values = report_values.get(kind)
        if not values:
            continue
        lines.extend(["", f"## {kind.replace('_', ' ').title()}", ""])
        if isinstance(values, list):
            columns = ("model", "calibration_mae", "mae", "rmse", "interval_coverage")
            lines.extend(["| Model | Calibration MAE | Holdout MAE | Holdout RMSE | Interval coverage |",
                          "| --- | --- | --- | --- | --- |"])
            lines.extend("| " + " | ".join(format_value(row.get(column)) for column in columns) + " |"
                         for row in values)
        else:
            lines.extend(f"- {key.replace('_', ' ').capitalize()} - {format_value(value)}"
                         for key, value in values.items())
    if settlement:
        lines.extend(["", "## Simulated settlement", "",
                      f"Net P&L EUR {settlement['pnl_eur']:,.2f}. {len(settlement.get('trades', [])):,} simulated trades."])
    if result.get("markdown"):
        lines.extend(["", "## Validated interpretation", "", result["markdown"].partition("\n\n")[2]])
    lines.extend(["", "## Sources and limitations", ""])
    for name, value in source.quality.get("provenance", {}).items():
        if isinstance(value, str) and value.startswith("https://"):
            lines.append(f"- {name}: {value}")
    lines.append("Historical research. Simulated settlement is a hypothetical cash spread. "
                 "Forecasts use delayed historical observations and empirical validation intervals.")
    return "\n".join(lines) + "\n"


def report_pdf(markdown):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=46, leftMargin=46, topMargin=45, bottomMargin=42,
                            title="EnergyQuant AI research report")
    navy = colors.HexColor("#16262f")
    styles = {
        0: ParagraphStyle("Body", fontName="Helvetica", fontSize=10, leading=15, textColor=navy, spaceAfter=4,
                          splitLongWords=True),
        1: ParagraphStyle("Title", fontName="Helvetica-Bold", fontSize=21, leading=27, textColor=navy, spaceAfter=14),
        2: ParagraphStyle("Section", fontName="Helvetica-Bold", fontSize=13, leading=19, textColor=navy,
                          spaceBefore=10, spaceAfter=4, keepWithNext=True),
    }
    flow = []
    rows = []

    def add_table():
        table = Table(rows.copy(), colWidths=[88, 90, 96, 105, 105], repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), navy),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#edf3f0")]),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        flow.append(table)
        rows.clear()

    def linked_text(value):
        chunks = []
        start = 0
        for match in re.finditer(r"\[([^\]]+)\]\((https?://[^)]+)\)", value):
            chunks.append(escape(value[start:match.start()]))
            chunks.append(f'<link href={quoteattr(match[2])} color="#16746a">{escape(match[1])}</link>')
            start = match.end()
        chunks.append(escape(value[start:]))
        return "".join(chunks)

    for line in markdown.splitlines():
        if line.startswith("|"):
            if not line.startswith("| ---"):
                rows.append([cell.strip().replace("_", " ") for cell in line.strip("|").split("|")])
            continue
        if rows:
            add_table()
        if not line:
            if flow and not isinstance(flow[-1], Spacer) and not getattr(getattr(flow[-1], "style", None), "keepWithNext", False):
                flow.append(Spacer(1, 4))
            continue
        level = min(2, len(line) - len(line.lstrip("#")))
        value = line.lstrip("# ").replace("—", "-").replace("–", "-")
        flow.append(Paragraph(linked_text(value), styles[level]))
    if rows:
        add_table()

    def footer(canvas, _):
        canvas.setStrokeColor(colors.HexColor("#c1cec9"))
        canvas.line(46, 34, A4[0] - 46, 34)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(navy)
        canvas.drawString(46, 22, "EnergyQuant AI  /  Historical market research")
        canvas.drawRightString(A4[0] - 46, 22, str(canvas.getPageNumber()))

    doc.build(flow, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
