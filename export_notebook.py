"""
Export NEWDATAANALYSIS.ipynb to HTML with all Plotly figures properly embedded.

Usage:
    python export_notebook.py

This script:
1. Reads the notebook
2. Injects Plotly renderer config so figures embed as full HTML in the output
3. Executes the notebook
4. Converts to a self-contained HTML file with all interactive plots
"""

import nbformat
from nbconvert import HTMLExporter
from nbconvert.preprocessors import ExecutePreprocessor
import copy
import sys
import os

NOTEBOOK_PATH = "NEWDATAANALYSIS.ipynb"
OUTPUT_HTML = "V10NEWDATAANALYSIS.html"

def main():
    print(f"Reading {NOTEBOOK_PATH}...")
    with open(NOTEBOOK_PATH, "r", encoding="utf-8") as f:
        nb = nbformat.read(f, as_version=4)

    # Work on a copy so we don't modify the original
    nb_copy = copy.deepcopy(nb)

    # --- Inject Plotly renderer setup into the first code cell ---
    plotly_setup = (
        "# === AUTO-INJECTED FOR HTML EXPORT ===\n"
        "import plotly.io as pio\n"
        "pio.renderers.default = 'notebook'\n"
        "pio.templates.default = 'plotly_dark'\n"
        "# === END AUTO-INJECTED ===\n\n"
    )

    # Find the first code cell and prepend the Plotly config
    for cell in nb_copy.cells:
        if cell.cell_type == "code":
            if "pio.renderers.default" not in cell.source:
                cell.source = plotly_setup + cell.source
            break

    # --- Execute the notebook ---
    print("Executing notebook (this may take a while)...")
    ep = ExecutePreprocessor(
        timeout=-1,  # No timeout
        kernel_name="python3",
    )

    try:
        ep.preprocess(nb_copy, {"metadata": {"path": os.path.dirname(os.path.abspath(NOTEBOOK_PATH)) or "."}})
        print("Execution completed successfully!")
    except Exception as e:
        print(f"WARNING: Execution error: {e}")
        print("Continuing with partial output...")

    # --- Convert to HTML ---
    print(f"Converting to HTML...")
    html_exporter = HTMLExporter()
    html_exporter.template_name = "classic"

    # Embed everything (images, etc.) in the HTML file
    html_exporter.exclude_input = False
    html_exporter.exclude_output = False

    (body, resources) = html_exporter.from_notebook_node(nb_copy)

    # --- Inject Plotly.js CDN, page CSS, and Plotly dark-background patch ---
    plotly_cdn = '<script src="https://cdn.plot.ly/plotly-latest.min.js"></script>'
    page_css = """
<style>
    html, body {
        background-color: #fff !important;
        color: #111 !important;
    }
    #notebook-container, .container {
        background-color: #fff !important;
    }
    .rendered_html, .text_cell_render {
        color: #111 !important;
    }
</style>
"""

    plotly_force_dark_js = """
<script>
function forceDarkPlotlyBackground() {
    if (typeof Plotly === 'undefined') return;
    var plotDivs = document.querySelectorAll('.plotly-graph-div');
    plotDivs.forEach(function(div) {
        Plotly.relayout(div, {
            paper_bgcolor: '#000000',
            plot_bgcolor: '#000000',
            font: { color: '#ffffff' },
            legend: { font: { color: '#ffffff' } },
            title: { font: { color: '#ffffff' } },
            xaxis: {
                color: '#ffffff',
                gridcolor: '#444444',
                zerolinecolor: '#666666',
                title: { font: { color: '#ffffff' } },
                tickfont: { color: '#ffffff' }
            },
            yaxis: {
                color: '#ffffff',
                gridcolor: '#444444',
                zerolinecolor: '#666666',
                title: { font: { color: '#ffffff' } },
                tickfont: { color: '#ffffff' }
            }
        });
    });
}

document.addEventListener('DOMContentLoaded', function() {
    forceDarkPlotlyBackground();
    setTimeout(forceDarkPlotlyBackground, 300);
    setTimeout(forceDarkPlotlyBackground, 1000);
});
</script>
"""

    body = body.replace("</head>", f"{plotly_cdn}\n{page_css}\n{plotly_force_dark_js}\n</head>", 1)

    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(body)

    file_size_mb = os.path.getsize(OUTPUT_HTML) / (1024 * 1024)
    print(f"\n✅ Export complete: {OUTPUT_HTML} ({file_size_mb:.1f} MB)")
    print(f"   Open the file in a browser to view all interactive Plotly charts!")


if __name__ == "__main__":
    main()
