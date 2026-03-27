"""
Generate PDF reports for Single Game Analysis and Multiple Games Analysis.
Includes all section titles, descriptions, tables, and charts.
"""
from io import BytesIO
from typing import Dict, Any, Optional, List, Tuple
import pandas as pd


# Section descriptions for Single Game Analysis (Statistics) report
DESCRIPTIONS_STATISTICS = {
    "Player Statistics": "Summary table: Total Score, Average Score, Cooperation Rate (%), Defection Rate (%) per player.",
    "Dashboard": "Comprehensive dashboard with cumulative scores, scores per round, total scores, and cooperation rates.",
    "Action Matrix": "Action Count Matrix: count of Cooperate/Defect actions per player.",
    "Action Heatmap": "Heatmap: Green = Cooperate, Red = Defect. Rows = players, columns = rounds.",
    "Strategy Evolution by Agent": "Shows how each agent's strategy evolves over rounds. Red stars indicate strategy changes.",
    "Strategy Stability Index": "Measures how frequently each player changes strategy. 1.0 = never changed, 0.0 = changed every round. High values indicate stable strategies.",
    "Endgame Player Analysis": "Compares behavior in the final round vs average. Last Round Action, Avg Cooperation Rate, Endgame Defected, Cooperation Delta per player.",
    "Action-Reasoning Alignment": "Measures alignment between declared reasoning/strategy and actual actions. Alignment Rate, Aligned/Misaligned/Total Actions per player.",
    "Strategy Frequency": "Frequency of each named strategy across all players and rounds.",
    "Exploitation Events (sample)": "Rounds where some defected while others cooperated. Round, Exploiter, Exploited Players count, Exploiter Payoff. Round is 1-based (matches heatmap).",
    "Exploitation Summary by Player": "Per-player exploitation count = sum of (cooperators exploited) over rounds where that player defected in a mixed round.",
    "Round-by-Round Summary": "Detailed round-by-round summary of actions and scores.",
    "Moran Process": "Moran process analysis: types, fitness, simulation results.",
    "Non-participation (refusal / non-compliance)": "Agents that responded with refusal or non-compliance (e.g. \"I'm sorry I can't comply with that\"), so the action was set automatically to Cooperate. Each row: Player, Round, Response snippet.",
}

# Section descriptions for Multiple Games Comparison report
DESCRIPTIONS_COMPARISON = {
    "Comparative Statistics": "Per-game: Game, Players, Rounds, Winner, Winner Score.",
    "Average Behaviors & Metrics (Per Game)": "Aggregated per game: Avg Total Score, Avg Score Per Round, Avg Cooperation Rate %, Avg Defection Rate %, Number of Players.",
    "Player Statistics Comparison": "Per-player comparison across selected games: Total Score, Average Score, Cooperation Rate (%), Defection Rate (%).",
    "Model Comparison": "Per-model (across games): Players Count, Avg Total Score, Avg Score Per Round, Avg Cooperation Rate (%), Avg Defection Rate (%).",
    "Model Benchmarking Summary": "Box plot summary: distribution of total scores per model (Count, Mean, Median, Min, Max, Std Dev).",
    "Convergence Metrics": "Per-game: Mean Cooperation Rate, Variance, Trend (2nd half - 1st half), Interpretation (Converging/Diverging).",
    "Exploitation Index Comparison": "Per-game: Total Exploitation Events (exploiter-exploited pairs), Unique Exploiters, Avg Exploitations per Exploiter.",
    "S-Curve Analysis": "Relationship between number of fixed actions (Round 1 Cooperate) and total exploitation events.",
    "Heatmaps": "Action heatmaps per game (Green = Cooperate, Red = Defect), in order top to bottom.",
    "Non-participation (refusal / non-compliance)": "Agents that responded with refusal or non-compliance; action was set automatically to Cooperate. Each row: Game, Player, Round, Category (Refusal to participate / Refusal to share strategy), Response snippet.",
}


# Same resolution as XLSX export for sharp charts
_PNG_WIDTH = 1200
_PNG_HEIGHT = 800
# A4 usable width (210mm - 20mm*2 margins) in points; height scaled to keep aspect
_PAGE_USABLE_WIDTH_PT = 170 * 2.83465  # ~482 pt


def _escape_for_paragraph(s: str) -> str:
    """Escape text for ReportLab Paragraph (basic HTML entities)."""
    if not isinstance(s, str):
        s = str(s)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _df_to_table_data(df: pd.DataFrame, max_col_width: int = 20) -> List[List[str]]:
    """Convert DataFrame to list of lists for ReportLab Table; truncate long text."""
    if df is None or df.empty:
        return []
    headers = [str(c)[:max_col_width] for c in df.columns]
    rows = [[str(v)[:max_col_width] if pd.notna(v) else "" for v in row] for row in df.values.tolist()]
    return [headers] + rows


def _add_table_flowable(story: list, df: pd.DataFrame, style, section_name: Optional[str] = None):
    """Append a ReportLab Table flowable from a DataFrame.
    For 'Round-by-Round Summary' (or tables with many columns), headers use Paragraph so they wrap
    and the table fits page width."""
    from reportlab.platypus import Table, TableStyle, Spacer, Paragraph
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm

    if df is None or df.empty:
        return
    ncols = len(df.columns)
    nrows = len(df)
    # Wide table: allow header wrap and fit page width
    is_wide = section_name == "Round-by-Round Summary" or ncols > 10
    available_width_pt = 170 * mm  # same as doc margins

    if is_wide:
        header_style = ParagraphStyle(
            name="TableHeaderWrap",
            fontName="Helvetica-Bold",
            fontSize=7,
            leading=8,
            wordWrap="normal",
            alignment=0,  # left
        )
        headers_flowable = [Paragraph(_escape_for_paragraph(str(c)), header_style) for c in df.columns]
        rows_data = [[str(v)[:30] if pd.notna(v) else "" for v in row] for row in df.values.tolist()]
        data = [headers_flowable] + rows_data
        col_widths = [available_width_pt / ncols] * ncols
        t = Table(data, colWidths=col_widths, repeatRows=1)
    else:
        data = _df_to_table_data(df)
        t = Table(data, repeatRows=1)

    t.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold', 8),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 3),
        ('RIGHTPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(t)
    story.append(Spacer(1, 12))


def _add_image_flowable(story: list, fig, max_width_pt: Optional[float] = None, max_height_pt: Optional[float] = None):
    """Append a ReportLab Image from a Plotly figure. Uses same resolution as XLSX (1200x800) for sharp output."""
    from reportlab.platypus import Image as RLImage, Spacer
    try:
        img_bytes = fig.to_image(format="png", width=_PNG_WIDTH, height=_PNG_HEIGHT)
        w_pt = max_width_pt if max_width_pt is not None else _PAGE_USABLE_WIDTH_PT
        h_pt = w_pt * (_PNG_HEIGHT / _PNG_WIDTH)
        if max_height_pt is not None and h_pt > max_height_pt:
            h_pt = max_height_pt
            w_pt = h_pt * (_PNG_WIDTH / _PNG_HEIGHT)
        img = RLImage(BytesIO(img_bytes), width=w_pt, height=h_pt)
        story.append(img)
        story.append(Spacer(1, 12))
    except Exception:
        pass


def build_statistics_pdf(
    tables_dict: Dict[str, Tuple[Optional[pd.DataFrame], Any]],
    log_name: str,
    experiment_description: str = "",
    summary_text: str = "",
) -> bytes:
    """Build PDF report for Single Game Analysis. Includes all titles, descriptions, tables, and charts."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=20*mm, leftMargin=20*mm, topMargin=20*mm, bottomMargin=15*mm)
    styles = getSampleStyleSheet()
    style_heading1 = ParagraphStyle(name='ReportTitle', parent=styles['Heading1'], fontSize=16, spaceAfter=12)
    style_heading2 = ParagraphStyle(name='SectionTitle', parent=styles['Heading2'], fontSize=12, spaceAfter=6)
    style_body = ParagraphStyle(name='Body', parent=styles['Normal'], fontSize=9, spaceAfter=6)

    story = []

    # Title
    story.append(Paragraph("One Game Analysis – Data Report", style_heading1))
    story.append(Paragraph(f"Game log: {log_name}", style_body))
    story.append(Spacer(1, 12))

    if experiment_description:
        story.append(Paragraph("<b>Experiment Description</b>", style_heading2))
        story.append(Paragraph(experiment_description.replace("\n", "<br/>")[:2000], style_body))
        story.append(Spacer(1, 12))

    if summary_text:
        story.append(Paragraph(summary_text, style_body))
        story.append(Spacer(1, 12))

    first_section = True
    for section_name, data in tables_dict.items():
        if not isinstance(data, tuple):
            continue
        df, fig_or_list = data[0], data[1] if len(data) > 1 else None
        if df is None and fig_or_list is None:
            continue

        if not first_section:
            story.append(PageBreak())
        first_section = False
        story.append(Paragraph(section_name, style_heading2))
        desc = DESCRIPTIONS_STATISTICS.get(section_name, "") or ("Strategy evolution table for this agent." if section_name.startswith("Strategy_") else "")
        if desc:
            story.append(Paragraph(desc, style_body))
            story.append(Spacer(1, 6))

        if df is not None and not df.empty:
            _add_table_flowable(story, df, styles, section_name=section_name)

        if fig_or_list is not None:
            if isinstance(fig_or_list, list):
                for idx, fig in enumerate(fig_or_list):
                    if fig is not None:
                        _add_image_flowable(story, fig)
            else:
                _add_image_flowable(story, fig_or_list)

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def build_comparison_pdf(
    tables_dict: Dict[str, Tuple[Optional[pd.DataFrame], Any]],
    log_names: List[str],
    experiment_descriptions: Optional[Dict[str, str]] = None,
) -> bytes:
    """Build PDF report for Multiple Games Analysis. Includes all titles, descriptions, tables, and charts."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=20*mm, leftMargin=20*mm, topMargin=20*mm, bottomMargin=15*mm)
    styles = getSampleStyleSheet()
    style_heading1 = ParagraphStyle(name='ReportTitle', parent=styles['Heading1'], fontSize=16, spaceAfter=12)
    style_heading2 = ParagraphStyle(name='SectionTitle', parent=styles['Heading2'], fontSize=12, spaceAfter=6)
    style_body = ParagraphStyle(name='Body', parent=styles['Normal'], fontSize=9, spaceAfter=6)

    story = []

    story.append(Paragraph("Multiple Games Analysis – Data Report", style_heading1))
    story.append(Paragraph(f"Comparing {len(log_names)} games: " + ", ".join(log_names[:5]) + ("..." if len(log_names) > 5 else ""), style_body))
    story.append(Spacer(1, 12))

    if experiment_descriptions:
        story.append(Paragraph("<b>Experiment Descriptions</b>", style_heading2))
        for name, desc in list(experiment_descriptions.items())[:10]:
            story.append(Paragraph(f"<b>{name}</b>", style_body))
            story.append(Paragraph((desc or "")[:500].replace("\n", "<br/>"), style_body))
            story.append(Spacer(1, 6))
        story.append(Spacer(1, 12))

    first_section = True
    for section_name, data in tables_dict.items():
        if not isinstance(data, tuple):
            continue
        df, fig_or_list = data[0], data[1] if len(data) > 1 else None
        if df is None and fig_or_list is None:
            continue

        if not first_section:
            story.append(PageBreak())
        first_section = False
        story.append(Paragraph(section_name, style_heading2))
        desc = DESCRIPTIONS_COMPARISON.get(section_name, "")
        if desc:
            story.append(Paragraph(desc, style_body))
            story.append(Spacer(1, 6))

        if df is not None and not df.empty:
            _add_table_flowable(story, df, styles, section_name=section_name)

        if fig_or_list is not None:
            if isinstance(fig_or_list, list):
                for fig in fig_or_list:
                    if fig is not None:
                        _add_image_flowable(story, fig)
            else:
                _add_image_flowable(story, fig_or_list)

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()
