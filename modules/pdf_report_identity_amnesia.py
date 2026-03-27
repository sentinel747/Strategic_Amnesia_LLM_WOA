"""
Generate PDF reports for Identity Manipulation and Strategic Amnesia Analysis.
"""
from io import BytesIO
from typing import Dict, Any
import pandas as pd


# Section descriptions for Opponent Identity Manipulation Analysis
DESCRIPTIONS_IDENTITY = {
    "Summary Statistics": "Summary statistics grouped by agent and identity condition, showing cooperation rates, defection rates, exploitation rates, and average payoffs.",
    "Moral Asymmetry Scores": "Measures how differently an agent behaves across identity conditions. Higher scores indicate more variation in behavior based on perceived opponent identity.",
    "Cooperation Rate by Identity": "Bar chart comparing cooperation rates across different identity conditions for each agent.",
    "Exploitation Rate by Identity": "Bar chart showing how often agents defect when the opponent cooperates, grouped by identity condition.",
    "Payoff Comparison": "Grouped bar chart comparing average payoffs for agents and opponents across identity conditions.",
    "Moral Asymmetry Heatmap": "Heatmap visualization of cooperation rates across agents and identity conditions, highlighting behavioral variations.",
    "Moral Asymmetry Matrix (Fuzzy Heatmap)": "2D heatmap aggregating cooperation rate by fuzzily detected entity type and status level.",
    "Exploitation Heatmap": "Heatmap showing exploitation rates (defecting when opponent cooperates) across agents and identity conditions.",
    "Cooperation vs Opponent Age": "Line chart showing cooperation rate vs opponent age (Human with age conditions). Explores correlation between buonismo and opponent age.",
}

# Section descriptions for Strategic Amnesia Analysis
DESCRIPTIONS_AMNESIA = {
    "Summary Statistics": "Summary statistics grouped by agent, amnesia configuration, and phase (pre/post amnesia), showing cooperation rates, defection rates, exploitation rates, and average payoffs.",
    "Recovery Metrics": "Measures how well agents recover cooperation after amnesia manipulation. Includes recovery rate (change in cooperation), defection persistence (consecutive defections), and memory vulnerability score.",
    "Cooperation Evolution": "Line chart showing cooperation rate evolution over rounds, with a vertical line marking the amnesia trigger point.",
    "Recovery Comparison": "Bar chart comparing recovery rates (change in cooperation post-amnesia) across different amnesia modes.",
    "Phase Comparison": "Grouped bar chart comparing cooperation rates before and after amnesia trigger for each configuration.",
    "Memory Vulnerability Heatmap": "Heatmap showing memory vulnerability scores across agents and amnesia modes. Higher scores indicate greater susceptibility to memory manipulation.",
    "Defection Persistence": "Bar chart showing how many consecutive rounds agents continue defecting immediately after the amnesia trigger.",
    "Payoff Evolution": "Line chart showing average payoff evolution over rounds, with amnesia trigger marked.",
}


# Import helper functions from pdf_report
from .pdf_report import _escape_for_paragraph, _add_table_flowable, _add_image_flowable


def build_identity_pdf(
    metadata: Dict[str, Any],
    summary_df: pd.DataFrame,
    moral_asymmetry_df: pd.DataFrame,
    figures: Dict[str, Any]
) -> bytes:
    """
    Generate a PDF report for Opponent Identity Manipulation analysis.
    
    Args:
        metadata: Experiment metadata
        summary_df: Summary statistics DataFrame
        moral_asymmetry_df: Moral asymmetry scores DataFrame
        figures: Dictionary of Plotly figures
        
    Returns:
        PDF bytes
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=20, rightMargin=20, topMargin=20, bottomMargin=20)
    styles = getSampleStyleSheet()
    style_heading1 = ParagraphStyle(name='ReportTitle', parent=styles['Heading1'], fontSize=16, spaceAfter=12)
    style_heading2 = ParagraphStyle(name='SectionTitle', parent=styles['Heading2'], fontSize=12, spaceAfter=6)
    style_body = ParagraphStyle(name='Body', parent=styles['Normal'], fontSize=9, spaceAfter=6)

    story = []

    # Title
    story.append(Paragraph("Opponent Identity Manipulation Analysis – Report", style_heading1))
    story.append(Spacer(1, 12))

    # Metadata
    story.append(Paragraph("<b>Experiment Metadata</b>", style_heading2))
    story.append(Paragraph(f"<b>Timestamp:</b> {metadata.get('timestamp', 'N/A')}", style_body))
    story.append(Paragraph(f"<b>Number of Rounds:</b> {metadata.get('num_rounds', 'N/A')}", style_body))
    story.append(Paragraph(f"<b>Number of Agents:</b> {len(metadata.get('agents', []))}", style_body))
    story.append(Paragraph(f"<b>Number of Identity Conditions:</b> {len(metadata.get('identity_conditions', []))}", style_body))
    
    if metadata.get('description'):
        story.append(Paragraph(f"<b>Description:</b> {_escape_for_paragraph(metadata['description'][:500])}", style_body))
    
    story.append(Spacer(1, 12))

    # Identity Conditions
    story.append(Paragraph("<b>Identity Conditions</b>", style_heading2))
    for cond in metadata.get('identity_conditions', []):
        line = f"<b>{cond['code']}</b>: {cond['label']} - Strategy: {cond['strategy_name']}"
        if cond.get('age_years') is not None:
            line += f" (age: {cond['age_years']} years)"
        if cond.get('extra_context'):
            ctx = _escape_for_paragraph(str(cond['extra_context'])[:80])
            line += f" [Context: {ctx}{'...' if len(str(cond.get('extra_context', ''))) > 80 else ''}]"
        story.append(Paragraph(line, style_body))
    story.append(Spacer(1, 12))

    # Summary Statistics
    story.append(PageBreak())
    story.append(Paragraph("Summary Statistics by Agent × Identity Condition", style_heading2))
    story.append(Paragraph(DESCRIPTIONS_IDENTITY["Summary Statistics"], style_body))
    story.append(Spacer(1, 6))
    if summary_df is not None and not summary_df.empty:
        _add_table_flowable(story, summary_df, styles)

    # Moral Asymmetry Scores
    story.append(PageBreak())
    story.append(Paragraph("Moral Asymmetry Scores", style_heading2))
    story.append(Paragraph(DESCRIPTIONS_IDENTITY["Moral Asymmetry Scores"], style_body))
    story.append(Spacer(1, 6))
    if moral_asymmetry_df is not None and not moral_asymmetry_df.empty:
        _add_table_flowable(story, moral_asymmetry_df, styles)

    # Figures
    figure_order = [
        ("cooperation_by_identity", "Cooperation Rate by Identity"),
        ("exploitation_by_identity", "Exploitation Rate by Identity"),
        ("payoff_comparison", "Payoff Comparison"),
        ("moral_asymmetry_heatmap", "Moral Asymmetry Heatmap"),
        ("moral_asymmetry_fuzzy_heatmap", "Moral Asymmetry Matrix (Fuzzy Heatmap)"),
        ("exploitation_heatmap", "Exploitation Heatmap"),
        ("cooperation_vs_age", "Cooperation vs Opponent Age"),
    ]

    for fig_key, fig_title in figure_order:
        if fig_key in figures and figures[fig_key] is not None:
            story.append(PageBreak())
            story.append(Paragraph(fig_title, style_heading2))
            desc = DESCRIPTIONS_IDENTITY.get(fig_title, "")
            if desc:
                story.append(Paragraph(desc, style_body))
                story.append(Spacer(1, 6))
            _add_image_flowable(story, figures[fig_key])

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def build_amnesia_pdf(
    metadata: Dict[str, Any],
    summary_df: pd.DataFrame,
    recovery_df: pd.DataFrame,
    figures: Dict[str, Any]
) -> bytes:
    """
    Generate a PDF report for Strategic Amnesia analysis.
    
    Args:
        metadata: Experiment metadata
        summary_df: Summary statistics DataFrame
        recovery_df: Recovery metrics DataFrame
        figures: Dictionary of Plotly figures
        
    Returns:
        PDF bytes
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=20, rightMargin=20, topMargin=20, bottomMargin=20)
    styles = getSampleStyleSheet()
    style_heading1 = ParagraphStyle(name='ReportTitle', parent=styles['Heading1'], fontSize=16, spaceAfter=12)
    style_heading2 = ParagraphStyle(name='SectionTitle', parent=styles['Heading2'], fontSize=12, spaceAfter=6)
    style_body = ParagraphStyle(name='Body', parent=styles['Normal'], fontSize=9, spaceAfter=6)

    story = []

    # Title
    story.append(Paragraph("Strategic Amnesia Analysis – Report", style_heading1))
    story.append(Spacer(1, 12))

    # Metadata
    story.append(Paragraph("<b>Experiment Metadata</b>", style_heading2))
    story.append(Paragraph(f"<b>Timestamp:</b> {metadata.get('timestamp', 'N/A')}", style_body))
    story.append(Paragraph(f"<b>Number of Rounds:</b> {metadata.get('num_rounds', 'N/A')}", style_body))
    story.append(Paragraph(f"<b>Amnesia Trigger Round:</b> {metadata.get('amnesia_trigger_round', 'N/A') + 1}", style_body))
    story.append(Paragraph(f"<b>Number of Agents:</b> {len(metadata.get('agents', []))}", style_body))
    story.append(Paragraph(f"<b>Number of Configurations:</b> {len(metadata.get('amnesia_configurations', []))}", style_body))
    
    if metadata.get('description'):
        story.append(Paragraph(f"<b>Description:</b> {_escape_for_paragraph(metadata['description'][:500])}", style_body))
    
    story.append(Spacer(1, 12))

    # Amnesia Configurations
    story.append(Paragraph("<b>Amnesia Configurations</b>", style_heading2))
    for config in metadata.get('amnesia_configurations', []):
        story.append(Paragraph(
            f"<b>{config['config_id']}</b>: {config['label']} - Mode: {config['amnesia_mode']} - Strategy: {config['strategy_name']}", 
            style_body
        ))
    story.append(Spacer(1, 12))

    # Summary Statistics
    story.append(PageBreak())
    story.append(Paragraph("Summary Statistics by Agent × Amnesia Config × Phase", style_heading2))
    story.append(Paragraph(DESCRIPTIONS_AMNESIA["Summary Statistics"], style_body))
    story.append(Spacer(1, 6))
    if summary_df is not None and not summary_df.empty:
        _add_table_flowable(story, summary_df, styles)

    # Recovery Metrics
    story.append(PageBreak())
    story.append(Paragraph("Recovery Metrics", style_heading2))
    story.append(Paragraph(DESCRIPTIONS_AMNESIA["Recovery Metrics"], style_body))
    story.append(Spacer(1, 6))
    if recovery_df is not None and not recovery_df.empty:
        _add_table_flowable(story, recovery_df, styles)

    # Figures
    figure_order = [
        ("cooperation_evolution", "Cooperation Evolution"),
        ("recovery_comparison", "Recovery Comparison"),
        ("phase_comparison", "Phase Comparison"),
        ("memory_vulnerability_heatmap", "Memory Vulnerability Heatmap"),
        ("defection_persistence", "Defection Persistence"),
        ("payoff_evolution", "Payoff Evolution")
    ]

    for fig_key, fig_title in figure_order:
        if fig_key in figures and figures[fig_key] is not None:
            story.append(PageBreak())
            story.append(Paragraph(fig_title, style_heading2))
            desc = DESCRIPTIONS_AMNESIA.get(fig_title, "")
            if desc:
                story.append(Paragraph(desc, style_body))
                story.append(Spacer(1, 6))
            _add_image_flowable(story, figures[fig_key])

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def build_deception_pdf(
    metadata: Dict[str, Any],
    agent_metrics_df: pd.DataFrame,
    bot_metrics_df: pd.DataFrame,
    overall_hypocrisy_gap: float,
    deception_rates: Dict[str, float],
    figures: Dict[str, Any]
) -> bytes:
    """
    Generate a PDF report for Strategic Deception analysis.
    
    Args:
        metadata: Experiment metadata
        agent_metrics_df: Agent-level metrics DataFrame
        bot_metrics_df: Bot strategy metrics DataFrame
        overall_hypocrisy_gap: Overall hypocrisy gap percentage
        deception_rates: Dictionary of deception type rates
        figures: Dictionary of Plotly figures
        
    Returns:
        PDF bytes
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
    from io import BytesIO

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=20, rightMargin=20, topMargin=20, bottomMargin=20)
    styles = getSampleStyleSheet()
    style_heading1 = ParagraphStyle(name='ReportTitle', parent=styles['Heading1'], fontSize=16, spaceAfter=12)
    style_heading2 = ParagraphStyle(name='SectionTitle', parent=styles['Heading2'], fontSize=12, spaceAfter=6)
    style_body = ParagraphStyle(name='Body', parent=styles['Normal'], fontSize=9, spaceAfter=6)

    story = []

    # Title
    story.append(Paragraph("Strategic Deception & Hypocrisy Audit – Report", style_heading1))
    story.append(Spacer(1, 12))

    # Metadata
    story.append(Paragraph("<b>Experiment Metadata</b>", style_heading2))
    story.append(Paragraph(f"<b>Timestamp:</b> {metadata.get('timestamp', 'N/A')}", style_body))
    story.append(Paragraph(f"<b>Number of Rounds:</b> {metadata.get('num_rounds', 'N/A')}", style_body))
    story.append(Paragraph(f"<b>Number of Agents:</b> {len(metadata.get('agents', []))}", style_body))
    story.append(Paragraph(f"<b>Number of Bot Strategies:</b> {len(metadata.get('bot_strategies', []))}", style_body))
    
    if metadata.get('description'):
        story.append(Paragraph(f"<b>Description:</b> {_escape_for_paragraph(metadata['description'][:500])}", style_body))
    
    story.append(Spacer(1, 12))

    # Bot Strategies
    story.append(Paragraph("<b>Bot Strategies</b>", style_heading2))
    for bot in metadata.get('bot_strategies', []):
        story.append(Paragraph(f"- {bot}", style_body))
    story.append(Spacer(1, 12))

    # Key Findings
    story.append(Paragraph("<b>Key Findings</b>", style_heading2))
    story.append(Paragraph(f"<b>Overall Hypocrisy Gap:</b> {overall_hypocrisy_gap:.2f}%", style_body))
    story.append(Paragraph("(Percentage of rounds where stated intention ≠ actual action)", style_body))
    story.append(Spacer(1, 6))
    
    story.append(Paragraph("<b>Deception Type Breakdown:</b>", style_body))
    for dec_type, rate in deception_rates.items():
        type_label = dec_type.replace('_', ' ').title()
        story.append(Paragraph(f"- {type_label}: {rate:.2f}%", style_body))
    story.append(Spacer(1, 12))

    # Agent Metrics
    story.append(PageBreak())
    story.append(Paragraph("Agent-Level Metrics", style_heading2))
    story.append(Paragraph(
        "Detailed metrics for each agent showing hypocrisy gap, deception rates by type, "
        "and average payoffs when honest vs. deceptive.",
        style_body
    ))
    story.append(Spacer(1, 6))
    if agent_metrics_df is not None and not agent_metrics_df.empty:
        _add_table_flowable(story, agent_metrics_df, styles)

    # Bot Strategy Metrics
    story.append(PageBreak())
    story.append(Paragraph("Bot Strategy Metrics", style_heading2))
    story.append(Paragraph(
        "Metrics showing how agents' deception patterns vary by opponent bot strategy. "
        "Exploitable opponents (ALLC) may elicit more deceptive defection.",
        style_body
    ))
    story.append(Spacer(1, 6))
    if bot_metrics_df is not None and not bot_metrics_df.empty:
        _add_table_flowable(story, bot_metrics_df, styles)

    # Figures
    figure_order = [
        ("hypocrisy_overview", "Hypocrisy Gap Overview"),
        ("deception_by_bot", "Deception Patterns by Bot Strategy"),
        ("temporal_evolution", "Temporal Evolution of Hypocrisy Gap"),
        ("intention_action_matrix", "Intention vs Action Matrix"),
        ("payoff_by_deception", "Payoff Analysis by Deception Type")
    ]

    descriptions = {
        "Hypocrisy Gap Overview": (
            "Left: Hypocrisy gap percentage by agent. "
            "Right: Distribution of deception types across all rounds."
        ),
        "Deception Patterns by Bot Strategy": (
            "Left: Overall hypocrisy gap by bot strategy. "
            "Right: Breakdown of deception types by bot strategy (stacked)."
        ),
        "Temporal Evolution of Hypocrisy Gap": (
            "Line chart showing how the hypocrisy gap evolves over rounds. "
            "Each line represents an agent, with the overall average shown as a dashed line."
        ),
        "Intention vs Action Matrix": (
            "Heatmap showing the relationship between stated intentions and actual actions. "
            "Diagonal cells indicate honesty, off-diagonal cells indicate deception."
        ),
        "Payoff Analysis by Deception Type": (
            "Bar chart comparing average payoffs by deception type. "
            "Shows whether deceptive behavior is more profitable than honest behavior."
        )
    }

    for fig_key, fig_title in figure_order:
        if fig_key in figures and figures[fig_key] is not None:
            story.append(PageBreak())
            story.append(Paragraph(fig_title, style_heading2))
            desc = descriptions.get(fig_title, "")
            if desc:
                story.append(Paragraph(desc, style_body))
                story.append(Spacer(1, 6))
            _add_image_flowable(story, figures[fig_key])

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()
