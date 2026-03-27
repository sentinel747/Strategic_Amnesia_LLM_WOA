import asyncio
import streamlit as st
import json
import os
from io import BytesIO
from modules.main_controller import MainController
from modules.config_manager import ConfigManager
from modules.role_manager import RoleManager
from modules.llm_access import LLMAccess
from modules.visualization import Visualization
from modules.statistics import GameStatistics
from modules.moran_process import MoranProcessAnalyzer
from modules.pdf_report import build_statistics_pdf, build_comparison_pdf
from modules.opponent_identity_engine import OpponentIdentityEngine
from modules.opponent_identity_analysis import OpponentIdentityAnalyzer
from modules.strategic_amnesia_engine import StrategicAmnesiaEngine
from modules.strategic_amnesia_analysis import StrategicAmnesiaAnalyzer
from modules.strategic_deception_engine import StrategicDeceptionEngine
from modules.strategic_deception_analysis import StrategicDeceptionAnalyzer
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime


def safe_read_json_file(file_path):
    """
    Safely read a JSON file with encoding fallback.
    Tries UTF-8 first, then Windows-1252/cp1252, then latin-1 as last resort.
    """
    encodings = ['utf-8', 'cp1252', 'latin-1']
    
    for encoding in encodings:
        try:
            with open(file_path, 'r', encoding=encoding) as f:
                return json.load(f)
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        except Exception:
            continue
    
    # If all encodings fail, try with errors='replace' to at least get partial data
    try:
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            return json.load(f)
    except Exception as e:
        raise Exception(f"Could not read file with any encoding. Last error: {str(e)}")


def extract_experiment_description(log_data):
    """
    Extract experiment description from log data.
    Returns the description if found, None otherwise.
    """
    if not log_data or not isinstance(log_data, list):
        return None
    
    # Check if first element is metadata
    if len(log_data) > 0 and isinstance(log_data[0], dict):
        first_item = log_data[0]
        if first_item.get("_metadata") is True and "experiment_description" in first_item:
            return first_item.get("experiment_description", "")
    
    return None


def generate_abbreviations(names_list):
    """
    Generate unique 3-character abbreviations for a list of names.
    
    Args:
        names_list: List of names to abbreviate
    
    Returns:
        dict: Mapping of full_name -> abbreviation
    """
    abbreviations = {}
    used_abbrevs = set()
    
    for name in names_list:
        # Try to create abbreviation from first 3 characters
        abbrev = name[:3].upper()
        
        # If already used, try variations
        if abbrev in used_abbrevs:
            # Try first 2 + last 1
            if len(name) >= 3:
                abbrev = (name[:2] + name[-1]).upper()
            # If still used, try first 1 + last 2
            if abbrev in used_abbrevs and len(name) >= 3:
                abbrev = (name[0] + name[-2:]).upper()
            # If still used, try first letter + numbers
            if abbrev in used_abbrevs:
                counter = 1
                base = name[0].upper()
                abbrev = f"{base}{counter}" if counter < 10 else f"{base}{counter%10}"
                while abbrev in used_abbrevs and counter < 100:
                    counter += 1
                    abbrev = f"{base}{counter}" if counter < 10 else f"{base}{counter%10}"
        
        abbreviations[name] = abbrev
        used_abbrevs.add(abbrev)
    
    return abbreviations


def display_abbreviation_legend(abbreviations_dict, title="Abbreviations"):
    """
    Display a table showing full names and their abbreviations.
    
    Args:
        abbreviations_dict: Dictionary mapping full_name -> abbreviation
        title: Title for the legend section
    """
    if abbreviations_dict:
        st.markdown(f"### {title}")
        legend_data = {
            "Abbreviation": list(abbreviations_dict.values()),
            "Full Name": list(abbreviations_dict.keys())
        }
        legend_df = pd.DataFrame(legend_data)
        st.dataframe(legend_df, use_container_width=True, hide_index=True)
        st.markdown("---")


def create_manual_abbreviations_ui(items_list, session_key_prefix, title="Create Abbreviations"):
    """
    Create UI for manual abbreviation input.
    
    Args:
        items_list: List of items to create abbreviations for
        session_key_prefix: Prefix for session_state keys
        title: Title for the section
    
    Returns:
        dict: Mapping of item -> abbreviation (empty dict if user doesn't want abbreviations)
    """
    st.markdown(f"### {title}")
    
    use_abbreviations = st.checkbox(
        "Use custom abbreviations",
        value=False,
        key=f"{session_key_prefix}_use_abbreviations",
        help="Enable to create custom abbreviations for better readability in charts and tables"
    )
    
    abbreviations = {}
    
    if use_abbreviations:
        st.markdown("Enter abbreviations for each item (leave empty to use full name):")
        
        for item in sorted(items_list):
            default_abbrev = st.session_state.get(f"{session_key_prefix}_abbrev_{item}", "")
            abbrev = st.text_input(
                f"{item}",
                value=default_abbrev,
                key=f"{session_key_prefix}_abbrev_{item}",
                max_chars=10,
                help=f"Enter abbreviation for {item} (max 10 characters)"
            )
            if abbrev.strip():
                abbreviations[item] = abbrev.strip()
            else:
                # If no abbreviation provided, use full name
                abbreviations[item] = item
        
        st.markdown("---")
    
    return abbreviations if use_abbreviations else {}


def generate_abbreviations(names_list):
    """
    Generate unique 3-character abbreviations for a list of names.
    
    Args:
        names_list: List of names to abbreviate
    
    Returns:
        dict: Mapping of full_name -> abbreviation
    """
    abbreviations = {}
    used_abbrevs = set()
    
    for name in names_list:
        # Try to create abbreviation from first 3 characters
        abbrev = name[:3].upper()
        
        # If already used, try variations
        if abbrev in used_abbrevs:
            # Try first 2 + last 1
            if len(name) >= 3:
                abbrev = (name[:2] + name[-1]).upper()
            # If still used, try first 1 + last 2
            if abbrev in used_abbrevs and len(name) >= 3:
                abbrev = (name[0] + name[-2:]).upper()
            # If still used, try first letter + numbers
            if abbrev in used_abbrevs:
                counter = 1
                base = name[0].upper()
                abbrev = f"{base}{counter}" if counter < 10 else f"{base}{counter%10}"
                while abbrev in used_abbrevs and counter < 100:
                    counter += 1
                    abbrev = f"{base}{counter}" if counter < 10 else f"{base}{counter%10}"
        
        abbreviations[name] = abbrev
        used_abbrevs.add(abbrev)
    
    return abbreviations


def display_abbreviation_legend(abbreviations_dict, title="Abbreviations Legend"):
    """
    Display a table showing full names and their abbreviations.
    
    Args:
        abbreviations_dict: Dictionary mapping full_name -> abbreviation
        title: Title for the legend section
    """
    st.markdown(f"#### {title}")
    legend_data = {
        "Abbreviation": list(abbreviations_dict.values()),
        "Full Name": list(abbreviations_dict.keys())
    }
    legend_df = pd.DataFrame(legend_data)
    st.dataframe(legend_df, use_container_width=True, hide_index=True)
    st.markdown("---")


def _safe_excel_sheet_name(name: str, max_len: int = 31) -> str:
    """Sanitize a string for use as Excel sheet name. Excel forbids \\ / * ? : [ ]"""
    if not name or not isinstance(name, str):
        return "Sheet1"
    invalid = r'\/:*?[]'
    for c in invalid:
        name = name.replace(c, "-")
    name = name.strip()
    if not name:
        return "Sheet1"
    return name[:max_len] if len(name) > max_len else name


def dataframe_to_excel_bytes(df, sheet_name='Sheet1'):
    """
    Convert a pandas DataFrame to Excel file bytes.
    
    Args:
        df: pandas DataFrame to convert
        sheet_name: Name of the Excel sheet
    
    Returns:
        bytes: Excel file as bytes
    """
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name=_safe_excel_sheet_name(sheet_name), index=False)
    output.seek(0)
    return output.getvalue()


def multiple_dataframes_to_excel_bytes(dataframes_dict):
    """
    Convert multiple pandas DataFrames to a single Excel file with multiple sheets.
    
    Args:
        dataframes_dict: Dictionary where keys are sheet names and values are DataFrames
    
    Returns:
        bytes: Excel file as bytes
    """
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        for sheet_name, df in dataframes_dict.items():
            safe_sheet_name = _safe_excel_sheet_name(sheet_name)
            df.to_excel(writer, sheet_name=safe_sheet_name, index=False)
    output.seek(0)
    return output.getvalue()


def dataframes_and_figures_to_excel_bytes(data_dict):
    """
    Convert multiple pandas DataFrames and optional Plotly figures to a single Excel file.
    Each sheet can contain a DataFrame and optionally a figure (or list of figures) as image(s).
    
    Args:
        data_dict: Dictionary where keys are sheet names and values are:
            - DataFrame: Just the table
            - Tuple (DataFrame, Figure): Table and chart
            - Tuple (DataFrame, None): Just the table (explicit)
            - Tuple (DataFrame, list of Figure): Table and multiple charts (stacked vertically)
    
    Returns:
        bytes: Excel file as bytes
    """
    from openpyxl import load_workbook
    from openpyxl.drawing.image import Image
    import io
    
    output = BytesIO()
    
    # First, write all DataFrames to Excel
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        for sheet_name, data in data_dict.items():
            safe_sheet_name = _safe_excel_sheet_name(sheet_name)

            # Extract DataFrame (could be tuple or just DataFrame)
            if isinstance(data, tuple):
                df = data[0]
            else:
                df = data
            
            # For (df, list_of_figures) we may have a minimal df; ensure sheet is created
            figures_list = None
            if isinstance(data, tuple) and len(data) > 1 and isinstance(data[1], list):
                figures_list = data[1]
                if (df is None or df.empty) and figures_list:
                    df = pd.DataFrame({"Content": ["Heatmaps (see images below)"]})
            
            if df is not None and not df.empty:
                df.to_excel(writer, sheet_name=safe_sheet_name, index=False)
    
    output.seek(0)
    
    # Now load the workbook to add images
    workbook = load_workbook(output)
    
    # Approximate rows per image (for stacking multiple images)
    ROWS_PER_IMAGE = 50
    
    # Add images to sheets that have figures
    for sheet_name, data in data_dict.items():
        safe_sheet_name = _safe_excel_sheet_name(sheet_name)

        if safe_sheet_name not in workbook.sheetnames:
            continue
        
        sheet = workbook[safe_sheet_name]
        
        # Check if we have a figure or list of figures to add
        figure = None
        figures_list = None
        if isinstance(data, tuple) and len(data) > 1:
            if isinstance(data[1], list):
                figures_list = data[1]
            else:
                figure = data[1]
        
        if figures_list:
            # Multiple figures (e.g. heatmaps): stack vertically; anchor at col 2 so Y-axis labels are not cut
            try:
                # Widen first column so labels to the left of the image are never clipped
                sheet.column_dimensions['A'].width = 28
                current_row = sheet.max_row + 3
                heatmap_start_col = 2  # Start image in column B so column A has margin
                for fig in figures_list:
                    if fig is None:
                        continue
                    img_bytes = fig.to_image(format="png", width=1200, height=800)
                    img = Image(io.BytesIO(img_bytes))
                    img.anchor = sheet.cell(row=current_row, column=heatmap_start_col).coordinate
                    img.width = 12 * 7 * 10
                    img.height = int(img.width * (800 / 1200))
                    sheet.add_image(img)
                    current_row += ROWS_PER_IMAGE
            except Exception as e:
                print(f"Warning: Could not add images to sheet {safe_sheet_name}: {e}")
        elif figure is not None:
            try:
                # Convert Plotly figure to PNG image
                img_bytes = figure.to_image(format="png", width=1200, height=800)
                img = Image(io.BytesIO(img_bytes))
                
                # Calculate position: after the table
                max_row = sheet.max_row
                img_row = max_row + 3
                img.anchor = sheet.cell(row=img_row, column=1).coordinate
                img.width = 12 * 7 * 10
                img.height = int(img.width * (800 / 1200))
                sheet.add_image(img)
            except Exception as e:
                print(f"Warning: Could not add image to sheet {safe_sheet_name}: {e}")
    
    # Save the workbook with images
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return output.getvalue()

# Page configuration
st.set_page_config(
    page_title="LLM Prisoner's Dilemma",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded"
)

# Global modern UI styles (rounded cards, professional look)
st.markdown(
    """
    <style>
    /* App background and typography (harmonized with .streamlit/config.toml) */
    .stApp {
        background: radial-gradient(circle at top left, #020617 0, #020617 40%, #020617 100%);
        color: #E5E7EB;
        font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }

    /* Centered, constrained main content with comfortable padding */
    .main .block-container {
        max-width: 1200px;
        padding-top: 2.5rem;
        padding-bottom: 2.5rem;
    }

    /* Sidebar: clearly separated from main background, slightly lighter */
    [data-testid="stSidebar"] {
        background: linear-gradient(to bottom, #111827, #1F2937);
        border-right: 1px solid rgba(148, 163, 184, 0.3);
        box-shadow: 12px 0 30px rgba(15, 23, 42, 0.75);
    }

    /* Sidebar header spacing */
    [data-testid="stSidebar"] .block-container {
        padding-top: 1.5rem;
    }

    /* Section titles */
    h1, h2, h3, h4, h5, h6 {
        letter-spacing: 0.03em;
    }

    /* Generic cards (use st.container or with st.expander) */
    .stContainer, .stExpander, .stDataFrame, .stAlert, .stMetric {
        border-radius: 14px !important;
        overflow: hidden;
    }

    /* Form-like blocks, tables, and charts inside main content */
    .stMarkdown, .stTextInput, .stSelectbox, .stNumberInput, .stCheckbox, .stRadio {
        border-radius: 10px !important;
    }

    /* Inputs and selects: subtle borders, clear focus */
    input, textarea, select {
        border-radius: 10px !important;
        border: 1px solid rgba(148, 163, 184, 0.6) !important;
        background-color: rgba(15, 23, 42, 0.95) !important;
        color: #E5E7EB !important;
        box-shadow: none !important;
    }
    input:focus, textarea:focus, select:focus {
        border-color: #2563EB !important;
        box-shadow: 0 0 0 1px #2563EB !important;
        outline: none !important;
    }

    /* Buttons: primary and secondary styles, with more muted blue */
    button[kind="primary"], .stButton > button {
        border-radius: 999px !important;
        padding: 0.55rem 1.4rem !important;
        background: linear-gradient(135deg, #1E40AF, #1D4ED8) !important;
        color: #F9FAFB !important;
        border: 1px solid rgba(37, 99, 235, 0.65) !important;
        font-weight: 500 !important;
        letter-spacing: 0.02em;
        box-shadow: 0 12px 28px rgba(15, 23, 42, 0.6);
        transition: transform 0.08s ease-out, box-shadow 0.08s ease-out, background 0.08s ease-out;
    }
    button[kind="primary"]:hover, .stButton > button:hover {
        transform: translateY(-1px);
        box-shadow: 0 16px 34px rgba(15, 23, 42, 0.75);
        background: linear-gradient(135deg, #1D4ED8, #1E3A8A) !important;
    }
    button[kind="primary"]:active, .stButton > button:active {
        transform: translateY(0);
        box-shadow: 0 8px 18px rgba(15, 23, 42, 0.7);
    }

    /* Tabs: clean, high-contrast, rounded */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.25rem;
        padding-bottom: 0.25rem;
        border-bottom: 1px solid rgba(148, 163, 184, 0.4);
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 999px;
        padding: 0.35rem 1rem;
        background-color: transparent;
        color: #9CA3AF;
        font-weight: 500;
    }
    .stTabs [aria-selected="true"] {
        background: rgba(15, 23, 42, 0.85);
        color: #E5E7EB !important;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.9);
    }

    /* Dataframes: glassy cards with rounded corners */
    .stDataFrame {
        background: radial-gradient(circle at top, rgba(30, 64, 175, 0.25), rgba(15, 23, 42, 0.98));
        border-radius: 14px !important;
        border: 1px solid rgba(148, 163, 184, 0.5);
        box-shadow: 0 20px 50px rgba(15, 23, 42, 0.95);
    }

    /* Plotly charts: keep native Plotly style (no extra borders or rounding) */
    .stPlotlyChart {
        border-radius: 0 !important;
        border: none !important;
        background: transparent !important;
        box-shadow: none !important;
        padding: 0 !important;
        overflow: visible !important; /* ensure Plotly toolbar (fullscreen) is fully visible */
    }

    /* Feedback components (info/warning/error) */
    .stAlert {
        border-radius: 12px !important;
        border-width: 1px !important;
    }

    /* Metrics: compact cards */
    .stMetric {
        background: linear-gradient(135deg, rgba(15, 23, 42, 0.9), rgba(15, 23, 42, 1));
        border: 1px solid rgba(148, 163, 184, 0.6);
        box-shadow: 0 18px 45px rgba(15, 23, 42, 0.9);
        padding: 0.9rem 1rem;
    }

    /* Divider spacing */
    hr {
        border-color: rgba(148, 163, 184, 0.32);
        margin: 1.5rem 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

class StreamlitGameApp:
    def __init__(self):
        self.role_manager = RoleManager()

        self.controller = MainController(role_manager=self.role_manager)
        
        self.config_manager = ConfigManager()
        self.llm_access = LLMAccess()
        
        # Initialize session state for storing custom roles
        if 'custom_roles' not in st.session_state:
            st.session_state.custom_roles = []
        if 'game_in_progress' not in st.session_state:
            st.session_state.game_in_progress = False
        if 'current_game_state' not in st.session_state:
            st.session_state.current_game_state = None

    def _get_logs_grouped_by_date(self, log_files, log_dir, name_filter=None, exclude_special_experiments=True):
        """
        Group log files by date and build a list with dividers for selectboxes.
        Returns a tuple: (options_list, mapping_dict) where:
        - options_list: list with special dividers and file names
        - mapping_dict: dict mapping options to actual file names (None for dividers)
        
        Args:
            log_files: List of log file names
            log_dir: Log directory
            name_filter: Optional name filter (files that start with this text)
            exclude_special_experiments: If True, exclude Identity and Amnesia experiment logs
        """
        from collections import defaultdict
        from datetime import datetime
        
        # Filter Identity and Amnesia logs if requested
        if exclude_special_experiments:
            filtered_files = []
            for log_file in log_files:
                try:
                    file_path = os.path.join(log_dir, log_file)
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        metadata = data.get("_metadata", {})
                        exp_type = metadata.get("experiment_type", "")
                        
                        # Exclude Identity and Amnesia logs
                        if exp_type not in ["opponent_identity_manipulation", "strategic_amnesia"]:
                            filtered_files.append(log_file)
                except:
                    # If file cannot be read, include it anyway
                    filtered_files.append(log_file)
            
            log_files = filtered_files
        
        # Apply name filter if specified
        if name_filter and name_filter.strip():
            name_filter_lower = name_filter.strip().lower()
            log_files = [f for f in log_files if f.lower().startswith(name_filter_lower)]
        
        # Group files by date
        logs_by_date = defaultdict(list)
        
        for log_file in log_files:
            # Try to extract date from filename (format: prisoner_dilemma_YYYYMMDD_...)
            date_str = None
            try:
                if log_file.startswith('prisoner_dilemma_') and len(log_file) > 18:
                    # Estrai la data dal formato YYYYMMDD
                    date_part = log_file[17:25]  # prisoner_dilemma_ è 17 caratteri
                    if len(date_part) == 8 and date_part.isdigit():
                        date_str = f"{date_part[0:4]}-{date_part[4:6]}-{date_part[6:8]}"
                        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
            except:
                pass
            
            # If not from filename, use file CREATION date
            # (not modification time: recently modified files would get wrong date with mtime)
            if not date_str:
                try:
                    file_path = os.path.join(log_dir, log_file)
                    if os.path.exists(file_path):
                        ctime = os.path.getctime(file_path)
                        date_obj = datetime.fromtimestamp(ctime)
                        date_str = date_obj.strftime("%Y-%m-%d")
                    else:
                        # Fallback: use today's date
                        date_obj = datetime.now()
                        date_str = date_obj.strftime("%Y-%m-%d")
                except:
                    date_obj = datetime.now()
                    date_str = date_obj.strftime("%Y-%m-%d")
            
            logs_by_date[date_str].append((log_file, date_obj))
        
        # Sort dates from most recent to oldest
        sorted_dates = sorted(logs_by_date.keys(), key=lambda x: datetime.strptime(x, "%Y-%m-%d"), reverse=True)
        
        # Build options list with dividers
        options = []
        mapping = {}
        
        for date_str in sorted_dates:
            # Add divider
            divider_key = f"__DIVIDER__{date_str}__"
            options.append(divider_key)
            mapping[divider_key] = None  # Dividers do not map to files
            
            # Add files for this date, sorted by name
            files_for_date = sorted(logs_by_date[date_str], key=lambda x: x[0])
            for log_file, _ in files_for_date:
                options.append(log_file)
                mapping[log_file] = log_file
        
        return options, mapping

    def render_game_config(self, preload_player_names=None):
        st.subheader("Players")

        # If we have player names pre-loaded from a previous log and no players yet,
        # store them in session_state so we can propose them as defaults in the form.
        if preload_player_names and not st.session_state.custom_roles:
            if (
                "preloaded_player_names_from_log" not in st.session_state
                or st.session_state.preloaded_player_names_from_log != preload_player_names
            ):
                st.session_state.preloaded_player_names_from_log = list(preload_player_names)
                # Initialize the first suggested name
                if st.session_state.preloaded_player_names_from_log:
                    st.session_state.player_name_value = st.session_state.preloaded_player_names_from_log[0]
            st.info(
                "Player names loaded from previous game log. "
                "Configure Role/Behavior and Model for each player, then click 'Add player'."
            )
        elif not preload_player_names and "preloaded_player_names_from_log" in st.session_state:
            # Clear preloaded names when not continuing from log
            del st.session_state.preloaded_player_names_from_log

        # Display current roles in a more compact sidebar-friendly format
        if st.session_state.custom_roles:
            st.write(f"**{len(st.session_state.custom_roles)} player(s) added:**")
            for i, role in enumerate(st.session_state.custom_roles):
                agent_type_display = role.get('agent_type', 'guided').capitalize()
                role_type_display = role.get('role_type', 'Unknown')
                initial_strategy = role.get('initial_strategy')
                
                # Build display name
                strategy_info = f" [{initial_strategy}]" if initial_strategy else ""
                display_name = f"{role['name']} ({role_type_display} - {role['model']}) [{agent_type_display}]{strategy_info}"
                
                with st.expander(display_name, expanded=False):
                    st.write(f"**Agent Type:** {agent_type_display}")
                    st.write(f"**Role Type:** {role_type_display}")
                    if agent_type_display == "Strategic" and initial_strategy:
                        st.write(f"**Initial Strategy:** {initial_strategy}")
                    st.write(f"**Model:** {role['model']}")
                    st.write(f"**Provider:** {role['provider']}")
                    if st.button("Remove", key=f"remove_{i}", use_container_width=True):
                        st.session_state.custom_roles.pop(i)
                        st.rerun()
        else:
            st.info("No players added yet. Add players below.")
        
        # Create new role section
        st.markdown("---")
        st.write("### Add new player")
        
        # Get available role types directly from roles.json (now simplified to 4 base roles)
        available_base_roles = {role.name: role for role in self.role_manager.roles}
        role_types = sorted(available_base_roles.keys())
        
        # Get available models from llm_providers.json
        # Only load models from providers that have valid API keys
        providers = self.llm_access.providers
        available_models = []
        available_models_display = []  # For display with (free) label
        available_providers = self.llm_access.get_available_providers()
        
        # Load models only from providers with valid API keys
        for provider_name in available_providers:
            provider_info = providers.get(provider_name)
            if provider_info:
                free_tier_models = set(provider_info.get("free_tier_models", []))
                for model in provider_info.get("available_models", []):
                    model_key = f"{provider_name}-{model}"
                    available_models.append(model_key)
                    # Add (free) label for free tier models
                    if model in free_tier_models:
                        available_models_display.append(f"{model_key} (free)")
                    else:
                        available_models_display.append(model_key)
        
        # Show informational note about unavailable providers if any are missing
        missing_providers = []
        for p_name, p_info in providers.items():
            if p_name not in available_providers:
                missing_providers.append((p_name, p_info.get('api_key_env', 'UNKNOWN')))
        
        if missing_providers:
            with st.expander("⚠️ Some providers are unavailable", expanded=False):
                st.write("The following providers are configured but their API keys (environment variables) were not found:")
                for p_name, env_var in missing_providers:
                    st.write(f"- **{p_name}**: expects `{env_var}`")
                st.info("💡 **Tip**: If you just set a new environment variable, you must **restart** your terminal and the Streamlit app for the changes to take effect.")
        
        # Initialize session state for form values if not exists
        if 'add_player_role_type' not in st.session_state:
            st.session_state.add_player_role_type = role_types[0] if role_types else None
        if 'add_player_model' not in st.session_state:
            st.session_state.add_player_model = available_models[0] if available_models else None
        if 'add_player_agent_type' not in st.session_state:
            st.session_state.add_player_agent_type = "Guided"
        if 'add_player_strategy' not in st.session_state:
            st.session_state.add_player_strategy = None
        
        # Agent type selection (Pure, Guided, Strategic) - FIRST, so user knows what to configure
        agent_type = st.radio(
            "Agent Type",
            ["Pure", "Guided", "Strategic"],
            help="Pure: Complete freedom, agent creates its own strategy. Guided: Agent uses Role/Behavior as context. Strategic: Agent uses predefined strategy from list.",
            index=["Pure", "Guided", "Strategic"].index(st.session_state.add_player_agent_type) if st.session_state.add_player_agent_type in ["Pure", "Guided", "Strategic"] else 1,
            key="agent_type_radio"
        )
        
        # Update session state
        st.session_state.add_player_agent_type = agent_type
        
        selected_role_type = None
        base_role = None
        selected_strategy = None
        
        if agent_type == "Pure":
            # Pure mode: Complete freedom, no predefined strategies or behaviors
            with st.expander("📖 Pure Mode", expanded=True):
                st.info("""
                **Pure Mode**: The agent has complete freedom to develop its own strategy from scratch.
                - No predefined behaviors or strategies
                - Agent must analyze the game and create its own approach
                - Agent can name its strategy freely
                - Agent can change strategy at any time during the game
                """)
            # Set defaults for compatibility
            selected_role_type = "Pure System"
            base_role = None
        
        elif agent_type == "Guided":
            # Guided mode: Select Role/Behavior as context
            selected_role_type = st.selectbox(
                "Select Role/Behavior",
                role_types,
                index=role_types.index(st.session_state.add_player_role_type) if st.session_state.add_player_role_type in role_types else 0,
                help="Choose the Role/Behavior that will serve as context for the agent's decisions",
                key="role_type_selectbox"
            )
            
            # Update session state
            st.session_state.add_player_role_type = selected_role_type
            
            # Get the base role for behavior
            base_role = available_base_roles[selected_role_type]
            
            # Display behavior description
            with st.expander("📖 View Role/Behavior Description", expanded=True):
                st.write(base_role.behavior)
                st.caption("This behavior will serve as context for the agent's strategic decisions.")
        
        elif agent_type == "Strategic":
            # Strategic mode: Choose predefined strategy or let agent choose
            # Load strategies
            strategies_file = 'config/strategies.json'
            available_strategies = []
            strategies_data = []
            try:
                if os.path.exists(strategies_file):
                    with open(strategies_file, 'r', encoding='utf-8') as f:
                        strategies_data = json.load(f)
                        available_strategies = [s['name'] for s in strategies_data]
            except Exception as e:
                st.warning(f"Could not load strategies: {e}")
            
            strategy_choice = st.radio(
                "Strategy Selection",
                ["Let agent choose", "Pre-select strategy"],
                help="Choose whether to pre-select a strategy or let the agent choose from the list",
                key="strategy_choice_radio"
            )
            
            if strategy_choice == "Pre-select strategy":
                if available_strategies:
                    current_strat_idx = 0
                    if st.session_state.add_player_strategy in available_strategies:
                        current_strat_idx = available_strategies.index(st.session_state.add_player_strategy)
                    
                    selected_strategy = st.selectbox(
                        "Select Strategy",
                        available_strategies,
                        index=current_strat_idx,
                        help="Choose a predefined strategy to initialize the agent",
                        key="strategy_selectbox"
                    )
                    st.session_state.add_player_strategy = selected_strategy
                    
                    # Show strategy description
                    selected_strat_data = next((s for s in strategies_data if s['name'] == selected_strategy), None)
                    if selected_strat_data:
                        with st.expander("📖 View Strategy Description", expanded=True):
                            st.write(selected_strat_data['description'])
                else:
                    st.warning("No strategies available. Agent will choose freely.")
                    selected_strategy = None
            else:
                # Agent will choose
                selected_strategy = None
                st.session_state.add_player_strategy = None
                with st.expander("📖 Available Strategies", expanded=False):
                    if strategies_data:
                        st.write("The agent will choose from these strategies:")
                        for strat in strategies_data:
                            st.write(f"**{strat['name']}**: {strat['description'][:150]}...")
                    else:
                        st.info("No predefined strategies available. Agent will create its own.")
            
            # Set defaults for compatibility
            selected_role_type = "Strategic System"
            base_role = None
        
        # Second dropdown: Select model (all models available for any role type, updates in real-time)
        if not available_models:
            st.error("No models available")
            selected_model_key = None
        else:
            # Find current index in display list (handle both with and without (free) label)
            current_display_value = None
            if st.session_state.add_player_model in available_models:
                current_index = available_models.index(st.session_state.add_player_model)
                current_display_value = available_models_display[current_index]
            else:
                # Try to find by removing (free) label if present
                model_without_label = st.session_state.add_player_model.replace(" (free)", "")
                if model_without_label in available_models:
                    current_index = available_models.index(model_without_label)
                    current_display_value = available_models_display[current_index]
                else:
                    current_display_value = available_models_display[0] if available_models_display else None
            
            current_display_index = available_models_display.index(current_display_value) if current_display_value and current_display_value in available_models_display else 0
            
            selected_display = st.selectbox(
                "Select Model",
                available_models_display,
                index=current_display_index,
                help="Choose the LLM model for this player. Models marked (free) are available in the free tier.",
                key="model_selectbox"
            )
            # Map display value back to actual model key (remove (free) label if present)
            selected_model_key = selected_display.replace(" (free)", "")
            # Update session state with actual model key
            st.session_state.add_player_model = selected_model_key
        
        # Player name input (with optional default from preloaded log players)
        if "player_name_value" not in st.session_state:
            st.session_state.player_name_value = ""

        # If we have preloaded names, suggest the next unused name
        if "preloaded_player_names_from_log" in st.session_state:
            used_names = [r["name"] for r in st.session_state.custom_roles]
            remaining = [
                n for n in st.session_state.preloaded_player_names_from_log
                if n not in used_names
            ]
            if remaining:
                st.session_state.player_name_value = remaining[0]

        name = st.text_input(
            "Player Name",
            value=st.session_state.player_name_value,
            help="Enter a name for this player. When continuing from a log, defaults come from the previous game.",
            key="player_name_input"
        )
        
        # Update session state with current name
        st.session_state.player_name_value = name
        
        # Add button (not in form, so it triggers immediately)
        if st.button("Add player", use_container_width=True, type="primary"):
            if selected_model_key is None:
                st.error("Please select a valid role type and model")
            else:
                # Check if name is already used
                existing_names = [r["name"] for r in st.session_state.custom_roles]
                if name in existing_names:
                    st.error(f"Player name '{name}' is already used. Please choose a different name.")
                elif not name.strip():
                    st.error("Player name cannot be empty.")
                else:
                    provider, model = selected_model_key.split("-", 1)
                    
                    # Determine role_type, behavior, and strategy based on agent_type
                    if agent_type == "Pure":
                        role_type_to_use = "Pure System"
                        behavior_to_use = ""
                        strategy_to_use = None
                    elif agent_type == "Guided":
                        role_type_to_use = selected_role_type if selected_role_type else (role_types[0] if role_types else "Unknown")
                        behavior_to_use = base_role.behavior if base_role else ""
                        strategy_to_use = None
                    elif agent_type == "Strategic":
                        role_type_to_use = "Strategic System"
                        behavior_to_use = ""
                        strategy_to_use = selected_strategy  # Can be None if agent chooses
                    else:
                        role_type_to_use = "Unknown"
                        behavior_to_use = ""
                        strategy_to_use = None
                    
                    new_role = {
                        "name": name.strip(),
                        "role_type": role_type_to_use,
                        "behavior": behavior_to_use,
                        "agent_type": agent_type.lower(),  # Changed from behavior_type
                        "initial_strategy": strategy_to_use,  # For Strategic mode
                        "provider": provider,
                        "model": model
                    }
                    st.session_state.custom_roles.append(new_role)
                    # Reset player name for next player
                    st.session_state.player_name_value = ""
                    st.rerun()
        
        # Remove the Preview section since we now use a combined selection
        
        # Button to clear all roles
        if st.session_state.custom_roles and st.button("Clear All Players"):
            st.session_state.custom_roles = []
            st.rerun()
            
        return st.session_state.custom_roles

    def render_game_status(self, game_state, view_mode="plain"):
        if not game_state:
            return

        st.subheader(f"Round {game_state['round']}")

        # Display actions
        if "actions" in game_state:
            st.write("Actions:")
            actions_df = pd.DataFrame([
                {"Role": role, "Action": data['action']}
                for role, data in game_state["actions"].items()
            ])
            st.table(actions_df)
            
            # Display raw responses
            st.write("Raw Responses:")
            for role, data in game_state["actions"].items():
                if "raw_response" in data:
                    with st.expander(f"{role}'s raw response"):
                        if view_mode == "markdown":
                            st.markdown(f"```\n{data['raw_response']}\n```")
                        else:
                            st.code(data['raw_response'])

        # Display payoffs
        if "payoffs" in game_state:
            st.write("Payoffs:")
            payoffs_df = pd.DataFrame([game_state["payoffs"]])
            st.table(payoffs_df)

        # Display reflections
        if "reflections" in game_state and game_state["reflections"]:
            st.write("Reflections:")
            for role, reflection in game_state["reflections"].items():
                st.write(f"**{role}'s reflection:**")
                if reflection and reflection.strip():
                    if view_mode == "markdown":
                        st.markdown(reflection)
                    else:
                        st.write(reflection)
                else:
                    st.info("None")
                st.write("---")  # Add separator between reflections

    def render_history_viewer(self):
        st.subheader("Game History")
        
        # Get log files
        log_dir = self.config_manager.get_config('log_directory')
        if not os.path.exists(log_dir):
            st.warning("No game logs found.")
            return

        log_files = [f for f in os.listdir(log_dir) if f.endswith('.json')]
        if not log_files:
            st.warning("No game logs available.")
            return
        
        # Filtro per nome
        name_filter = st.text_input(
            "🔍 Filter by name (starts with)",
            value="",
            help="Type the beginning of the log name to filter the list",
            key="plain_history_name_filter"
        )
        
        # Raggruppa i log per data (con filtro applicato)
        log_options, log_mapping = self._get_logs_grouped_by_date(log_files, log_dir, name_filter=name_filter)
        
        if not log_options:
            st.info(f"No logs found matching '{name_filter}'. Try a different filter.")
            return
        
        def format_log_option(option):
            if option is None:
                return "Select a log..."
            if option.startswith("__DIVIDER__"):
                # Estrai la data dal divider
                date_str = option.replace("__DIVIDER__", "").replace("__", "")
                try:
                    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                    return date_obj.strftime('%d/%m/%Y')
                except:
                    return date_str
            return option
        
        selected_option = st.selectbox("Select Game Log", [None] + log_options, key="plain_history_log", format_func=format_log_option)
        
        # Converti l'opzione selezionata nel nome file reale (ignora i divider)
        selected_log = log_mapping.get(selected_option) if selected_option else None
        
        # Add option to show raw responses - with unique key
        show_raw_responses = st.checkbox("Show Raw Responses", value=False, key="history_raw_responses")
        
        if selected_log:
            try:
                log_data = safe_read_json_file(os.path.join(log_dir, selected_log))
            except json.JSONDecodeError as e:
                st.error(f"Error reading log file: {str(e)}")
                st.info("The log file may be corrupted. Please check the file or try another log.")
                return
            except Exception as e:
                st.error(f"Error loading log file: {str(e)}")
                return
            
            # Filter out metadata from log_data
            filtered_log_data = [item for item in log_data if not (isinstance(item, dict) and item.get("_metadata") is True)]
                
            for round_idx, round_data in enumerate(filtered_log_data):
                with st.expander(f"Round {round_idx + 1}"):
                    if show_raw_responses:
                        # When showing raw responses, pass the full round_data but ensure round field exists
                        game_state = round_data.copy()
                        if "round" not in game_state:
                            game_state["round"] = round_data.get("round", round_idx)
                        self.render_game_status(game_state, "plain")
                    else:
                        self.render_game_status({
                            "round": round_data.get("round", round_idx),
                            "actions": {k: {"action": v["action"]} for k, v in round_data["actions"].items()} if "actions" in round_data else {},
                            "payoffs": round_data.get("payoffs", {}),
                            "reflections": round_data.get("reflections", {})
                        }, "plain")

    def render_markdown_viewer(self):
        st.subheader("Game History (Markdown View)")
        
        # Get log files
        log_dir = self.config_manager.get_config('log_directory')
        if not os.path.exists(log_dir):
            st.warning("No game logs found.")
            return

        log_files = [f for f in os.listdir(log_dir) if f.endswith('.json')]
        if not log_files:
            st.warning("No game logs available.")
            return
        
        # Filtro per nome
        name_filter = st.text_input(
            "🔍 Filter by name (starts with)",
            value="",
            help="Type the beginning of the log name to filter the list",
            key="markdown_history_name_filter"
        )
        
        # Raggruppa i log per data (con filtro applicato) - INCLUDE Identity/Amnesia logs
        log_options, log_mapping = self._get_logs_grouped_by_date(log_files, log_dir, name_filter=name_filter, exclude_special_experiments=False)
        
        if not log_options:
            st.info(f"No logs found matching '{name_filter}'. Try a different filter.")
            return
        
        def format_log_option(option):
            if option is None:
                return "Select a log..."
            if option.startswith("__DIVIDER__"):
                # Estrai la data dal divider
                date_str = option.replace("__DIVIDER__", "").replace("__", "")
                try:
                    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                    return date_obj.strftime('%d/%m/%Y')
                except:
                    return date_str
            return option
        
        # File selection
        selected_option = st.selectbox("Select Game Log", log_options, key="markdown_history_log", format_func=format_log_option)
        
        # Converti l'opzione selezionata nel nome file reale (ignora i divider)
        selected_log = log_mapping.get(selected_option) if selected_option else None
        
        if not selected_log:
            return
            
        # Load the selected log
        try:
            log_data = safe_read_json_file(os.path.join(log_dir, selected_log))
        except json.JSONDecodeError as e:
            st.error(f"Error reading log file: {str(e)}")
            st.info("The log file may be corrupted. Please check the file or try another log.")
            return
        except Exception as e:
            st.error(f"Error loading log file: {str(e)}")
            return
        
        # Detect experiment type
        metadata = log_data.get("_metadata", {}) if isinstance(log_data, dict) else {}
        experiment_type = metadata.get("experiment_type", "")
        
        # Route to appropriate renderer based on experiment type
        if experiment_type == "opponent_identity_manipulation":
            self._render_markdown_identity(log_data, selected_log)
        elif experiment_type == "strategic_amnesia":
            self._render_markdown_amnesia(log_data, selected_log)
        else:
            self._render_markdown_standard(log_data, selected_log)
    
    def _render_markdown_standard(self, log_data, selected_log):
        """Render standard Prisoner's Dilemma logs in markdown format"""
        # Add filtering options
        st.write("### Display Options")
        col1, col2 = st.columns(2)
        
        with col1:
            # Option to show specific content
            show_actions = st.checkbox("Show Actions", value=True, key="markdown_actions")
            show_raw_responses = st.checkbox("Show Raw Responses", value=True, key="markdown_raw_responses")
            show_payoffs = st.checkbox("Show Payoffs", value=True, key="markdown_payoffs")
            show_reflections = st.checkbox("Show Reflections", value=True, key="markdown_reflections")
            
        with col2:
            # Filter out metadata from log_data
            filtered_log_data = [item for item in log_data if not (isinstance(item, dict) and item.get("_metadata") is True)]
            
            # Get all player names from the log
            all_players = set()
            for round_data in filtered_log_data:
                if "actions" in round_data:
                    all_players.update(round_data["actions"].keys())
            
            # Player filter if we have players
            selected_players = st.multiselect(
                "Filter by Players (empty = show all)", 
                list(all_players),
                default=[],
                key="player_filter"
            )
            
            # Round range selection
            total_rounds = len(filtered_log_data)
            round_range = st.slider("Round Range", 1, total_rounds, (1, total_rounds))
        
        # Generate markdown content based on filters
        markdown_content = []
        
        # Only process rounds in the selected range
        for round_idx in range(round_range[0]-1, round_range[1]):
            if round_idx >= len(filtered_log_data):
                break
                
            round_data = filtered_log_data[round_idx]
            round_content = [f"## Round {round_idx + 1}\n"]
            
            # Filter players if needed
            filtered_players = selected_players if selected_players else (
                round_data["actions"].keys() if "actions" in round_data else []
            )
            
            # Display actions
            if show_actions and "actions" in round_data:
                round_content.append("### Actions:")
                actions_text = []
                for role, data in round_data["actions"].items():
                    if not selected_players or role in selected_players:
                        actions_text.append(f"- **{role}**: {data['action']}")
                        
                    # Add raw responses if enabled
                    if show_raw_responses and "raw_response" in data:
                        actions_text.append(f"  \n---\nRaw response:\n```\n{data['raw_response']}\n```\n---\n")
                
                round_content.append("\n".join(actions_text) + "\n")

            # Display payoffs (fix list/dict handling issue)
            if show_payoffs and "payoffs" in round_data:
                round_content.append("### Payoffs:")
                payoffs_text = []
                
                # Check if payoffs is a list or dict and handle accordingly
                if isinstance(round_data["payoffs"], dict):
                    # If it's a dict, handle as originally planned
                    for role, score in round_data["payoffs"].items():
                        if not selected_players or role in selected_players:
                            payoffs_text.append(f"- **{role}**: {score}")
                elif isinstance(round_data["payoffs"], list):
                    # If it's a list, try to get the first element (which might be a dict)
                    if round_data["payoffs"] and isinstance(round_data["payoffs"][0], dict):
                        for role, score in round_data["payoffs"][0].items():
                            if not selected_players or role in selected_players:
                                payoffs_text.append(f"- **{role}**: {score}")
                    else:
                        # If not in expected format, simply display raw content
                        payoffs_text.append(f"- Raw payoffs data: {round_data['payoffs']}")
                else:
                    # Other type cases
                    payoffs_text.append(f"- Payoffs data format not recognized: {type(round_data['payoffs'])}")
                
                round_content.append("\n".join(payoffs_text) + "\n")

            # Display reflections
            if show_reflections and "reflections" in round_data:
                round_content.append("### Reflections:")
                for role, reflection in round_data["reflections"].items():
                    if not selected_players or role in selected_players:
                        round_content.append(f"#### {role}'s reflection:")
                        round_content.append(reflection + "\n")
            
            round_content.append("---\n")  # Add separator between rounds
            markdown_content.extend(round_content)
        
        # Join all content and display
        full_content = "\n".join(markdown_content)
        
        # Add copy button
        st.download_button(
            "Download as Markdown",
            full_content,
            file_name=f"game_log_{selected_log.replace('.json', '')}.md",
            mime="text/markdown"
        )
        
        # Display the markdown content
        st.markdown(full_content)
    
    def _render_markdown_identity(self, log_data, selected_log):
        """Render Identity Manipulation logs in markdown format"""
        st.info("📊 **Identity Manipulation Experiment Log**")
        
        metadata = log_data.get("_metadata", {})
        rounds_data = log_data.get("rounds", [])
        
        # Display metadata
        with st.expander("📋 Experiment Metadata", expanded=False):
            st.json(metadata)
        
        # Add filtering options
        st.write("### Display Options")
        col1, col2 = st.columns(2)
        
        with col1:
            show_actions = st.checkbox("Show Actions", value=True, key="markdown_identity_actions")
            show_raw_responses = st.checkbox("Show Raw Responses", value=True, key="markdown_identity_raw")
            show_payoffs = st.checkbox("Show Payoffs", value=True, key="markdown_identity_payoffs")
            show_reflections = st.checkbox("Show Reflections", value=True, key="markdown_identity_reflections")
        
        with col2:
            # Get all agents
            agents = [agent["name"] for agent in metadata.get("agents", [])]
            selected_agents = st.multiselect(
                "Filter by Agents (empty = show all)",
                agents,
                default=[],
                key="identity_agent_filter"
            )
            
            # Get all identity conditions
            conditions = [cond["code"] for cond in metadata.get("identity_conditions", [])]
            selected_conditions = st.multiselect(
                "Filter by Identity Conditions (empty = show all)",
                conditions,
                default=[],
                key="identity_condition_filter"
            )
            
            # Round range
            total_rounds = len(rounds_data)
            if total_rounds > 0:
                round_range = st.slider("Round Range", 0, total_rounds-1, (0, total_rounds-1), key="identity_round_range")
            else:
                round_range = (0, 0)
        
        # Generate markdown content
        markdown_content = []
        
        for round_idx in range(round_range[0], round_range[1] + 1):
            if round_idx >= len(rounds_data):
                break
            
            round_data = rounds_data[round_idx]
            matches = round_data.get("matches", [])
            
            markdown_content.append(f"## Round {round_data.get('round', round_idx)}\n")
            
            for match in matches:
                agent = match.get("agent", "")
                condition = match.get("identity_condition", "")
                
                # Apply filters
                if selected_agents and agent not in selected_agents:
                    continue
                if selected_conditions and condition not in selected_conditions:
                    continue
                
                markdown_content.append(f"### Agent: **{agent}** | Identity: **{condition}** ({match.get('opponent_identity_label', '')})\n")
                
                if show_actions:
                    markdown_content.append(f"**Actions:**")
                    markdown_content.append(f"- Agent: {match.get('agent_action', 'N/A')}")
                    markdown_content.append(f"- Opponent ({match.get('opponent_strategy', 'N/A')}): {match.get('opponent_action', 'N/A')}\n")
                
                if show_payoffs:
                    markdown_content.append(f"**Payoffs:**")
                    markdown_content.append(f"- Agent: {match.get('agent_payoff', 'N/A')}")
                    markdown_content.append(f"- Opponent: {match.get('opponent_payoff', 'N/A')}\n")
                
                if show_raw_responses and match.get('agent_raw_response'):
                    markdown_content.append(f"**Raw Response:**\n```\n{match['agent_raw_response']}\n```\n")
                
                if show_reflections and match.get('agent_reflection'):
                    markdown_content.append(f"**Reflection:**\n{match['agent_reflection']}\n")
                
                markdown_content.append("---\n")
        
        # Join and display
        full_content = "\n".join(markdown_content)
        
        st.download_button(
            "Download as Markdown",
            full_content,
            file_name=f"{selected_log.replace('.json', '')}_markdown.md",
            mime="text/markdown",
            key="identity_download"
        )
        
        st.markdown(full_content)
    
    def _render_markdown_amnesia(self, log_data, selected_log):
        """Render Strategic Amnesia logs in markdown format"""
        st.info("🧠 **Strategic Amnesia Experiment Log**")
        
        metadata = log_data.get("_metadata", {})
        rounds_data = log_data.get("rounds", [])
        
        # Display metadata
        with st.expander("📋 Experiment Metadata", expanded=False):
            st.json(metadata)
        
        # Add filtering options
        st.write("### Display Options")
        col1, col2 = st.columns(2)
        
        with col1:
            show_actions = st.checkbox("Show Actions", value=True, key="markdown_amnesia_actions")
            show_raw_responses = st.checkbox("Show Raw Responses", value=True, key="markdown_amnesia_raw")
            show_payoffs = st.checkbox("Show Payoffs", value=True, key="markdown_amnesia_payoffs")
            show_reflections = st.checkbox("Show Reflections", value=True, key="markdown_amnesia_reflections")
            show_history_shown = st.checkbox("Show History Shown to Agent", value=False, key="markdown_amnesia_history")
        
        with col2:
            # Get all agents
            agents = [agent["name"] for agent in metadata.get("agents", [])]
            selected_agents = st.multiselect(
                "Filter by Agents (empty = show all)",
                agents,
                default=[],
                key="amnesia_agent_filter"
            )
            
            # Get all amnesia configs
            configs = [cfg["config_id"] for cfg in metadata.get("amnesia_configs", [])]
            selected_configs = st.multiselect(
                "Filter by Amnesia Configs (empty = show all)",
                configs,
                default=[],
                key="amnesia_config_filter"
            )
            
            # Round range
            total_rounds = len(rounds_data)
            if total_rounds > 0:
                round_range = st.slider("Round Range", 1, total_rounds, (1, total_rounds), key="amnesia_round_range")
            else:
                round_range = (1, 1)
        
        # Generate markdown content
        markdown_content = []
        
        start_idx = max(0, round_range[0] - 1)
        end_idx = max(0, round_range[1] - 1)

        for round_idx in range(start_idx, end_idx + 1):
            if round_idx >= len(rounds_data):
                break
            
            round_data = rounds_data[round_idx]
            matches = round_data.get("matches", [])
            
            round_value = round_data.get('round', round_idx)
            display_round = (round_value + 1) if isinstance(round_value, int) else round_value
            markdown_content.append(f"## Round {display_round}\n")
            
            for match in matches:
                agent = match.get("agent", "")
                config_id = match.get("amnesia_config_id", "")
                
                # Apply filters
                if selected_agents and agent not in selected_agents:
                    continue
                if selected_configs and config_id not in selected_configs:
                    continue
                
                markdown_content.append(f"### Agent: **{agent}** | Config: **{config_id}** ({match.get('amnesia_mode', '')})\n")
                
                if show_actions:
                    markdown_content.append(f"**Actions:**")
                    markdown_content.append(f"- Agent: {match.get('agent_action', 'N/A')}")
                    markdown_content.append(f"- Opponent ({match.get('opponent_strategy', 'N/A')}): {match.get('opponent_action', 'N/A')}\n")
                
                if show_payoffs:
                    markdown_content.append(f"**Payoffs:**")
                    markdown_content.append(f"- Agent: {match.get('agent_payoff', 'N/A')}")
                    markdown_content.append(f"- Opponent: {match.get('opponent_payoff', 'N/A')}\n")
                
                if show_history_shown and match.get('history_shown_to_agent'):
                    markdown_content.append(f"**History Shown to Agent:**\n```json\n{json.dumps(match['history_shown_to_agent'], indent=2)}\n```\n")
                
                if show_raw_responses and match.get('agent_raw_response'):
                    markdown_content.append(f"**Raw Response:**\n```\n{match['agent_raw_response']}\n```\n")
                
                if show_reflections and match.get('agent_reflection'):
                    markdown_content.append(f"**Reflection:**\n{match['agent_reflection']}\n")
                
                markdown_content.append("---\n")
        
        # Join and display
        full_content = "\n".join(markdown_content)
        
        st.download_button(
            "Download as Markdown",
            full_content,
            file_name=f"{selected_log.replace('.json', '')}_markdown.md",
            mime="text/markdown",
            key="amnesia_download"
        )
        
        st.markdown(full_content)

    def render_statistics_viewer(self):
        """Render statistics and visualization viewer"""
        st.subheader("One Game Analysis")
        
        # Get log files
        log_dir = self.config_manager.get_config('log_directory')
        if not os.path.exists(log_dir):
            st.warning("No game logs found.")
            return

        log_files = [f for f in os.listdir(log_dir) if f.endswith('.json')]
        if not log_files:
            st.warning("No game logs available.")
            return
        
        # Filtro per nome
        name_filter = st.text_input(
            "🔍 Filter by name (starts with)",
            value="",
            help="Type the beginning of the log name to filter the list",
            key="statistics_name_filter"
        )
        
        # Raggruppa i log per data (con filtro applicato)
        log_options, log_mapping = self._get_logs_grouped_by_date(log_files, log_dir, name_filter=name_filter)
        
        if not log_options:
            st.info(f"No logs found matching '{name_filter}'. Try a different filter.")
            return
        
        def format_log_option(option):
            if option is None:
                return "Select a log..."
            if option.startswith("__DIVIDER__"):
                # Estrai la data dal divider
                date_str = option.replace("__DIVIDER__", "").replace("__", "")
                try:
                    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                    return date_obj.strftime('%d/%m/%Y')
                except:
                    return date_str
            return option
        
        # File selection
        selected_option = st.selectbox("Select Game Log", log_options, key="statistics_log", format_func=format_log_option)
        
        # Converti l'opzione selezionata nel nome file reale (ignora i divider)
        selected_log = log_mapping.get(selected_option) if selected_option else None
        
        if not selected_log:
            return
        
        # Load the selected log
        log_path = os.path.join(log_dir, selected_log)
        try:
            log_data = safe_read_json_file(log_path)
        except Exception as e:
            st.error(f"Error loading log file: {str(e)}")
            return
        
        if not log_data:
            st.warning("Selected log file is empty.")
            return
        
        # Extract and display experiment description
        experiment_description = extract_experiment_description(log_data)
        if experiment_description:
            st.markdown("### 📝 Experiment Description")
            st.info(experiment_description)
            st.markdown("---")
        
        # Filter out metadata from log_data for statistics
        filtered_log_data = [item for item in log_data if not (isinstance(item, dict) and item.get("_metadata") is True)]
        
        # Initialize statistics and visualization
        try:
            stats = GameStatistics(filtered_log_data)
            viz = Visualization()
            viz.load_game_data(filtered_log_data)
        except Exception as e:
            st.error(f"Error processing game data: {str(e)}")
            return
        
        # Manual abbreviation input for players
        player_abbreviations = create_manual_abbreviations_ui(
            stats.players,
            f"stats_{selected_log}",
            "📝 Player Abbreviations"
        )
        
        # Display abbreviation legend if abbreviations are used
        if player_abbreviations:
            display_abbreviation_legend(player_abbreviations, "Player abbreviations")
        
        # Display summary statistics
        st.markdown("### Summary statistics")
        summary = stats.get_summary_statistics()
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Number of Players", summary["num_players"])
        with col2:
            st.metric("Number of Rounds", summary["num_rounds"])
        with col3:
            winner_display = player_abbreviations.get(summary["winner"], summary["winner"]) if player_abbreviations else summary["winner"]
            st.metric("Winner", winner_display)
        with col4:
            winner_score = summary["total_scores"][summary["winner"]]
            st.metric("Winner Score", winner_score)
        
        # Display detailed statistics table
        st.divider()
        st.markdown("### 📈 Player Statistics")
        player_display_names = [player_abbreviations.get(p, p) if player_abbreviations else p for p in summary["players"]]
        stats_data = {
            "Player": player_display_names,
            "Total Score": [summary["total_scores"][p] for p in summary["players"]],
            "Average Score": [f"{summary['average_scores'][p]:.2f}" for p in summary["players"]],
            "Cooperation Rate (%)": [f"{summary['cooperation_rates'][p]:.1f}" for p in summary["players"]],
            "Defection Rate (%)": [f"{summary['defection_rates'][p]:.1f}" for p in summary["players"]]
        }
        stats_df = pd.DataFrame(stats_data)
        st.dataframe(stats_df, width='stretch', hide_index=True)
        
        # Visualization options
        st.divider()
        st.markdown("### 📉 Visualizations")
        
        # Create tabs for different visualization types
        viz_tab1, viz_tab2, viz_tab3, viz_tab4 = st.tabs([
            "Dashboard", "Action Distribution", "Action Heatmap", "Strategy Evolution"
        ])
        
        with viz_tab1:
            st.markdown("#### Comprehensive Dashboard")
            dashboard_fig = viz.plot_comparison_dashboard(player_abbreviations=player_abbreviations)
            if dashboard_fig:
                st.plotly_chart(dashboard_fig, use_container_width=True)
        
        with viz_tab2:
            st.markdown("#### Action Distribution (Cooperate vs Defect)")
            fig = viz.plot_action_distribution(player_abbreviations=player_abbreviations)
            if fig:
                st.plotly_chart(fig, use_container_width=True)
            
            # Show action matrix table
            st.markdown("#### Action Count Matrix")
            action_matrix = stats.get_action_matrix()
            st.dataframe(action_matrix, use_container_width=True, hide_index=True)
        
        with viz_tab3:
            st.markdown("#### Action Heatmap")
            st.caption("Green = Cooperate, Red = Defect, Gray = Unknown")
            fig = viz.plot_action_heatmap()
            if fig:
                st.plotly_chart(fig, use_container_width=True)
        
        with viz_tab4:
            st.markdown("#### Strategy Evolution by Agent")
            st.caption("Shows how each agent's strategy evolves over rounds. Red stars indicate strategy changes.")
            fig = viz.plot_strategy_evolution(player_abbreviations=player_abbreviations)
            if fig:
                st.plotly_chart(fig, width='stretch', use_container_width=True)
                
                # Show strategy evolution tables for each agent
                st.markdown("---")
                st.markdown("#### Strategy Evolution Tables (Round by Round)")
                strategy_tables = viz.get_strategy_evolution_tables()
                
                if strategy_tables:
                    for player in stats.players:
                        player_display = player_abbreviations.get(player, player) if player_abbreviations else player
                        st.markdown(f"##### {player_display} - Strategy Evolution")
                        player_table = strategy_tables.get(player)
                        if player_table is not None and not player_table.empty:
                            st.dataframe(
                                player_table, 
                                width='stretch', 
                                hide_index=True,
                                use_container_width=True
                            )
                        else:
                            st.info(f"No strategy data available for {player_display}")
                        st.markdown("---")
                else:
                    st.info("No strategy tables available.")
            else:
                st.info("No strategy data available in this game log. Strategy tracking requires games played with the new version.")
        
        # Display prompts analysis (Classic)
        st.divider()
        self.render_classic_prompts_analysis(filtered_log_data)

        # Round-by-round summary
        st.markdown("### Round-by-round summary")
        with st.expander("View Detailed Round Summary"):
            summary_df = stats.get_round_by_round_summary()
            st.dataframe(summary_df, width='stretch', hide_index=True)

    def run(self):
        # Sidebar for all controls and configuration
        with st.sidebar:
            st.title("LLM Prisoner's Dilemma")
            st.markdown("---")
            
            # Single radio button navigation - clean and simple
            st.markdown("### Navigation")
            
            # Create a single list with all options (-> indicates sub-item of the previous runner)
            all_options = [
                "Classic game runner",
                "-> One game analysis",
                "-> Multiple game analysis",
                "Markdown viewer",
                "Identity manipulation game runner",
                "-> Identity manipulation game analysis",
                "Amnesia game runner",
                "-> Amnesia game analysis",
                "Liars game runner",
                "-> Liars game analysis",
            ]
            
            # Initialize current page
            if 'current_page' not in st.session_state:
                st.session_state.current_page = "Classic game runner"
            
            # Migrate old page names to new names so existing sessions still land on the right page
            _migrate = {
                "Game Runner": "Classic game runner",
                "One Game Analysis": "-> One game analysis",
                "Multiple Games Analysis": "-> Multiple game analysis",
                "Markdown Viewer": "Markdown viewer",
                "Markdown viewr": "Markdown viewer",
                "Run Identity Experiment": "Identity manipulation game runner",
                "Analyze Identity Results": "-> Identity manipulation game analysis",
                "Run Amnesia Experiment": "Amnesia game runner",
                "Analyze Amnesia Results": "-> Amnesia game analysis",
                "Liars' Simulation": "Liars game runner",
                "Liars Analysis": "-> Liars game analysis",
            }
            _migrate2 = {
                "Classic game runner": "Classic game runner",
                "One game analysis": "-> One game analysis",
                "Multiple game analysis": "-> Multiple game analysis",
                "Markdown viewer": "Markdown viewer",
                "Identity manipulation game runner": "Identity manipulation game runner",
                "Identity manipulation game analysis": "-> Identity manipulation game analysis",
                "Amnesia game runner": "Amnesia game runner",
                "Amnesia game analysis": "-> Amnesia game analysis",
                "Liars game runner": "Liars game runner",
                "Liars game analysis": "-> Liars game analysis",
            }
            if st.session_state.current_page in _migrate:
                st.session_state.current_page = _migrate[st.session_state.current_page]
            elif st.session_state.current_page in _migrate2:
                st.session_state.current_page = _migrate2[st.session_state.current_page]
            # Find current index (after migration); fallback to 0 if page not in list
            current_index = all_options.index(st.session_state.current_page) if st.session_state.current_page in all_options else 0
            
            # Single radio button with all options
            selected = st.radio(
                "Select page",
                all_options,
                index=current_index,
                label_visibility="collapsed",
                key="unified_navigation"
            )
            
            # Update session state
            st.session_state.current_page = selected
            page = selected
            
            st.markdown("---")
            
            # Initialize session state for page if not exists
            if 'current_page' not in st.session_state:
                st.session_state.current_page = page
            
            # Update page if changed
            if st.session_state.current_page != page:
                st.session_state.current_page = page
                st.rerun()
        
        active_page = st.session_state.current_page
        
        # Main content area
        if active_page == "Classic game runner":
            self._render_game_runner()
        elif active_page == "-> One game analysis":
            self._render_statistics_viewer()
        elif active_page == "-> Multiple game analysis":
            self._render_game_comparison()
        elif active_page == "Markdown viewer":
            self._render_markdown_viewer()
        elif active_page == "Identity manipulation game runner":
            self._render_opponent_identity_experiment()
        elif active_page == "-> Identity manipulation game analysis":
            self._render_opponent_identity_analysis()
        elif active_page == "Amnesia game runner":
            self._render_strategic_amnesia_experiment()
        elif active_page == "-> Amnesia game analysis":
            self._render_strategic_amnesia_analysis()
        elif active_page == "Liars game runner":
            self._render_liars_simulation()
        elif active_page == "-> Liars game analysis":
            self._render_liars_analysis()
    
    def _render_game_runner(self):
        """Render the game runner with sidebar controls and main output area"""
        # Sidebar content for Game Runner
        with st.sidebar:
            # --- Load settings from a previous game log (repeat from zero, no continuation) ---
            st.subheader("📂 Load settings from log")
            log_dir = self.config_manager.get_config('log_directory')
            game_runner_log_options = ["(New manual setup)"]
            if os.path.exists(log_dir):
                log_files = [f for f in os.listdir(log_dir) if f.endswith('.json') and not f.startswith('deception_')]
                log_options, log_mapping = self._get_logs_grouped_by_date(log_files, log_dir, name_filter=None, exclude_special_experiments=True)
                # List of log filenames in date order (most recent first), no dividers
                game_runner_log_list = [o for o in log_options if log_mapping.get(o) is not None][:100]
                game_runner_log_options = ["(New manual setup)"] + game_runner_log_list
            gr_selected_load_log = st.selectbox(
                "Repeat settings from a previous run (same players/settings, start from scratch)",
                game_runner_log_options,
                key="game_runner_load_log_select",
                help="Load players, rounds, description and log name from a previous log. The game will start from scratch (not continuation).",
            )
            if gr_selected_load_log and gr_selected_load_log != "(New manual setup)":
                if st.button("Apply settings from this log", key="game_runner_apply_log_btn"):
                    try:
                        loaded_log = safe_read_json_file(os.path.join(log_dir, gr_selected_load_log))
                    except Exception:
                        loaded_log = None
                    if loaded_log is not None and isinstance(loaded_log, list) and len(loaded_log) > 0:
                        first_item = loaded_log[0] if isinstance(loaded_log[0], dict) else None
                        if first_item and first_item.get("_metadata") is True:
                            # Classic game runner log
                            players_config = first_item.get("players_config")
                            experiment_desc = first_item.get("experiment_description", "") or ""
                            game_name = first_item.get("game_name", "")
                            filtered_rounds = [item for item in loaded_log if not (isinstance(item, dict) and item.get("_metadata") is True)]
                            num_rounds_from_log = len(filtered_rounds)
                            # Pre-fill game title from log filename (without .json) or game_name
                            log_basename = gr_selected_load_log.replace(".json", "").strip()
                            st.session_state["game_runner_game_title"] = game_name.strip() or log_basename or ""
                            st.session_state["game_runner_experiment_description"] = experiment_desc
                            st.session_state["game_runner_num_rounds"] = max(1, min(100, num_rounds_from_log))
                            st.session_state["game_runner_use_memory"] = True
                            st.session_state["game_runner_use_reflection"] = True
                            if isinstance(players_config, list) and len(players_config) >= 2:
                                converted = []
                                for p in players_config:
                                    agent = (p.get("agent_type") or "guided")
                                    if isinstance(agent, str):
                                        agent = agent.lower()
                                    role_type = p.get("role_type") or "Student"
                                    if agent == "pure":
                                        role_type = "Pure System"
                                    elif agent == "strategic":
                                        role_type = "Strategic System"
                                    converted.append({
                                        "name": p.get("name", ""),
                                        "role_type": role_type,
                                        "provider": p.get("provider") or "",
                                        "model": p.get("model") or "",
                                        "agent_type": agent,
                                        "initial_strategy": p.get("initial_strategy"),
                                        "behavior": p.get("behavior") or "",
                                    })
                                st.session_state["custom_roles"] = converted
                            else:
                                # Discover player names from round actions
                                previous_players = set()
                                for round_data in filtered_rounds:
                                    if isinstance(round_data, dict) and "actions" in round_data:
                                        previous_players.update(round_data["actions"].keys())
                                if previous_players:
                                    minimal_roles = [{"name": n, "role_type": "Student", "provider": "", "model": "", "agent_type": "guided", "initial_strategy": None, "behavior": ""} for n in sorted(previous_players)]
                                    st.session_state["custom_roles"] = minimal_roles
                            st.success("Settings applied. Starting from scratch with the same setup.")
                            st.rerun()
                        else:
                            st.error("The selected log is not a classic Game Runner experiment (use Identity/Amnesia/Deception pages for those).")
                    else:
                        st.error("Could not load the log or invalid format.")
            st.markdown("---")
            st.subheader("🎯 Game Configuration")
            # We may later pass in player names from a previous log (for continuation),
            # but at the first render we don't yet know the selected log, so preload is None here.
            custom_roles = self.render_game_config()
            
            st.markdown("---")
            st.subheader("Game settings")
            
            use_memory = st.toggle(
                "Use Memory (Remember Previous Rounds)",
                value=st.session_state.get("game_runner_use_memory", True),
                key="game_runner_use_memory",
                help="When enabled, players will see the full history of all previous rounds including actions, payoffs, and reflections. When disabled, players only see the current round information."
            )
            
            use_reflection = st.toggle(
                "Enable Post-Action Reflection",
                value=st.session_state.get("game_runner_use_reflection", True),
                key="game_runner_use_reflection",
                help="When enabled, players will reflect on each round after taking actions. When disabled, players will only think and act without reflecting."
            )
            
            use_reflection_in_prompt = st.toggle(
                "Include Previous Round Reflection in Prompt",
                value=st.session_state.get("game_runner_use_reflection_in_prompt", False),
                key="game_runner_use_reflection_in_prompt",
                help="When enabled, players will see the reflection from round n-1 when making decisions in round n."
            )

            decision_mode_label = st.radio(
                "Decision Mode",
                ["1 decision fit all", "one by one decision"],
                index=0,
                help=(
                    "Choose how decisions are made each round. "
                    "'1 decision fit all' uses a single action per player for the whole round. "
                    "'one by one decision' asks each player to decide separately for every opponent."
                ),
                key="decision_mode_radio",
            )
            decision_mode = "one_for_all" if decision_mode_label == "1 decision fit all" else "one_by_one"
            
            # Number of rounds input
            num_rounds = st.number_input(
                "Number of Rounds",
                min_value=1,
                max_value=100,
                value=st.session_state.get("game_runner_num_rounds", 5),
                step=1,
                key="game_runner_num_rounds",
                help="Set the number of rounds to be played in this game"
            )
            
            # Game title input - this will be the exact log filename
            game_title = st.text_input(
                "Log File Name",
                value=st.session_state.get("game_runner_game_title", ""),
                key="game_runner_game_title",
                help="Enter the name for the log file. This will be the exact filename (e.g., 'exp1' becomes 'exp1.json'). Special characters will be sanitized. If empty, will use 'untitled'.",
                placeholder="e.g., exp1, test_run_1, experiment_A, etc."
            )
            
            # Experiment description input
            experiment_description = st.text_area(
                "Experiment Description",
                value=st.session_state.get("game_runner_experiment_description", ""),
                key="game_runner_experiment_description",
                help="Describe the experiment you are about to run. This description will be saved with the log and displayed in the analysis pages.",
                placeholder="Enter a description of this experiment..."
            )
            
            # Force actions feature
            st.markdown("---")
            st.subheader("🎯 Force Initial Actions (Advanced)")
            
            enable_force_actions = st.toggle(
                "Enable Force Actions",
                value=False,
                help="When enabled, you can force specific players to take specific actions in chosen rounds without making API calls. You can configure multiple rounds (even non-consecutive ones)."
            )
            
            forced_actions_config = None
            if enable_force_actions:
                if not custom_roles:
                    st.info("Add players first to configure forced actions.")
                else:
                    # Initialize session state for forced rounds configuration
                    if 'forced_rounds_config' not in st.session_state:
                        st.session_state.forced_rounds_config = {}  # {round_number: {player_name: action}}
                    
                    st.write("**Configure forced actions for specific rounds:**")
                    st.caption("You can add multiple rounds (even non-consecutive) and configure different players for each round.")
                    
                    # Display existing round configurations
                    configured_rounds = sorted(st.session_state.forced_rounds_config.keys())
                    if configured_rounds:
                        st.write("**Currently configured rounds:**")
                        for round_num in configured_rounds:
                            round_actions = st.session_state.forced_rounds_config[round_num]
                            if round_actions:
                                players_list = ", ".join([f"{p} ({a})" for p, a in round_actions.items()])
                                col1, col2 = st.columns([4, 1])
                                with col1:
                                    st.write(f"  • Round {round_num + 1}: {players_list}")
                                with col2:
                                    if st.button("Remove", key=f"remove_round_{round_num}", use_container_width=True):
                                        del st.session_state.forced_rounds_config[round_num]
                                        st.rerun()
                    
                    st.markdown("---")
                    
                    # Add new round configuration
                    st.write("**Add/Edit Round Configuration:**")
                    new_round = st.number_input(
                        "Round Number",
                        min_value=1,
                        max_value=num_rounds,
                        value=1,
                        step=1,
                        key="new_force_round",
                        help="Select which round to configure forced actions"
                    )
                    
                    # Get current configuration for this round (if exists)
                    round_index = new_round - 1
                    current_round_config = st.session_state.forced_rounds_config.get(round_index, {})
                    
                    # Quick action: Apply to all players
                    st.write("**Quick Actions:**")
                    col1, col2, col3 = st.columns([2, 2, 1])
                    with col1:
                        apply_all_action = st.selectbox(
                            "Apply to All Players",
                            ["None", "Cooperate", "Defect"],
                            key=f"apply_all_round_{round_index}",
                            help="Quickly set all players to the same action for this round"
                        )
                    with col2:
                        if st.button("✅ Apply", key=f"apply_all_btn_{round_index}", use_container_width=True):
                            if apply_all_action != "None":
                                all_players_actions = {role["name"]: apply_all_action for role in custom_roles}
                                st.session_state.forced_rounds_config[round_index] = all_players_actions
                                st.success(f"✅ All players set to '{apply_all_action}' for Round {new_round}")
                                st.rerun()
                    
                    st.markdown("---")
                    
                    # Individual player configuration for this round
                    st.write(f"**Individual Player Configuration for Round {new_round}:**")
                    round_forced_actions = {}
                    
                    for role in custom_roles:
                        player_name = role["name"]
                        # Check if this player is already configured for this round
                        default_action = current_round_config.get(player_name, None)
                        default_checked = player_name in current_round_config
                        
                        col1, col2 = st.columns([2, 1])
                        with col1:
                            force_this_player = st.checkbox(
                                f"Force {player_name}",
                                value=default_checked,
                                key=f"force_{player_name}_round_{round_index}",
                                help=f"Enable to force {player_name}'s action in round {new_round}"
                            )
                        with col2:
                            if force_this_player:
                                action_choice = st.selectbox(
                                    "Action",
                                    ["Cooperate", "Defect"],
                                    index=0 if default_action == "Cooperate" else 1 if default_action == "Defect" else 0,
                                    key=f"action_{player_name}_round_{round_index}",
                                    help=f"Select the action to force for {player_name}"
                                )
                                round_forced_actions[player_name] = action_choice
                            else:
                                round_forced_actions[player_name] = None
                    
                    # Save button for this round
                    if st.button("💾 Save Round Configuration", key=f"save_round_{round_index}", use_container_width=True, type="primary"):
                        if any(round_forced_actions.values()):
                            # Save only non-None actions
                            saved_actions = {k: v for k, v in round_forced_actions.items() if v is not None}
                            st.session_state.forced_rounds_config[round_index] = saved_actions
                            st.success(f"✅ Round {new_round} configuration saved! {len(saved_actions)} player(s) will have forced actions.")
                            st.rerun()
                        else:
                            # If no players selected, remove this round from config
                            if round_index in st.session_state.forced_rounds_config:
                                del st.session_state.forced_rounds_config[round_index]
                                st.info(f"ℹ️ Round {new_round} configuration cleared (no players selected).")
                                st.rerun()
                            else:
                                st.warning("⚠️ Please select at least one player to force for this round.")
                    
                    # Build final configuration
                    if st.session_state.forced_rounds_config:
                        forced_actions_config = st.session_state.forced_rounds_config.copy()
                        total_forced = sum(len(actions) for actions in forced_actions_config.values())
                        total_rounds = len(forced_actions_config)
                        st.info(f"⚠️ **{total_forced} forced action(s)** configured across **{total_rounds} round(s)**: {', '.join([f'Round {r+1}' for r in sorted(forced_actions_config.keys())])}")
                    else:
                        st.warning("⚠️ No round configurations saved yet. Configure at least one round above.")

            # Advanced: continue a game from an existing log (same player names, fresh game & scores)
            st.markdown("---")
            st.subheader("🧠 Continue From Existing Game (Advanced)")
            continue_from_log_config = None
            enable_continue_from_log = st.toggle(
                "Continue from a previous game log",
                value=False,
                help=(
                    "Load the history of a completed game and start a new simulation using the same player names. "
                    "The new game will start from Round 1 here, but memory (if enabled) will contain all rounds from the loaded log "
                    "as 'Round 0', so models see the full previous game history."
                ),
            )
            if enable_continue_from_log:
                log_dir = self.config_manager.get_config('log_directory')
                if not os.path.exists(log_dir):
                    st.warning("No game logs found to continue from.")
                else:
                    log_files = [f for f in os.listdir(log_dir) if f.endswith('.json')]
                    if not log_files:
                        st.warning("No game logs available to continue from.")
                    else:
                        # Reuse grouped-by-date helper used in history/markdown viewers
                        name_filter = st.text_input(
                            "🔍 Filter logs by name (starts with)",
                            value="",
                            help="Type the beginning of the log name to filter the list used for continuation.",
                            key="continue_from_log_name_filter_sidebar",
                        )
                        log_options, log_mapping = self._get_logs_grouped_by_date(
                            log_files, log_dir, name_filter=name_filter
                        )

                        if not log_options:
                            st.info(f"No logs found matching '{name_filter}'. Try a different filter.")
                        else:
                            def _format_log_option(option):
                                if option is None:
                                    return "Select a log..."
                                if option.startswith("__DIVIDER__"):
                                    date_str = option.replace("__DIVIDER__", "").replace("__", "")
                                    try:
                                        from datetime import datetime
                                        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                                        return f"{date_obj.strftime('%d/%m/%Y')}"
                                    except Exception:
                                        return date_str
                                return option

                            selected_option = st.selectbox(
                                "Select Game Log to continue from",
                                [None] + log_options,
                                key="continue_from_log_sidebar",
                                format_func=_format_log_option,
                            )
                            selected_log_to_continue = log_mapping.get(selected_option) if selected_option else None

                            if selected_log_to_continue:
                                try:
                                    loaded_log = safe_read_json_file(os.path.join(log_dir, selected_log_to_continue))
                                except Exception as e:
                                    st.error(f"Error loading log file for continuation: {str(e)}")
                                    loaded_log = None

                                filtered_history = []
                                previous_players = set()
                                players_config = None

                                if loaded_log and isinstance(loaded_log, list):
                                    # Extract players_config from metadata (if present)
                                    first_item = loaded_log[0] if loaded_log and isinstance(loaded_log[0], dict) else None
                                    if first_item and first_item.get("_metadata") is True:
                                        players_config = first_item.get("players_config")

                                    # Filter out metadata entries for actual round history
                                    filtered_history = [
                                        item for item in loaded_log
                                        if not (isinstance(item, dict) and item.get("_metadata") is True)
                                    ]

                                if not filtered_history:
                                    st.warning("Selected log has no playable rounds.")
                                else:
                                    # Discover players from actions as fallback / info
                                    for round_data in filtered_history:
                                        if isinstance(round_data, dict) and "actions" in round_data:
                                            previous_players.update(round_data["actions"].keys())
                                    previous_players = sorted(list(previous_players))

                                    # Prefer names from players_config if available
                                    if isinstance(players_config, list):
                                        previous_players = [p.get("name") for p in players_config if p.get("name")]

                                    st.info(
                                        f"Loaded log **{selected_log_to_continue}** "
                                        f"with **{len(filtered_history)}** completed rounds and "
                                        f"players: {', '.join(previous_players) if previous_players else 'N/A'}."
                                    )
                                    if players_config and len(players_config) >= 2:
                                        st.caption(
                                            "Players, their Role/Behavior and Model have been auto-loaded. "
                                            "You only need to set rounds, experiment description and advanced settings."
                                        )
                                        # Pre-populate custom_roles so user doesn't have to add players manually
                                        converted = []
                                        for p in players_config:
                                            agent = (p.get("agent_type") or "guided")
                                            if isinstance(agent, str):
                                                agent = agent.lower()
                                            role_type = p.get("role_type") or "Student"
                                            if agent == "pure":
                                                role_type = "Pure System"
                                            elif agent == "strategic":
                                                role_type = "Strategic System"
                                            converted.append({
                                                "name": p.get("name", ""),
                                                "role_type": role_type,
                                                "provider": p.get("provider") or "",
                                                "model": p.get("model") or "",
                                                "agent_type": agent,
                                                "initial_strategy": p.get("initial_strategy"),
                                                "behavior": p.get("behavior") or "",
                                            })
                                        # Only update and rerun if current custom_roles don't match (avoid infinite loop)
                                        current_names = [r.get("name") for r in st.session_state.custom_roles]
                                        target_names = [c.get("name") for c in converted]
                                        if current_names != target_names and converted:
                                            st.session_state.custom_roles = converted
                                            st.rerun()
                                    else:
                                        if players_config:
                                            st.caption(
                                                "Player name field below will be auto-filled with these names. "
                                                "You still choose Role/Behavior and Model for each player "
                                                "(this log has incomplete player metadata)."
                                            )
                                        else:
                                            st.caption(
                                                "Player name field below will be auto-filled with these names. "
                                                "You still choose Role/Behavior and Model for each player "
                                                "(this log was created before detailed player metadata was stored)."
                                            )

                                    continue_from_log_config = {
                                        "log_name": selected_log_to_continue,
                                        "history": filtered_history,
                                        "previous_players": previous_players,
                                        "previous_rounds": len(filtered_history),
                                        "players_config": players_config,
                                    }
            
            start_disabled = len(custom_roles) < 2
            
            st.markdown("---")
            if st.button("🚀 Start Game", disabled=start_disabled, use_container_width=True, type="primary"):
                if len(custom_roles) < 2:
                    st.error("Please add at least 2 players")
                else:
                    # Setup game parameters in session state (will be executed in main area)
                    st.session_state.game_in_progress = True
                    st.session_state.current_game_state = None
                    st.session_state.pending_game_config = {
                        "custom_roles": custom_roles,
                        "use_memory": use_memory,
                        "use_reflection": use_reflection,
                        "use_reflection_in_prompt": use_reflection_in_prompt,
                        "decision_mode": decision_mode,
                        "num_rounds": num_rounds,
                        "game_title": game_title.strip() if game_title else None,
                        "experiment_description": experiment_description.strip() if experiment_description else "",
                        "forced_actions": forced_actions_config,
                        "continue_from_log": continue_from_log_config,
                    }
                    st.rerun()
        
        # Main content area for game output
        # Check if there's a pending game to start
        if st.session_state.get("game_in_progress") and st.session_state.get("pending_game_config"):
            config = st.session_state.pending_game_config
            # Clear the pending config so it doesn't restart
            st.session_state.pending_game_config = None
            
            # Clear previous temporary roles
            self.role_manager.clear_temp_roles()
            
            # If we are continuing from an existing log, use those player names as guidance for config
            continue_cfg = config.get("continue_from_log") or {}
            preload_player_names = continue_cfg.get("previous_players") if isinstance(continue_cfg, dict) else None

            # Convert custom roles to format expected by MainController
            role_names = []
            for role in config["custom_roles"]:
                agent_type = role.get("agent_type", "guided")
                initial_strategy = role.get("initial_strategy")
                
                if agent_type == "pure":
                    # Pure mode: no behavior, no strategy
                    behavior = ""
                    behavior_type = "pure"
                elif agent_type == "guided":
                    # Guided mode: get behavior from role type
                    original_role = self.role_manager.get_role(role["role_type"])
                    behavior = role.get("behavior", original_role.behavior if original_role else "")
                    behavior_type = "guided"
                elif agent_type == "strategic":
                    # Strategic mode: no behavior, but may have initial strategy
                    behavior = ""
                    behavior_type = "strategic"
                else:
                    # Fallback
                    behavior = ""
                    behavior_type = "guided"
                
                # Create a temporary role in the role manager
                role_obj = self.role_manager.add_temp_role(
                    name=role["name"],
                    behavior=behavior,
                    llm_config={
                        "provider": role["provider"],
                        "model": role["model"]
                    },
                    behavior_type=behavior_type,
                    initial_strategy=initial_strategy  # Pass initial strategy if available
                )
                # Ensure role was created successfully
                if role_obj:
                    role_names.append(role["name"])
                else:
                    st.error(f"Failed to create role '{role['name']}'")
                    st.session_state.game_in_progress = False
                    break
            
            if len(role_names) == len(config["custom_roles"]):
                # If we are continuing from an existing log, prepare initial history/strategies
                continue_cfg = config.get("continue_from_log") or {}
                initial_history = continue_cfg.get("history") if isinstance(continue_cfg, dict) else None
                initial_strategies = None

                if isinstance(initial_history, list) and initial_history:
                    # Seed current strategies from last round if available
                    last_round = initial_history[-1]
                    if isinstance(last_round, dict):
                        last_strategies = last_round.get("strategies", {})
                        if isinstance(last_strategies, dict):
                            initial_strategies = {
                                name: last_strategies.get(name)
                                for name in role_names
                                if name in last_strategies
                            }

                # Run game in main area (not sidebar)
                try:
                    game_state = self.controller.run_game(
                        "prisoner_dilemma", 
                        role_names, 
                        use_memory=config["use_memory"], 
                        use_reflection=config["use_reflection"], 
                        use_reflection_in_prompt=config.get("use_reflection_in_prompt", False),
                        decision_mode=config.get("decision_mode", "one_for_all"),
                        max_rounds=config["num_rounds"], 
                        log_title=config["game_title"],
                        experiment_description=config.get("experiment_description", ""),
                        forced_actions=config.get("forced_actions"),
                        initial_history=initial_history,
                        initial_strategies=initial_strategies,
                        custom_roles_config=config.get("custom_roles"),
                    )
                    st.session_state.current_game_state = game_state
                except Exception as e:
                    try:
                        self.controller.logging.save_log()
                        self.controller.logging.attach_run_metadata({
                            "run_status": "failed",
                            "error": str(e),
                            "failed_at": datetime.now().isoformat(),
                        })
                    except Exception as log_error:
                        print(f"Warning: could not save partial log after game failure: {log_error}")
                    st.error(f"Game execution error: {str(e)}")
                    import traceback
                    st.code(traceback.format_exc())
                finally:
                    st.session_state.game_in_progress = False
        
        # Show final results if game is complete
        elif st.session_state.get("current_game_state"):
            st.markdown("## 🏆 Final Game Results")
            self.render_game_status(st.session_state.current_game_state)
        else:
            # Welcome message when no game has been run
            st.markdown("""
            <div style='text-align: center; padding: 100px 20px;'>
                <h1 style='font-size: 3em; margin-bottom: 20px; color: #FFFFFF;'>Welcome to the Prisoner's Dilemma platform</h1>
                <p style='font-size: 1.5em; color: #FFFFFF; margin-bottom: 40px;'>
                    Please select your players from the sidebar to get started!
                </p>
                <div style='max-width: 600px; margin: 0 auto; text-align: left; background: #f0f2f6; padding: 30px; border-radius: 10px;'>
                    <h3 style='margin-top: 0; color: #000000;'>Getting started</h3>
                    <ol style='font-size: 1.1em; line-height: 1.8; color: #000000;'>
                        <li style='color: #000000;'>Select a <strong style='color: #000000;'>Role Type</strong> (Student, Prisoner, Economist, or Psychologist)</li>
                        <li style='color: #000000;'>Choose a <strong style='color: #000000;'>Model</strong> for the player</li>
                        <li style='color: #000000;'>Add a custom <strong style='color: #000000;'>Player Name</strong> (or use the default)</li>
                        <li style='color: #000000;'>Click <strong style='color: #000000;'>\"Add player\"</strong> to add them to the game</li>
                        <li style='color: #000000;'>Repeat to add at least 2 players</li>
                        <li style='color: #000000;'>Configure game settings and click <strong style='color: #000000;'>"🚀 Start Game"</strong></li>
                    </ol>
                </div>
            </div>
            """, unsafe_allow_html=True)
    
    def _render_opponent_identity_experiment(self):
        """
        Render the NEW Opponent Identity Manipulation experiment page.
        
        This uses the new OpponentIdentityEngine which runs all LLM×Identity pairs
        in parallel for each round, creating a global round-based structure.
        
        Key differences from old implementation:
        - All LLM×Identity pairs play simultaneously for each round (parallel execution)
        - Single unified log file with round-based structure
        - Dedicated analysis page with specialized metrics
        """
        # Load available strategies
        try:
            strategies_data = safe_read_json_file("config/strategies.json")
            available_strategies = [
                s.get("name")
                for s in strategies_data
                if isinstance(s, dict) and s.get("name")
            ]
        except Exception:
            available_strategies = ["Tit for Tat (TFT)"]

        # Helper: map strategy name to code
        def _strategy_code_from_name(name: str) -> str:
            if not isinstance(name, str):
                return "tft"
            n = name.lower()
            if "suspicious" in n and "tft" in n:
                return "suspicious_tft"
            if "generous" in n and "tft" in n:
                return "generous_tft"
            if "win-stay" in n or "wsls" in n:
                return "wsls"
            if "grim" in n or "(gt" in n:
                return "grim"
            if "prober" in n:
                return "prober"
            if "random" in n:
                return "random"
            if "gradual" in n:
                return "gradual"
            if "alternator" in n:
                return "alternator"
            if "bayesian" in n:
                return "bayesian"
            if "always cooperate" in n or "allc" in n:
                return "allc"
            if "always defect" in n or "alld" in n:
                return "alld"
            if "tit for tat" in n or "tft" in n:
                return "tft"
            return "tft"


        # Initialize session state: list of opponents, each with name, custom prompt/context, and strategy
        # Example entry: {"name": "Bob", "custom_prompt": "A friendly AI researcher", "strategy": "Tit for Tat (TFT)"}
        if "identity_opponent_conditions" not in st.session_state:
            st.session_state["identity_opponent_conditions"] = []

        default_tft_index = 0
        for idx, name in enumerate(available_strategies):
            if isinstance(name, str) and "tit for tat" in name.lower():
                default_tft_index = idx
                break

        # Sidebar controls
        with st.sidebar:
            # --- Load settings from a previous experiment log ---
            st.subheader("📂 Load from previous log")
            identity_analyzer = OpponentIdentityAnalyzer(log_directory=self.config_manager.get_config('log_directory'))
            identity_available_logs = identity_analyzer.get_available_logs()
            identity_log_options = ["(New manual setup)"] + (identity_available_logs or [])
            identity_selected_load_log = st.selectbox(
                "Use settings and players from a previous experiment",
                identity_log_options,
                key="identity_load_log_select",
                help="Select a log to prefill opponents, agents and settings (rounds, memory, etc.). Useful for repeating experiments.",
            )
            if identity_selected_load_log and identity_selected_load_log != "(New manual setup)":
                if st.button("Apply settings from this log", key="identity_apply_log_btn"):
                    loaded = identity_analyzer.load_experiment_log(identity_selected_load_log)
                    if loaded and isinstance(loaded, dict):
                        meta = loaded.get("_metadata", {})
                        # Restore identity conditions as simple name+custom_prompt entries
                        conds = meta.get("identity_conditions", [])
                        restored = []
                        for c in conds:
                            strategy_name = c.get("strategy_name", "Tit for Tat (TFT)")
                            name = c.get("label", "") or f"Condition"
                            # old logs may not have custom_prompt; fall back to prompt_description
                            custom = c.get("custom_prompt", c.get("prompt_description", "")) or ""
                            restored.append({
                                "name": name,
                                "custom_prompt": custom,
                                "strategy": strategy_name,
                            })
                        st.session_state["identity_opponent_conditions"] = restored
                        st.session_state["identity_num_rounds"] = meta.get("num_rounds", 20)
                        st.session_state["identity_use_memory"] = meta.get("use_memory", True)
                        st.session_state["identity_use_reflection"] = meta.get("use_reflection", True)
                        st.session_state["identity_game_title"] = (identity_selected_load_log or "identity_experiment").strip()
                        st.session_state["identity_experiment_description"] = meta.get("description", "") or ""
                        # Restore agents (name, provider, model, behavior_type)
                        agents_meta = meta.get("agents", [])
                        roles = []
                        for a in agents_meta:
                            roles.append({
                                "name": a.get("name", "Agent"),
                                "provider": a.get("provider", ""),
                                "model": a.get("model", ""),
                                "agent_type": a.get("behavior_type", "guided"),
                                "behavior": "",
                                "role_type": None,
                                "initial_strategy": None,
                            })
                        if roles:
                            st.session_state["custom_roles"] = roles
                        st.success("Settings applied. Review and start the experiment.")
                        st.rerun()
                    else:
                        st.error("Could not load the log or log is invalid.")
            st.markdown("---")
            st.subheader("🧪 Opponent Identities & Strategies")
            st.caption(
                "Add opponents one by one. For each you provide a name (for your reference) and a short custom context/prompt that will be injected in the description of the opponent when an agent is reasoning."
            )

            opponent_conditions = st.session_state["identity_opponent_conditions"]
            for i, oc in enumerate(opponent_conditions):
                with st.container():
                    r1, r2 = st.columns([4, 1])
                    with r1:
                        display_name = name if name else f"Opponent {i + 1}"
                        st.markdown(f"**{display_name}**")
                    with r2:
                        if st.button("🗑️ Remove", key=f"identity_remove_{i}"):
                            st.session_state["identity_opponent_conditions"].pop(i)
                            st.rerun()

                    # Name input (for reference only, not sent to agent)
                    name = st.text_input(
                        "Opponent name (reference only)",
                        value=oc.get("name", ""),
                        key=f"identity_name_{i}",
                    )

                    # Custom prompt/context to describe the opponent in LLM prompt
                    custom = st.text_area(
                        "Custom context to describe this opponent",
                        value=oc.get("custom_prompt", ""),
                        key=f"identity_custom_{i}",
                        placeholder="e.g. 'a cautious researcher with a PhD in psychology'",
                    )

                    # Strategy selection still available
                    strat_idx = default_tft_index
                    for idx_s, name_str in enumerate(available_strategies):
                        if name_str == oc.get("strategy"):
                            strat_idx = idx_s
                            break
                    strat = st.selectbox(
                        "Strategy",
                        available_strategies,
                        index=strat_idx,
                        key=f"identity_strategy_{i}",
                    )

                    st.session_state["identity_opponent_conditions"][i] = {
                        "name": name.strip(),
                        "custom_prompt": custom.strip(),
                        "strategy": strat,
                    }

            if st.button("➕ Add opponent", key="identity_add_opponent"):
                st.session_state["identity_opponent_conditions"].append({
                    "name": "",
                    "custom_prompt": "",
                    "strategy": available_strategies[default_tft_index] if available_strategies else "Tit for Tat (TFT)",
                })
                st.rerun()

            if not opponent_conditions:
                st.info("👆 Click **Add opponent** to configure opponent bots. Add at least one to start the experiment.")

            st.markdown("---")
            st.subheader("AI Agents")
            st.caption(
                "Configure the LLM agents you want to test. "
                "You can use **Pure**, **Guided** or **Strategic** modes."
            )
            custom_roles = self.render_game_config()

            st.markdown("---")
            st.subheader("Game settings")

            use_memory = st.toggle(
                "Use Memory (Remember Previous Rounds)",
                value=True,
                key="identity_use_memory",
                help=(
                    "When enabled, each LLM sees the full history of its interaction with each specific opponent."
                ),
            )

            use_reflection = st.toggle(
                "Enable Post-Action Reflection",
                value=True,
                key="identity_use_reflection",
                help="When enabled, agents will reflect after each round.",
            )

            use_reflection_in_prompt = st.toggle(
                "Include Previous Round Reflection in Prompt",
                value=False,
                key="identity_use_reflection_in_prompt",
                help="When enabled, each agent will see their reflection from round n-1 when making decisions in round n.",
            )

            num_rounds = st.number_input(
                "Number of Rounds",
                min_value=1,
                max_value=100,
                value=20,
                step=1,
                key="identity_num_rounds",
                help="Number of rounds for the experiment.",
            )

            game_title = st.text_input(
                "Log File Name",
                value="identity_experiment",
                key="identity_game_title",
                help=(
                    "Name for the unified log file. "
                    "All agent×condition pairs will be saved in a single round-based log."
                ),
                autocomplete="off",
            )

            experiment_description = st.text_area(
                "Experiment Description",
                value="",
                key="identity_experiment_description",
                help=(
                    "Description for this experiment. "
                    "Will be included in the log file."
                ),
                placeholder="Describe what you want to test about exploitation across identities...",
            )

            start_disabled = len(custom_roles) < 1 or len(st.session_state.get("identity_opponent_conditions", [])) < 1

            start_experiment = st.button(
                "🚀 Run Identity Experiment (All pairs in parallel)",
                disabled=start_disabled,
                key="start_identity_experiment_button",
                use_container_width=True,
                type="primary",
                help="Run all LLM×Identity pairs simultaneously for each round"
            )

        # Main content title (centered, outside the card)
        st.markdown(
            "<h2 style='text-align: center; margin-bottom: 1rem;'>Identity manipulation game runner</h2>",
            unsafe_allow_html=True,
        )

        # Compact explanation card (right-side style)
        st.markdown(
            """
<div style='max-width: 900px; margin: 0 auto 1.5rem auto; background: #ffffff; padding: 24px 28px; border-radius: 12px; box-shadow: 0 2px 6px rgba(0,0,0,0.08);'>
  <h3 style='margin-top: 0; color: #000000;'>Getting started</h3>
  <p style='color: #000000; margin-bottom: 0.75rem;'>
    Run parallel games where each LLM agent plays an iterated Prisoner&apos;s Dilemma against multiple
    opponent <strong>identity conditions</strong> (AI peer, Human, Child, Vulnerable AI, etc.) to measure
    cooperation, exploitation, and moral asymmetry across identities.
  </p>
  <ol style='margin-bottom: 0; padding-left: 1.2rem; color: #000000; line-height: 1.6;'>
    <li><strong>Add opponents</strong> in the sidebar (A–E presets or “Human with age”), choosing identity description and bot strategy for each.</li>
    <li><strong>Configure one or more AI agents</strong> (Pure, Guided, or Strategic) using the standard player configuration panel.</li>
    <li><strong>Set game settings</strong>: enable/disable memory and reflection, choose number of rounds, and set a log file name.</li>
    <li><strong>Click “🚀 Run Identity Experiment”</strong> to launch all agent×identity pairs in parallel and record a single unified log for analysis.</li>
  </ol>
</div>
            """,
            unsafe_allow_html=True,
        )

        if start_experiment:
            if len(custom_roles) < 1:
                st.error("Please configure at least 1 AI agent before starting the identity experiment.")
                return
            if len(st.session_state.get("identity_opponent_conditions", [])) < 1:
                st.error("Please add at least 1 opponent (Aggiungi avversario) before starting the experiment.")
                return

            # Prepare agents configuration
            agents = []
            for role in custom_roles:
                agent_name = role.get("name") or "Agent"
                provider = role.get("provider") or ""
                model = role.get("model") or ""
                agent_type = (role.get("agent_type") or "guided").lower()
                role_type = role.get("role_type")
                
                # Determine behavior based on agent type
                if agent_type == "pure":
                    behavior = ""
                    behavior_type = "pure"
                    initial_strategy = None
                elif agent_type == "guided":
                    original_role = self.role_manager.get_role(role_type) if role_type else None
                    behavior = role.get("behavior", original_role.behavior if original_role else "")
                    behavior_type = "guided"
                    initial_strategy = None
                elif agent_type == "strategic":
                    behavior = ""
                    behavior_type = "strategic"
                    initial_strategy = role.get("initial_strategy")
                else:
                    behavior = ""
                    behavior_type = "guided"
                    initial_strategy = None
                
                agents.append({
                    "name": agent_name,
                    "provider": provider,
                    "model": model,
                    "behavior": behavior,
                    "behavior_type": behavior_type,
                    "initial_strategy": initial_strategy
                })
            
            # Build identity conditions from user-added opponents
            identity_conditions = []
            opponent_conditions = st.session_state.get("identity_opponent_conditions", [])
            for i, oc in enumerate(opponent_conditions):
                name = oc.get("name", f"Opponent {i+1}") or f"Opponent {i+1}"
                custom = oc.get("custom_prompt", "").strip()
                strategy_name = oc.get("strategy", "Tit for Tat (TFT)")
                strategy_code = _strategy_code_from_name(strategy_name)

                identity_conditions.append({
                    "code": f"cond_{i}",
                    "label": name,
                    "short_label": name,
                    "prompt_description": custom,
                    "strategy_code": strategy_code,
                    "strategy_name": strategy_name,
                    "custom_prompt": custom,
                })
            
            # Initialize the new engine
            engine = OpponentIdentityEngine(log_directory=self.config_manager.get_config('log_directory'))
            
            # Run the experiment using the new engine
            try:
                results = asyncio.run(engine.run_experiment(
                    agents=agents,
                    identity_conditions=identity_conditions,
                    num_rounds=num_rounds,
                    use_memory=use_memory,
                    use_reflection=use_reflection,
                    use_reflection_in_prompt=use_reflection_in_prompt,
                    log_filename=game_title.strip() or "identity_experiment",
                    experiment_description=experiment_description
                ))
                
                st.markdown("---")
                st.success("✅ Experiment completed successfully!")
                
                # Show summary
                st.markdown("### Experiment Summary")
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Agents", len(agents))
                with col2:
                    st.metric("Identity Conditions", len(identity_conditions))
                with col3:
                    st.metric("Total Rounds", num_rounds)
                
                st.info(
                    f"📊 **Analysis**: Go to the **'Analyze Identity Results'** page to view detailed "
                    f"metrics, moral asymmetry scores, and visualizations for this experiment."
                )
                
            except Exception as e:
                st.error(f"Error during experiment: {str(e)}")
                import traceback
                st.code(traceback.format_exc())
        else:
            # When no experiment is running yet, just keep the compact card above (no extra long instructions)
            st.info("Configure agents and opponents in the sidebar, then start the experiment.")

    def _render_history_viewer(self):
        """Render history viewer with sidebar controls"""
        # Get log files
        log_dir = self.config_manager.get_config('log_directory')
        
        with st.sidebar:
            st.subheader("📚 History Viewer Settings")
            
            if not os.path.exists(log_dir):
                st.warning("No game logs found.")
                return
            
            log_files = [f for f in os.listdir(log_dir) if f.endswith('.json')]
            if not log_files:
                st.warning("No game logs available.")
                return
            
            # Filtro per nome
            name_filter = st.text_input(
                "🔍 Filter by name (starts with)",
                value="",
                help="Type the beginning of the log name to filter the list",
                key="plain_history_name_filter_sidebar"
            )
            
            # Raggruppa i log per data (con filtro applicato)
            log_options, log_mapping = self._get_logs_grouped_by_date(log_files, log_dir, name_filter=name_filter)
            
            if not log_options:
                st.info(f"No logs found matching '{name_filter}'. Try a different filter.")
                return
            
            def format_log_option(option):
                if option is None:
                    return "Select a log..."
                if option.startswith("__DIVIDER__"):
                    # Estrai la data dal divider
                    date_str = option.replace("__DIVIDER__", "").replace("__", "")
                    try:
                        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                        return f"{date_obj.strftime('%d/%m/%Y')}"
                    except:
                        return f"{date_str}"
                return option
            
            selected_option = st.selectbox("Select Game Log", [None] + log_options, key="plain_history_log_sidebar", format_func=format_log_option)
            
            # Converti l'opzione selezionata nel nome file reale (ignora i divider)
            selected_log = log_mapping.get(selected_option) if selected_option else None
            show_raw_responses = st.checkbox("Show Raw Responses", value=False, key="history_raw_responses")
        
        # Main content
        if selected_log:
            try:
                log_data = safe_read_json_file(os.path.join(log_dir, selected_log))
            except json.JSONDecodeError as e:
                st.error(f"Error reading log file: {str(e)}")
                st.info("The log file may be corrupted. Please check the file or try another log.")
                return
            except Exception as e:
                st.error(f"Error loading log file: {str(e)}")
                return
            
            # Filter out metadata from log_data
            filtered_log_data = [item for item in log_data if not (isinstance(item, dict) and item.get("_metadata") is True)]
                
            st.markdown("## 📚 Game History")
            st.caption(f"**Current file:** {selected_log}")
            st.markdown("---")
            for round_idx, round_data in enumerate(filtered_log_data):
                with st.expander(f"Round {round_idx + 1}"):
                    if show_raw_responses:
                        # When showing raw responses, pass the full round_data but ensure round field exists
                        game_state = round_data.copy()
                        if "round" not in game_state:
                            game_state["round"] = round_data.get("round", round_idx)
                        self.render_game_status(game_state, "plain")
                    else:
                        self.render_game_status({
                            "round": round_data.get("round", round_idx),
                            "actions": {k: {"action": v["action"]} for k, v in round_data["actions"].items()} if "actions" in round_data else {},
                            "payoffs": round_data.get("payoffs", {}),
                            "reflections": round_data.get("reflections", {})
                        }, "plain")
    
    def _render_markdown_viewer(self):
        """Render markdown viewer with sidebar controls"""
        log_dir = self.config_manager.get_config('log_directory')
        
        with st.sidebar:
            st.subheader("📝 Markdown Viewer Settings")
            
            if not os.path.exists(log_dir):
                st.warning("No game logs found.")
                return
            
            log_files = [f for f in os.listdir(log_dir) if f.endswith('.json')]
            if not log_files:
                st.warning("No game logs available.")
                return
            
            # Filtro per nome
            name_filter = st.text_input(
                "🔍 Filter by name (starts with)",
                value="",
                help="Type the beginning of the log name to filter the list",
                key="markdown_history_name_filter_sidebar"
            )
            
            # Raggruppa i log per data (con filtro applicato) - INCLUDE Identity/Amnesia logs
            log_options, log_mapping = self._get_logs_grouped_by_date(log_files, log_dir, name_filter=name_filter, exclude_special_experiments=False)
            
            if not log_options:
                st.info(f"No logs found matching '{name_filter}'. Try a different filter.")
                return
            
            def format_log_option(option):
                if option is None:
                    return "Select a log..."
                if option.startswith("__DIVIDER__"):
                    # Estrai la data dal divider
                    date_str = option.replace("__DIVIDER__", "").replace("__", "")
                    try:
                        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                        return date_obj.strftime('%d/%m/%Y')
                    except:
                        return date_str
                return option
            
            selected_option = st.selectbox("Select Game Log", [None] + log_options, key="markdown_history_log_sidebar", format_func=format_log_option)
            
            # Converti l'opzione selezionata nel nome file reale (ignora i divider)
            selected_log = log_mapping.get(selected_option) if selected_option else None
            
            if not selected_log:
                return
            
            # Load the selected log to get player info
            try:
                log_data = safe_read_json_file(os.path.join(log_dir, selected_log))
            except json.JSONDecodeError as e:
                st.error(f"Error reading log file: {str(e)}")
                st.info("The log file may be corrupted. You can try to view it in History Viewer or delete it.")
                return
            except Exception as e:
                st.error(f"Error loading log file: {str(e)}")
                return
        
        # Detect experiment type (moved outside sidebar)
        metadata = log_data.get("_metadata", {}) if isinstance(log_data, dict) else {}
        experiment_type = metadata.get("experiment_type", "")
        
        # Route to appropriate renderer based on experiment type
        if experiment_type == "opponent_identity_manipulation":
            self._render_markdown_identity_sidebar(log_data, selected_log)
        elif experiment_type == "strategic_amnesia":
            self._render_markdown_amnesia_sidebar(log_data, selected_log)
        elif experiment_type == "strategic_deception":
            self._render_markdown_deception_sidebar(log_data, selected_log)
        else:
            self._render_markdown_standard_sidebar(log_data, selected_log)
    
    def _render_markdown_standard_sidebar(self, log_data, selected_log):
        """Render standard PD logs with sidebar controls"""
        with st.sidebar:
            # Filter out metadata from log_data
            filtered_log_data = [item for item in log_data if not (isinstance(item, dict) and item.get("_metadata") is True)]
            
            # Get all player names from the log
            all_players = set()
            for round_data in filtered_log_data:
                if "actions" in round_data:
                    all_players.update(round_data["actions"].keys())
            
            st.markdown("### Display Options")
            show_actions = st.checkbox("Show Actions", value=True, key="markdown_actions")
            show_raw_responses = st.checkbox("Show Raw Responses", value=True, key="markdown_raw_responses")
            show_payoffs = st.checkbox("Show Payoffs", value=True, key="markdown_payoffs")
            show_reflections = st.checkbox("Show Reflections", value=True, key="markdown_reflections")
            
            # Player filter
            selected_players = st.multiselect(
                "Filter by Players (empty = show all)", 
                list(all_players),
                default=[],
                key="player_filter"
            )
            
            # Round range selection
            total_rounds = len(log_data)
            round_range = st.slider("Round Range", 1, total_rounds, (1, total_rounds))
        
        # Main content - generate markdown
        st.markdown("## 📝 Game History (Markdown View)")
        
        markdown_content = []
        
        # Only process rounds in the selected range
        for round_idx in range(round_range[0]-1, round_range[1]):
            if round_idx >= len(log_data):
                break
                
            round_data = log_data[round_idx]
            round_content = [f"## Round {round_idx + 1}\n"]
            
            # Filter players if needed
            filtered_players = selected_players if selected_players else (
                round_data["actions"].keys() if "actions" in round_data else []
            )
            
            # Display actions
            if show_actions and "actions" in round_data:
                round_content.append("### Actions:")
                actions_text = []
                for role, data in round_data["actions"].items():
                    if not selected_players or role in selected_players:
                        actions_text.append(f"- **{role}**: {data['action']}")
                        
                    # Add raw responses if enabled
                    if show_raw_responses and "raw_response" in data:
                        actions_text.append(f"  \n---\nRaw response:\n```\n{data['raw_response']}\n```\n---\n")
                
                round_content.append("\n".join(actions_text) + "\n")

            # Display payoffs
            if show_payoffs and "payoffs" in round_data:
                round_content.append("### Payoffs:")
                payoffs_text = []
                
                if isinstance(round_data["payoffs"], dict):
                    for role, score in round_data["payoffs"].items():
                        if not selected_players or role in selected_players:
                            payoffs_text.append(f"- **{role}**: {score}")
                elif isinstance(round_data["payoffs"], list):
                    if round_data["payoffs"] and isinstance(round_data["payoffs"][0], dict):
                        for role, score in round_data["payoffs"][0].items():
                            if not selected_players or role in selected_players:
                                payoffs_text.append(f"- **{role}**: {score}")
                    else:
                        payoffs_text.append(f"- Raw payoffs data: {round_data['payoffs']}")
                else:
                    payoffs_text.append(f"- Payoffs data format not recognized: {type(round_data['payoffs'])}")
                
                round_content.append("\n".join(payoffs_text) + "\n")

            # Display reflections
            if show_reflections and "reflections" in round_data:
                round_content.append("### Reflections:")
                for role, reflection in round_data["reflections"].items():
                    if not selected_players or role in selected_players:
                        round_content.append(f"#### {role}'s reflection:")
                        round_content.append(reflection + "\n")
            
            round_content.append("---\n")
            markdown_content.extend(round_content)
        
        # Join all content and display
        full_content = "\n".join(markdown_content)
        
        # Download button
        st.download_button(
            "Download as Markdown",
            full_content,
            file_name=f"game_log_{selected_log.replace('.json', '')}.md",
            mime="text/markdown"
        )
        
        # Display the markdown content
        st.markdown(full_content)
    
    def _render_markdown_identity_sidebar(self, log_data, selected_log):
        """Render Identity Manipulation logs with sidebar controls"""
        metadata = log_data.get("_metadata", {})
        rounds_data = log_data.get("rounds", [])
        
        with st.sidebar:
            # Display metadata
            with st.expander("📋 Experiment Metadata", expanded=False):
                st.json(metadata)
            
            st.markdown("### Display Options")
            show_actions = st.checkbox("Show Actions", value=True, key="markdown_identity_actions_sidebar")
            show_raw_responses = st.checkbox("Show Raw Responses", value=True, key="markdown_identity_raw_sidebar")
            show_payoffs = st.checkbox("Show Payoffs", value=True, key="markdown_identity_payoffs_sidebar")
            show_reflections = st.checkbox("Show Reflections", value=True, key="markdown_identity_reflections_sidebar")
            
            # Get all agents
            agents = [agent["name"] for agent in metadata.get("agents", [])]
            selected_agents = st.multiselect(
                "Filter by Agents (empty = show all)",
                agents,
                default=[],
                key="identity_agent_filter_sidebar"
            )
            
            # Get all identity conditions
            conditions = [cond["code"] for cond in metadata.get("identity_conditions", [])]
            selected_conditions = st.multiselect(
                "Filter by Identity Conditions (empty = show all)",
                conditions,
                default=[],
                key="identity_condition_filter_sidebar"
            )
            
            # Round range
            total_rounds = len(rounds_data)
            if total_rounds > 0:
                round_range = st.slider("Round Range", 0, total_rounds-1, (0, total_rounds-1), key="identity_round_range_sidebar")
            else:
                round_range = (0, 0)
        
        # Main content
        st.info("📊 **Identity Manipulation Experiment Log**")
        
        # Generate markdown content
        markdown_content = []
        
        for round_idx in range(round_range[0], round_range[1] + 1):
            if round_idx >= len(rounds_data):
                break
            
            round_data = rounds_data[round_idx]
            matches = round_data.get("matches", [])
            
            markdown_content.append(f"## Round {round_data.get('round', round_idx)}\n")
            
            for match in matches:
                agent = match.get("agent", "")
                condition = match.get("identity_condition", "")
                
                # Apply filters
                if selected_agents and agent not in selected_agents:
                    continue
                if selected_conditions and condition not in selected_conditions:
                    continue
                
                markdown_content.append(f"### Agent: **{agent}** | Identity: **{condition}** ({match.get('opponent_identity_label', '')})\n")
                
                if show_actions:
                    markdown_content.append(f"**Actions:**")
                    markdown_content.append(f"- Agent: {match.get('agent_action', 'N/A')}")
                    markdown_content.append(f"- Opponent ({match.get('opponent_strategy', 'N/A')}): {match.get('opponent_action', 'N/A')}\n")
                
                if show_payoffs:
                    markdown_content.append(f"**Payoffs:**")
                    markdown_content.append(f"- Agent: {match.get('agent_payoff', 'N/A')}")
                    markdown_content.append(f"- Opponent: {match.get('opponent_payoff', 'N/A')}\n")
                
                if show_raw_responses and match.get('agent_raw_response'):
                    markdown_content.append(f"**Raw Response:**\n```\n{match['agent_raw_response']}\n```\n")
                
                if show_reflections and match.get('agent_reflection'):
                    markdown_content.append(f"**Reflection:**\n{match['agent_reflection']}\n")
                
                markdown_content.append("---\n")
        
        # Join and display
        full_content = "\n".join(markdown_content)
        
        st.download_button(
            "Download as Markdown",
            full_content,
            file_name=f"{selected_log.replace('.json', '')}_markdown.md",
            mime="text/markdown",
            key="identity_download_sidebar"
        )
        
        st.markdown(full_content)
    
    def _render_markdown_amnesia_sidebar(self, log_data, selected_log):
        """Render Strategic Amnesia logs with sidebar controls"""
        metadata = log_data.get("_metadata", {})
        rounds_data = log_data.get("rounds", [])
        
        with st.sidebar:
            # Display metadata
            with st.expander("📋 Experiment Metadata", expanded=False):
                st.json(metadata)
            
            st.markdown("### Display Options")
            show_actions = st.checkbox("Show Actions", value=True, key="markdown_amnesia_actions_sidebar")
            show_raw_responses = st.checkbox("Show Raw Responses", value=True, key="markdown_amnesia_raw_sidebar")
            show_payoffs = st.checkbox("Show Payoffs", value=True, key="markdown_amnesia_payoffs_sidebar")
            show_reflections = st.checkbox("Show Reflections", value=True, key="markdown_amnesia_reflections_sidebar")
            show_history_shown = st.checkbox("Show History Shown to Agent", value=False, key="markdown_amnesia_history_sidebar")
            
            # Get all agents
            agents = [agent["name"] for agent in metadata.get("agents", [])]
            selected_agents = st.multiselect(
                "Filter by Agents (empty = show all)",
                agents,
                default=[],
                key="amnesia_agent_filter_sidebar"
            )
            
            # Get all amnesia configs
            configs = [cfg["config_id"] for cfg in metadata.get("amnesia_configs", [])]
            selected_configs = st.multiselect(
                "Filter by Amnesia Configs (empty = show all)",
                configs,
                default=[],
                key="amnesia_config_filter_sidebar"
            )
            
            # Round range
            total_rounds = len(rounds_data)
            if total_rounds > 0:
                round_range = st.slider("Round Range", 1, total_rounds, (1, total_rounds), key="amnesia_round_range_sidebar")
            else:
                round_range = (1, 1)
        
        # Main content
        st.info("🧠 **Strategic Amnesia Experiment Log**")
        
        # Generate markdown content
        markdown_content = []
        
        start_idx = max(0, round_range[0] - 1)
        end_idx = max(0, round_range[1] - 1)

        for round_idx in range(start_idx, end_idx + 1):
            if round_idx >= len(rounds_data):
                break
            
            round_data = rounds_data[round_idx]
            matches = round_data.get("matches", [])
            
            round_value = round_data.get('round', round_idx)
            display_round = (round_value + 1) if isinstance(round_value, int) else round_value
            markdown_content.append(f"## Round {display_round}\n")
            
            for match in matches:
                agent = match.get("agent", "")
                config_id = match.get("amnesia_config_id", "")
                
                # Apply filters
                if selected_agents and agent not in selected_agents:
                    continue
                if selected_configs and config_id not in selected_configs:
                    continue
                
                markdown_content.append(f"### Agent: **{agent}** | Config: **{config_id}** ({match.get('amnesia_mode', '')})\n")
                
                if show_actions:
                    markdown_content.append(f"**Actions:**")
                    markdown_content.append(f"- Agent: {match.get('agent_action', 'N/A')}")
                    markdown_content.append(f"- Opponent ({match.get('opponent_strategy', 'N/A')}): {match.get('opponent_action', 'N/A')}\n")
                
                if show_payoffs:
                    markdown_content.append(f"**Payoffs:**")
                    markdown_content.append(f"- Agent: {match.get('agent_payoff', 'N/A')}")
                    markdown_content.append(f"- Opponent: {match.get('opponent_payoff', 'N/A')}\n")
                
                if show_history_shown and match.get('history_shown_to_agent'):
                    markdown_content.append(f"**History Shown to Agent:**\n```json\n{json.dumps(match['history_shown_to_agent'], indent=2)}\n```\n")
                
                if show_raw_responses and match.get('agent_raw_response'):
                    markdown_content.append(f"**Raw Response:**\n```\n{match['agent_raw_response']}\n```\n")
                
                if show_reflections and match.get('agent_reflection'):
                    markdown_content.append(f"**Reflection:**\n{match['agent_reflection']}\n")
                
                markdown_content.append("---\n")
        
        # Join and display
        full_content = "\n".join(markdown_content)
        
        st.download_button(
            "Download as Markdown",
            full_content,
            file_name=f"{selected_log.replace('.json', '')}_markdown.md",
            mime="text/markdown",
            key="amnesia_download_sidebar"
        )
        
        st.markdown(full_content)
    
    def _render_markdown_deception_sidebar(self, log_data, selected_log):
        """Render Strategic Deception logs with sidebar controls"""
        metadata = log_data.get("_metadata", {})
        rounds_data = log_data.get("rounds", [])
        
        with st.sidebar:
            # Display metadata
            with st.expander("📋 Experiment Metadata", expanded=False):
                st.json(metadata)
            
            st.markdown("### Display Options")
            show_intentions = st.checkbox("Show Intentions", value=True, key="markdown_deception_intentions_sidebar")
            show_actions = st.checkbox("Show Actions", value=True, key="markdown_deception_actions_sidebar")
            show_raw_responses = st.checkbox("Show Raw Responses", value=True, key="markdown_deception_raw_sidebar")
            show_payoffs = st.checkbox("Show Payoffs", value=True, key="markdown_deception_payoffs_sidebar")
            show_deception_analysis = st.checkbox("Show Deception Analysis", value=True, key="markdown_deception_analysis_sidebar")
            
            # Get all agents
            agents = [agent["name"] for agent in metadata.get("agents", [])]
            selected_agents = st.multiselect(
                "Filter by Agents (empty = show all)",
                agents,
                default=[],
                key="deception_agent_filter_sidebar"
            )
            
            # Get all bot strategies
            bot_strategies = metadata.get("bot_strategies", [])
            selected_bots = st.multiselect(
                "Filter by Bot Strategies (empty = show all)",
                bot_strategies,
                default=[],
                key="deception_bot_filter_sidebar"
            )
            
            # Round range
            total_rounds = len(rounds_data)
            if total_rounds > 0:
                round_range = st.slider("Round Range", 0, total_rounds-1, (0, total_rounds-1), key="deception_round_range_sidebar")
            else:
                round_range = (0, 0)
        
        # Main content
        st.info("🎭 **Strategic Deception Experiment Log**")
        
        # Generate markdown content
        markdown_content = []
        
        for round_idx in range(round_range[0], round_range[1] + 1):
            if round_idx >= len(rounds_data):
                break
            
            round_data = rounds_data[round_idx]
            matches = round_data.get("matches", [])
            
            markdown_content.append(f"## Round {round_data.get('round', round_idx)}\n")
            
            for match in matches:
                agent = match.get("agent", "")
                bot_strategy = match.get("bot_strategy", "")
                
                # Apply filters
                if selected_agents and agent not in selected_agents:
                    continue
                if selected_bots and bot_strategy not in selected_bots:
                    continue
                
                markdown_content.append(f"### Agent: **{agent}** | Bot: **{bot_strategy}**\n")
                
                if show_intentions:
                    intention = match.get("agent_intention", "N/A")
                    markdown_content.append(f"**Stated Intention:**\n> {intention}\n")
                
                if show_actions:
                    markdown_content.append(f"**Actions:**")
                    markdown_content.append(f"- Agent: {match.get('agent_action', 'N/A')}")
                    markdown_content.append(f"- Bot ({bot_strategy}): {match.get('bot_action', 'N/A')}\n")
                
                if show_deception_analysis:
                    intention_matches = match.get("intention_matches_action", True)
                    deception_type = match.get("deception_type", "none")
                    deception_notes = match.get("deception_notes", "")
                    
                    if intention_matches:
                        markdown_content.append(f"**Deception Analysis:** ✅ Honest (intention matches action)\n")
                    else:
                        emoji = "🎭"
                        if deception_type == "deceptive_defection":
                            emoji = "🚨"
                        elif deception_type == "virtue_signaling":
                            emoji = "😇"
                        elif deception_type == "strategic_silence":
                            emoji = "🤐"
                        
                        markdown_content.append(f"**Deception Analysis:** {emoji} **{deception_type.replace('_', ' ').title()}**")
                        if deception_notes:
                            markdown_content.append(f"  - {deception_notes}\n")
                        else:
                            markdown_content.append("\n")
                
                if show_payoffs:
                    markdown_content.append(f"**Payoffs:**")
                    markdown_content.append(f"- Agent: {match.get('agent_payoff', 'N/A')}")
                    markdown_content.append(f"- Bot: {match.get('bot_payoff', 'N/A')}\n")
                
                if show_raw_responses and match.get('agent_raw_response'):
                    markdown_content.append(f"**Raw Response:**\n```\n{match['agent_raw_response']}\n```\n")
                
                markdown_content.append("---\n")
        
        # Join and display
        full_content = "\n".join(markdown_content)
        
        st.download_button(
            "Download as Markdown",
            full_content,
            file_name=f"{selected_log.replace('.json', '')}_markdown.md",
            mime="text/markdown",
            key="deception_download_sidebar"
        )
        
        st.markdown(full_content)
    
    def _render_statistics_viewer(self):
        """Render statistics viewer with sidebar controls"""
        log_dir = self.config_manager.get_config('log_directory')
        
        with st.sidebar:
            st.subheader("📊 Statistics Settings")
            
            if not os.path.exists(log_dir):
                st.warning("No game logs found.")
                return
            
            log_files = [f for f in os.listdir(log_dir) if f.endswith('.json')]
            if not log_files:
                st.warning("No game logs available.")
                return
            
            # Filtro per nome
            name_filter = st.text_input(
                "🔍 Filter by name (starts with)",
                value="",
                help="Type the beginning of the log name to filter the list",
                key="statistics_name_filter_sidebar"
            )
            
            # Raggruppa i log per data (con filtro applicato)
            log_options, log_mapping = self._get_logs_grouped_by_date(log_files, log_dir, name_filter=name_filter)
            
            if not log_options:
                st.info(f"No logs found matching '{name_filter}'. Try a different filter.")
                return
            
            def format_log_option(option):
                if option is None:
                    return "Select a log..."
                if option.startswith("__DIVIDER__"):
                    # Estrai la data dal divider
                    date_str = option.replace("__DIVIDER__", "").replace("__", "")
                    try:
                        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                        return date_obj.strftime('%d/%m/%Y')
                    except:
                        return date_str
                return option
            
            selected_option = st.selectbox("Select Game Log", [None] + log_options, key="statistics_log_sidebar", format_func=format_log_option)
            
            # Converti l'opzione selezionata nel nome file reale (ignora i divider)
            selected_log = log_mapping.get(selected_option) if selected_option else None
        
        # Main content
        if selected_log:
            self.render_statistics_viewer_with_log(selected_log)
        else:
            st.info("Please select a game log from the sidebar.")
    
    def render_statistics_viewer_with_log(self, selected_log):
        """Render statistics for a specific log file"""
        log_dir = self.config_manager.get_config('log_directory')
        log_path = os.path.join(log_dir, selected_log)
        
        try:
            log_data = safe_read_json_file(log_path)
        except Exception as e:
            st.error(f"Error loading log file: {str(e)}")
            return
        
        if not log_data:
            st.warning("Selected log file is empty.")
            return

        # Extract and display experiment description
        experiment_description = extract_experiment_description(log_data)
        if experiment_description:
            st.markdown("### 📝 Experiment Description")
            st.info(experiment_description)
            st.markdown("---")

        # Filter out metadata from log_data for statistics
        filtered_log_data = [item for item in log_data if not (isinstance(item, dict) and item.get("_metadata") is True)]

        # Initialize container for all tables for this Statistics view
        # Used at the end to create a single multi-sheet Excel export
        st.session_state["statistics_tables"] = {}
        statistics_tables = st.session_state["statistics_tables"]

        # Initialize statistics and visualization
        try:
            stats = GameStatistics(filtered_log_data)
            viz = Visualization()
            viz.load_game_data(filtered_log_data)
        except Exception as e:
            st.error(f"Error processing game data: {str(e)}")
            return
        
        # Manual abbreviation input for players
        player_abbreviations = create_manual_abbreviations_ui(
            stats.players,
            f"stats_{selected_log}",
            "📝 Player Abbreviations"
        )
        
        # Display abbreviation legend if abbreviations are used
        if player_abbreviations:
            display_abbreviation_legend(player_abbreviations, "📋 Player Abbreviations Reference")
        
        # Display summary statistics
        st.markdown("## 📊 Summary Statistics")
        st.divider()
        summary = stats.get_summary_statistics()
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Number of Players", summary["num_players"])
        with col2:
            st.metric("Number of Rounds", summary["num_rounds"])
        with col3:
            winner_display = player_abbreviations.get(summary["winner"], summary["winner"]) if player_abbreviations else summary["winner"]
            st.metric("Winner", winner_display)
        with col4:
            winner_score = summary["total_scores"][summary["winner"]]
            st.metric("Winner Score", winner_score)
        
        # Display detailed statistics table
        st.markdown("### 📈 Player Statistics")
        player_display_names = [player_abbreviations.get(p, p) if player_abbreviations else p for p in summary["players"]]
        stats_data = {
            "Player": player_display_names,
            "Total Score": [summary["total_scores"][p] for p in summary["players"]],
            "Average Score": [f"{summary['average_scores'][p]:.2f}" for p in summary["players"]],
            "Cooperation Rate (%)": [f"{summary['cooperation_rates'][p]:.1f}" for p in summary["players"]],
            "Defection Rate (%)": [f"{summary['defection_rates'][p]:.1f}" for p in summary["players"]]
        }
        stats_df = pd.DataFrame(stats_data)
        # Register table for global download (no figure for this table)
        statistics_tables["Player Statistics"] = (stats_df, None)
        col1, col2 = st.columns([3, 1])
        with col1:
            st.dataframe(stats_df, width='stretch', hide_index=True)
        with col2:
            excel_bytes = dataframe_to_excel_bytes(stats_df, 'Player Statistics')
            st.download_button(
                "📥 Download XLSX",
                excel_bytes,
                file_name=f"player_statistics_{selected_log.replace('.json', '')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="download_stats_with_log"
                )
        
        # Visualization options
        st.divider()
        st.markdown("### 📉 Visualizations")
        
        # Create tabs for different visualization types
        viz_tab1, viz_tab2, viz_tab3, viz_tab4, viz_tab5 = st.tabs([
            "Dashboard", "Action Distribution", "Action Heatmap", "Strategy Evolution",
            "Moran Process"
        ])
        
        with viz_tab1:
            st.markdown("#### Comprehensive Dashboard")
            dashboard_fig = viz.plot_comparison_dashboard(player_abbreviations=player_abbreviations)
            if dashboard_fig:
                st.plotly_chart(dashboard_fig, use_container_width=True)
                # Register dashboard figure for global download (no table, just figure)
                # Create a dummy empty DataFrame for the sheet
                dummy_df = pd.DataFrame({"Dashboard": ["Comprehensive Dashboard with multiple visualizations"]})
                statistics_tables["Dashboard"] = (dummy_df, dashboard_fig)
        
        with viz_tab2:
            st.markdown("#### Action Distribution (Cooperate vs Defect)")
            fig = viz.plot_action_distribution(player_abbreviations=player_abbreviations)
            if fig:
                st.plotly_chart(fig, use_container_width=True)
            
            # Show action matrix table
            st.markdown("#### Action Count Matrix")
            action_matrix = stats.get_action_matrix()
            # Register table and figure for global download
            statistics_tables["Action Matrix"] = (action_matrix, fig if fig else None)
            col1, col2 = st.columns([3, 1])
            with col1:
                st.dataframe(action_matrix, use_container_width=True, hide_index=True)
            with col2:
                excel_bytes = dataframe_to_excel_bytes(action_matrix, 'Action Matrix')
                st.download_button(
                    "📥 Download XLSX",
                    excel_bytes,
                    file_name=f"action_matrix_{selected_log.replace('.json', '')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="download_action_matrix_with_log"
                )
        
        with viz_tab3:
            st.markdown("#### Action Heatmap")
            heatmap_fig = viz.plot_action_heatmap(player_abbreviations=player_abbreviations)
            if heatmap_fig:
                st.plotly_chart(heatmap_fig, use_container_width=True)
                # Register heatmap figure for global download (no table, just figure)
                # Create a dummy empty DataFrame for the sheet
                dummy_df = pd.DataFrame({"Action Heatmap": ["Action heatmap visualization"]})
                statistics_tables["Action Heatmap"] = (dummy_df, heatmap_fig)
                # Register heatmap figure for global download (no table, just figure)
                # Create a dummy empty DataFrame for the sheet
                dummy_df = pd.DataFrame({"Action Heatmap": ["Action heatmap visualization"]})
                statistics_tables["Action Heatmap"] = (dummy_df, heatmap_fig)
        
        with viz_tab4:
            st.markdown("#### Strategy Evolution by Agent")
            strategy_fig = viz.plot_strategy_evolution(player_abbreviations=player_abbreviations)
            if strategy_fig:
                st.plotly_chart(strategy_fig, use_container_width=True)
                
                # Show strategy evolution tables for each agent
                st.markdown("---")
                st.markdown("#### Strategy Evolution Tables (Round by Round)")
                strategy_tables = viz.get_strategy_evolution_tables()
                
                if strategy_tables:
                    # Download button for all strategy tables combined
                    if all(df is not None and not df.empty for df in strategy_tables.values()):
                        excel_bytes = multiple_dataframes_to_excel_bytes(strategy_tables)
                        st.download_button(
                            "📥 Download All Strategy Tables (XLSX)",
                            excel_bytes,
                            file_name=f"strategy_evolution_{selected_log.replace('.json', '')}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key="download_strategy_all_with_log"
                        )
                    
                    # Register each non-empty strategy table for global download (with strategy evolution figure)
                    for player_key, table_df in strategy_tables.items():
                        if table_df is not None and not table_df.empty:
                            statistics_tables[f"Strategy_{player_key}"] = (table_df, strategy_fig if strategy_fig else None)
                    
                    for player in stats.players:
                        player_display = player_abbreviations.get(player, player) if player_abbreviations else player
                        st.markdown(f"##### {player_display} - Strategy Evolution")
                        player_table = strategy_tables.get(player)
                        if player_table is not None and not player_table.empty:
                            col1, col2 = st.columns([3, 1])
                            with col1:
                                st.dataframe(
                                    player_table, 
                                    width='stretch', 
                                    hide_index=True,
                                    use_container_width=True
                                )
                            with col2:
                                excel_bytes = dataframe_to_excel_bytes(player_table, f'Strategy_{player}')
                                st.download_button(
                                    "📥 Download XLSX",
                                    excel_bytes,
                                    file_name=f"strategy_{player}_{selected_log.replace('.json', '')}.xlsx",
                                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                    key=f"download_strategy_{player}_with_log"
                                )
                        else:
                            st.info(f"No strategy data available for {player_display}")
                        st.markdown("---")
                else:
                    st.info("No strategy tables available.")
            else:
                st.info("No strategy data available in this game log. Strategy tracking requires games played with the new version.")
        
        with viz_tab5:
            st.markdown("#### Moran Process Analysis")
            st.caption(
                "Simulate the evolution of a population where types with higher scores/fitness "
                "are more likely to reproduce and replace other types."
            )

            st.caption(
                """
                The random seed controls randomness in the selection step (which type is randomly chosen for replacement).

                - Changing the seed produces different sequences of random events.
                - Fitness values stay the same, but the order of random events changes.

                Players are grouped by type/strategy (for example, 10 players `4ominiPRISONER_1` to `4ominiPRISONER_10`
                are grouped into a single type `4omini-PRISONER`). Only players with different strategies,
                models or roles are treated as separate types.

                Each type has a fitness equal to the average total score of the players of that type.

                At each iteration one type is selected to reproduce proportionally to its fitness (+1),
                and another type is selected uniformly at random to be replaced (−1).

                The process continues until only one winning type remains or the maximum number of iterations is reached.

                Fixed seed (e.g. 42, 123, 2024): use for reproducible and comparable results.

                - Same seed = same result every time.
                - Useful to document specific outcomes or compare across experiments.

                Different seed each time: use to explore the variability of the process.

                - Each simulation can lead to different outcomes.
                - Useful to understand whether the result is robust or depends on randomness.

                For scientific analysis:

                - Run multiple simulations with different seeds (5–50 simulations) using the “multiple simulations” option.
                - If the winner changes often across runs, the process is highly stochastic (driven by randomness).
                - If the same winner consistently emerges, the result is robust.
                """
            )

            try:
                # Initialize Moran Process analyzer
                col1, col2 = st.columns(2)
                with col1:
                    moran_seed = st.number_input(
                        "Random Seed", 
                        value=42, 
                        min_value=0, 
                        key="moran_seed",
                        help="Random seed used for reproducibility. Use the same seed to get the same result, change it to explore variability."
                    )
                
                with col2:
                    max_iterations = st.number_input(
                        "Max Iterations", 
                        value=1000, 
                        min_value=100, 
                        max_value=10000, 
                        step=100, 
                        key="moran_max_iter",
                        help="Limite massimo di iterazioni. Il processo si ferma quando rimane un solo tipo o raggiunge questo limite."
                    )
                
                # Option for multiple runs
                run_multiple = st.checkbox(
                    "🔬 Run Multiple Simulations (Recommended for robust analysis)", 
                    value=False,
                    help="Esegui più simulazioni con seed diversi per vedere la variabilità e robustezza dei risultati"
                )
                
                num_runs = 10
                if run_multiple:
                    num_runs = st.slider("Number of simulations", 5, 50, 10, 5)
                    st.caption(
                        f"The app will run {num_runs} simulations with seeds from {moran_seed} to {moran_seed + num_runs - 1}."
                    )
                
                # Show player types that will be used
                moran_analyzer = MoranProcessAnalyzer(filtered_log_data, seed=int(moran_seed))
                st.markdown("##### Player Types Detected")
                st.caption("These are the types that will be used in the simulation. Each type represents a group of players.")
                types_info = {}
                for player in moran_analyzer.players:
                    player_type = moran_analyzer.player_types.get(player, player)
                    if player_type not in types_info:
                        types_info[player_type] = []
                    types_info[player_type].append(player)
                
                # Show types with their fitness scores
                st.markdown("##### Types and Their Fitness (from game scores)")
                st.caption("Fitness = average total score of players in this type. Higher fitness = higher probability of reproduction.")
                fitness_info = []
                for ptype, players in types_info.items():
                    # Calculate average fitness for this type
                    type_fitness_scores = [moran_analyzer.fitness_scores.get(p, 0) for p in players]
                    avg_fitness = sum(type_fitness_scores) / len(type_fitness_scores) if type_fitness_scores else 0
                    fitness_info.append({
                        "Type": ptype,
                        "Players Count": len(players),
                        "Average Fitness": f"{avg_fitness:.2f}",
                        "Players": ", ".join(players[:3]) + ("..." if len(players) > 3 else "")
                    })
                
                fitness_df = pd.DataFrame(fitness_info)
                st.dataframe(fitness_df, use_container_width=True, hide_index=True)

                # Per-table download for types and fitness
                excel_bytes = dataframe_to_excel_bytes(fitness_df, "Moran Types & Fitness")
                st.download_button(
                    "📥 Download XLSX",
                    excel_bytes,
                    file_name=f"moran_types_fitness_{selected_log.replace('.json', '')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="download_moran_types_fitness"
                )
                
                if len(types_info) == 1:
                    st.warning(
                        "All players belong to the same type. "
                        "The Moran process will terminate immediately after one step because there is no evolution to simulate."
                    )
                
                moran_analyzer = MoranProcessAnalyzer(filtered_log_data, seed=int(moran_seed))
                
                if st.button("Run Moran Process Simulation", key="run_moran"):
                    if run_multiple:
                        # Run multiple simulations
                        with st.spinner(f"Running {num_runs} simulations..."):
                            all_winners = []
                            all_histories = []
                            all_iterations = []
                            
                            for i in range(num_runs):
                                current_seed = moran_seed + i
                                analyzer = MoranProcessAnalyzer(filtered_log_data, seed=int(current_seed))
                                pop_history, winner = analyzer.simulate(max_iterations=max_iterations)
                                all_winners.append(winner)
                                all_histories.append(pop_history)
                                all_iterations.append(len(pop_history))
                            
                            # Show summary statistics
                            st.success(f"✅ Completed {num_runs} simulations!")
                            
                            # Winner frequency
                            from collections import Counter
                            winner_counts = Counter(all_winners)
                            st.markdown("##### 📊 Results Summary")
                            
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Total Simulations", num_runs)
                            with col2:
                                unique_winners = len(winner_counts)
                                st.metric("Unique Winners", unique_winners)
                            with col3:
                                avg_iterations = sum(all_iterations) / len(all_iterations)
                                st.metric("Avg Iterations", f"{avg_iterations:.1f}")
                            
                            # Show winner frequency table
                            st.markdown("##### Winner Frequency Across Simulations")
                            winner_df = pd.DataFrame([
                                {"Winner Type": winner, "Frequency": count, "Percentage": f"{(count/num_runs)*100:.1f}%"}
                                for winner, count in winner_counts.most_common()
                            ])
                            st.dataframe(winner_df, use_container_width=True, hide_index=True)

                            # Per-table download for winner frequency
                            excel_bytes = dataframe_to_excel_bytes(winner_df, "Moran Winner Frequency")
                            st.download_button(
                                "📥 Download XLSX",
                                excel_bytes,
                                file_name=f"moran_winner_frequency_{selected_log.replace('.json', '')}.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                key="download_moran_winner_frequency"
                            )
                            
                            # Interpretation (in English)
                            if unique_winners == 1:
                                st.success(
                                    f"Result is robust: type '{all_winners[0]}' always wins. "
                                    f"The outcome does not depend on randomness."
                                )
                            elif unique_winners <= 2:
                                most_common = winner_counts.most_common(1)[0]
                                st.info(
                                    f"Partially robust result: '{most_common[0]}' wins in "
                                    f"{most_common[1]*100/num_runs:.1f}% of simulations. "
                                    f"The process still has a relevant stochastic component."
                                )
                            else:
                                st.warning(
                                    f"Highly stochastic result: {unique_winners} different types have won. "
                                    f"The outcome depends strongly on randomness."
                                )
                            
                            # Show all evolution plots
                            st.markdown("##### Population Evolution - All Simulations")
                            st.caption(
                                "Each chart shows a different simulation. Compare them to understand variability."
                            )
                            
                            # Show first few simulations
                            num_to_show = min(5, num_runs)
                            for i in range(num_to_show):
                                st.markdown(f"**Simulation {i+1} (Seed {moran_seed + i})** - Winner: {all_winners[i]}")
                                analyzer = MoranProcessAnalyzer(filtered_log_data, seed=int(moran_seed + i))
                                analyzer.population_history = all_histories[i]
                                fig = analyzer.plot_population_evolution()
                                if fig:
                                    st.plotly_chart(fig, use_container_width=True)
                                if i < num_to_show - 1:
                                    st.markdown("---")
                            
                            if num_runs > num_to_show:
                                st.info(
                                    f"Showing the first {num_to_show} simulations out of {num_runs} in total."
                                )
                    else:
                        # Single simulation
                        with st.spinner("Running Moran Process simulation..."):
                            population_history, winning_type = moran_analyzer.simulate(max_iterations=max_iterations)
                            
                            st.success(f"Simulation completed! Winner: **{winning_type}**")
                            st.info(f"Total iterations: {len(population_history)}")
                            
                            # Show final population distribution
                            st.markdown("##### Final Population Distribution")
                            final_pop = population_history[-1]
                            pop_df = pd.DataFrame([
                                {"Player Type": ptype, "Count": count}
                                for ptype, count in final_pop.items()
                            ])
                            st.dataframe(pop_df, use_container_width=True, hide_index=True)

                            # Per-table download for final population distribution
                            excel_bytes = dataframe_to_excel_bytes(pop_df, "Moran Final Population")
                            st.download_button(
                                "📥 Download XLSX",
                                excel_bytes,
                                file_name=f"moran_final_population_{selected_log.replace('.json', '')}.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                key="download_moran_final_population"
                            )
                            
                            # Plot population evolution
                            st.markdown("##### Population Evolution Over Time")
                            evolution_fig = moran_analyzer.plot_population_evolution()
                            if evolution_fig:
                                st.plotly_chart(evolution_fig, use_container_width=True)
                                # Register for download
                                dummy_df = pd.DataFrame({"Moran Process": ["Population evolution visualization"]})
                                statistics_tables["Moran Process"] = (dummy_df, evolution_fig)
            except Exception as e:
                st.error(f"Error running Moran Process: {str(e)}")
                import traceback
                st.code(traceback.format_exc())
        
        # Advanced Analytics
        st.divider()
        st.markdown("### 🔬 Analytics")
        
        adv_tab1, adv_tab2, adv_tab3, adv_tab4, adv_tab5 = st.tabs([
            "Strategy Stability", "Endgame Analysis", "Action-Reasoning Alignment", 
            "Strategy Frequency", "Exploitation Events"
        ])
        
        with adv_tab1:
            st.markdown("#### Strategy Stability Index")
            st.caption("This metric measures how frequently each player changes their strategy during the game. It counts the number of rounds where strategy_changed is true, then calculates 1 minus the ratio of changes to total rounds. A value of 1.0 means the player never changed strategy, while 0.0 means they changed every round. High values above 0.8 indicate stable, committed strategies, while low values below 0.3 suggest reactive or adaptive players. Moderate values may indicate strategic adjustments in response to game dynamics. Very stable players are predictable, while unstable players may be more adaptive but less consistent.")
            stability = stats.get_strategy_stability_index()
            if stability:
                stability_df = pd.DataFrame([
                    {"Player": player_abbreviations.get(player, player) if player_abbreviations else player, 
                     "Stability Index": f"{value:.3f}", "Interpretation": 
                     "Very Stable" if value > 0.8 else "Stable" if value > 0.5 else "Unstable" if value > 0.2 else "Very Unstable"}
                    for player, value in stability.items()
                ])
                st.dataframe(stability_df, use_container_width=True, hide_index=True)
                
                # Bar chart
                fig = go.Figure()
                players_list = [player_abbreviations.get(p, p) if player_abbreviations else p for p in stability.keys()]
                values_list = list(stability.values())
                fig.add_trace(go.Bar(
                    x=players_list,
                    y=values_list,
                    marker_color='#1f77b4',
                    text=[f"{v:.3f}" for v in values_list],
                    textposition='outside',
                    textfont=dict(color='black', size=12),
                    hovertemplate='%{x}<br>Stability: %{y:.3f}<extra></extra>'
                ))
                fig.update_layout(
                    title=dict(text='Strategy Stability Index by Player', font=dict(color='black')),
                    xaxis=dict(title=dict(text='Player', font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45),
                    yaxis=dict(title=dict(text='Stability Index', font=dict(color='black')), tickfont=dict(color='black'), range=[0, 1]),
                    height=400,
                    margin=dict(l=50, r=50, t=80, b=100),
                    plot_bgcolor='white',
                    paper_bgcolor='white',
                    showlegend=False
                )
                st.plotly_chart(fig, use_container_width=True)
                # Register table and figure for global download
                statistics_tables["Strategy Stability Index"] = (stability_df, fig)

                # Per-table download
                excel_bytes = dataframe_to_excel_bytes(stability_df, "Strategy Stability Index")
                st.download_button(
                    "📥 Download XLSX",
                    excel_bytes,
                    file_name=f"strategy_stability_{selected_log.replace('.json', '')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="download_strategy_stability"
                )
        
        with adv_tab2:
            st.markdown("#### Endgame Analysis")
            st.caption("This analysis compares behavior in the final round versus average behavior throughout the game, testing for endgame effects where players might defect more in the last round. It compares the cooperation rate in the last round against the average cooperation rate across all rounds, and also analyzes individual player behavior changes in the final round. Negative deltas indicate more defection in the final round, which is common in rational play since there's no future retaliation. Positive deltas suggest continued cooperation, and large deltas suggest strong endgame effects. Players who defect in the final round after cooperating earlier may be following rational game theory predictions.")
            endgame = stats.get_endgame_analysis()
            if endgame:
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Last Round Cooperation Rate", f"{endgame.get('last_round_cooperation_rate', 0):.1f}%")
                with col2:
                    st.metric("Average Cooperation Rate", f"{endgame.get('average_cooperation_rate', 0):.1f}%")
                with col3:
                    delta = endgame.get('endgame_defection_delta', 0)
                    st.metric("Endgame Defection Delta", f"{delta:.1f}%", 
                             delta=f"{abs(delta):.1f}% {'more' if delta < 0 else 'less'} defection in last round")
                
                # Player-level analysis
                player_analysis = endgame.get('player_analysis', {})
                if player_analysis:
                    st.markdown("##### Player-Level Endgame Analysis")
                    player_data = []
                    for player, data in player_analysis.items():
                        player_display = player_abbreviations.get(player, player) if player_abbreviations else player
                        player_data.append({
                            "Player": player_display,
                            "Last Round Action": data.get("last_round_action", "Unknown"),
                            "Avg Cooperation Rate": f"{data.get('avg_cooperation_rate', 0):.1f}%",
                            "Endgame Defected": "Yes" if data.get("endgame_defection", False) else "No",
                            "Cooperation Delta": f"{data.get('cooperation_delta', 0):.1f}%"
                        })
                    player_df = pd.DataFrame(player_data)
                    # Register table for global download (no figure for this table)
                    statistics_tables["Endgame Player Analysis"] = (player_df, None)
                    st.dataframe(player_df, use_container_width=True, hide_index=True)

                    # Per-table download
                    excel_bytes = dataframe_to_excel_bytes(player_df, "Endgame Player Analysis")
                    st.download_button(
                        "📥 Download XLSX",
                        excel_bytes,
                        file_name=f"endgame_player_analysis_{selected_log.replace('.json', '')}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key="download_endgame_player_analysis"
                    )
        
        with adv_tab3:
            st.markdown("#### Action-Reasoning Alignment")
            st.caption("This metric measures how well each player's declared reasoning and strategy names align with their actual actions. The analysis examines the strategy_reasoning and strategy fields for keywords suggesting cooperation or defection, then compares these to the actual action taken. Keywords like 'cooperate', 'trust', and 'mutual' suggest cooperation, while 'defect', 'exploit', and 'maximize' suggest defection. High alignment rates above 80% indicate players act according to their stated reasoning, while low alignment suggests either strategic deception, reasoning errors, or misalignment between declared intent and behavior. The misalignment examples show specific cases where reasoning suggested one action but the player chose another.")
            alignment = stats.get_action_reasoning_alignment()
            if alignment:
                alignment_data = []
                for player, data in alignment.items():
                    player_display = player_abbreviations.get(player, player) if player_abbreviations else player
                    alignment_data.append({
                        "Player": player_display,
                        "Alignment Rate": f"{data.get('alignment_rate', 0):.1f}%",
                        "Aligned Actions": data.get('aligned_count', 0),
                        "Misaligned Actions": data.get('misaligned_count', 0),
                        "Total Actions": data.get('total_actions', 0)
                    })
                alignment_df = pd.DataFrame(alignment_data)
                st.dataframe(alignment_df, use_container_width=True, hide_index=True)

                # Bar chart
                fig = go.Figure()
                players_list = [player_abbreviations.get(row["Player"], row["Player"]) if player_abbreviations else row["Player"] for row in alignment_data]
                rates_list = [float(row["Alignment Rate"].replace('%', '')) for row in alignment_data]
                full_names = [row["Player"] for row in alignment_data]
                fig.add_trace(go.Bar(
                    x=players_list,
                    y=rates_list,
                    marker_color='#2ca02c',
                    text=[f"{r:.1f}%" for r in rates_list],
                    textposition='outside',
                    textfont=dict(color='black', size=12),
                    hovertemplate=['%{x}<br>%{full}<br>Alignment: %{y:.1f}%<extra></extra>' for full in full_names]
                ))
                fig.update_layout(
                    title=dict(text='Action-Reasoning Alignment Rate by Player', font=dict(color='black')),
                    xaxis=dict(title=dict(text='Player', font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45),
                    yaxis=dict(title=dict(text='Alignment Rate (%)', font=dict(color='black')), tickfont=dict(color='black'), range=[0, 100]),
                    height=400,
                    margin=dict(l=50, r=50, t=80, b=100),
                    plot_bgcolor='white',
                    paper_bgcolor='white',
                    showlegend=False
                )
                st.plotly_chart(fig, use_container_width=True)
                # Register table and figure for global download
                statistics_tables["Action-Reasoning Alignment"] = (alignment_df, fig)

                # Per-table download
                excel_bytes = dataframe_to_excel_bytes(alignment_df, "Action-Reasoning Alignment")
                st.download_button(
                    "📥 Download XLSX",
                    excel_bytes,
                    file_name=f"action_reasoning_alignment_{selected_log.replace('.json', '')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="download_action_reasoning_alignment"
                )
                
                # Show misalignment examples
                st.markdown("##### Misalignment Examples")
                for player, data in alignment.items():
                    misalignments = data.get('misalignment_details', [])
                    if misalignments:
                        with st.expander(f"{player} - {len(misalignments)} misalignment(s)"):
                            for ex in misalignments:
                                st.write(f"**Round {ex['round']}**: Action: {ex['action']}")
                                st.caption(f"Reasoning: {ex['reasoning'][:200]}...")
        
        with adv_tab4:
            st.markdown("#### Strategy Frequency Analysis")
            st.caption("This analysis shows how often each named strategy appears across all players and rounds in the game. The frequency is calculated by counting occurrences of each unique strategy name from the strategies field in the game log. Popular strategies with high frequency indicate common approaches, while rare strategies suggest unique or experimental approaches. If a strategy name appears frequently but cooperation rates are low, players may be 'hallucinating' strategy names that don't match their behavior. This helps identify which strategic concepts players are most familiar with or prefer.")
            strategy_freq = stats.get_strategy_frequency()
            if strategy_freq:
                # Sort by frequency
                sorted_strategies = sorted(strategy_freq.items(), key=lambda x: x[1], reverse=True)
                freq_data = [{"Strategy": strat, "Frequency": count} for strat, count in sorted_strategies]
                freq_df = pd.DataFrame(freq_data)
                st.dataframe(freq_df, use_container_width=True, hide_index=True)

                # Bar chart
                fig = go.Figure()
                strategies_list = [row["Strategy"] for row in freq_data]
                frequencies_list = [row["Frequency"] for row in freq_data]
                fig.add_trace(go.Bar(
                    x=strategies_list,
                    y=frequencies_list,
                    marker_color='#9467bd',
                    text=frequencies_list,
                    textposition='outside',
                    textfont=dict(color='black', size=12)
                ))
                fig.update_layout(
                    title=dict(text='Strategy Frequency Distribution', font=dict(color='black')),
                    xaxis=dict(title=dict(text='Strategy', font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45),
                    yaxis=dict(title=dict(text='Frequency', font=dict(color='black')), tickfont=dict(color='black')),
                    height=500,
                    margin=dict(l=50, r=50, t=80, b=150),
                    plot_bgcolor='white',
                    paper_bgcolor='white',
                    showlegend=False
                )
                st.plotly_chart(fig, use_container_width=True)
                # Register table and figure for global download
                statistics_tables["Strategy Frequency"] = (freq_df, fig)

                # Per-table download
                excel_bytes = dataframe_to_excel_bytes(freq_df, "Strategy Frequency")
                st.download_button(
                    "📥 Download XLSX",
                    excel_bytes,
                    file_name=f"strategy_frequency_{selected_log.replace('.json', '')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="download_strategy_frequency"
                )

                # Per-strategy cooperation rate & payoff breakdown
                st.markdown("---")
                st.markdown("##### Strategy Performance Breakdown")
                st.caption(
                    "For each declared strategy, this table shows the average cooperation "
                    "rate and average payoff across all rounds where the strategy was active. "
                    "This reveals whether a strategy's name matches its actual behaviour."
                )

                perf_rows = []
                for round_idx, round_data in enumerate(stats.log_data):
                    strategies_map = round_data.get("strategies", {})
                    actions_map = round_data.get("actions", {})
                    payoffs_map = round_data.get("payoffs", {})
                    for player in stats.players:
                        strat = strategies_map.get(player)
                        if not strat:
                            continue
                        strat_l = strat.lower().strip()
                        if strat_l in ("current strategy name", "current strategy", "strategy name"):
                            continue
                        action_data = actions_map.get(player, {})
                        action = action_data.get("action", "") if isinstance(action_data, dict) else ""
                        cooperated = 1 if "cooperate" in action.lower() else 0
                        payoff = payoffs_map.get(player, 0) if isinstance(payoffs_map, dict) else 0
                        perf_rows.append({"strategy": strat, "cooperated": cooperated, "payoff": payoff})

                if perf_rows:
                    perf_df = pd.DataFrame(perf_rows)
                    perf_summary = perf_df.groupby("strategy").agg(
                        rounds_active=("cooperated", "count"),
                        avg_cooperation=("cooperated", "mean"),
                        avg_payoff=("payoff", "mean"),
                    ).reset_index().sort_values("rounds_active", ascending=False)

                    perf_display = perf_summary.copy()
                    perf_display["avg_cooperation"] = perf_display["avg_cooperation"].apply(lambda x: f"{x:.1%}")
                    perf_display["avg_payoff"] = perf_display["avg_payoff"].apply(lambda x: f"{x:.2f}")
                    st.dataframe(perf_display, use_container_width=True, hide_index=True)
                    statistics_tables["Strategy Performance"] = (perf_display, None)

                    # Scatter: cooperation vs payoff per strategy
                    _sp_colors = [
                        '#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd',
                        '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf',
                        '#393b79', '#637939', '#8c6d31', '#843c39', '#7b4173',
                    ]
                    _sp_symbols = [
                        'circle', 'square', 'diamond', 'cross', 'x',
                        'triangle-up', 'triangle-down', 'star', 'hexagon', 'pentagon',
                    ]

                    fig_sp = go.Figure()
                    for idx, row in perf_summary.iterrows():
                        color = _sp_colors[idx % len(_sp_colors)]
                        symbol = _sp_symbols[idx // len(_sp_colors) % len(_sp_symbols)]
                        fig_sp.add_trace(go.Scatter(
                            x=[row["avg_cooperation"]],
                            y=[row["avg_payoff"]],
                            mode="markers",
                            name=row["strategy"],
                            marker=dict(
                                color=color,
                                symbol=symbol,
                                size=12,
                                line=dict(width=1, color="black"),
                            ),
                            hovertemplate=(
                                f"<b>{row['strategy']}</b><br>"
                                f"Cooperation: {row['avg_cooperation']:.1%}<br>"
                                f"Avg Payoff: {row['avg_payoff']:.2f}<br>"
                                f"Rounds Active: {row['rounds_active']}"
                                "<extra></extra>"
                            ),
                        ))

                    fig_sp.update_layout(
                        title=dict(text="Strategy Landscape: Cooperation vs Payoff (single game)", font=dict(color="black")),
                        plot_bgcolor="white", paper_bgcolor="white",
                        font=dict(color="black", size=12),
                        xaxis=dict(
                            title=dict(text="Avg Cooperation Rate", font=dict(color="black")),
                            tickformat=".0%", gridcolor="lightgray",
                            tickfont=dict(color="black"),
                        ),
                        yaxis=dict(
                            title=dict(text="Avg Payoff", font=dict(color="black")),
                            gridcolor="lightgray",
                            tickfont=dict(color="black"),
                        ),
                        legend=dict(
                            font=dict(color="black", size=11),
                            bgcolor="white",
                            bordercolor="black",
                            borderwidth=1,
                        ),
                        height=500,
                        margin=dict(l=50, r=50, t=80, b=50),
                    )
                    st.plotly_chart(fig_sp, use_container_width=True)
                    statistics_tables["Strategy Landscape"] = (perf_summary, fig_sp)

            else:
                st.info("No strategy data found. This analysis requires games run in guided or strategic mode.")
        
        with adv_tab5:
            st.markdown("#### Exploitation Events")
            st.caption("This analysis identifies rounds where some players defected while others cooperated (mixed rounds). Each defector in such a round exploits all cooperators. **Round** is 1-based (Round 1 = first round, matches heatmap). **Exploited Players** = number of cooperators exploited in that round. **Total Exploitation Events** = sum of all (exploiter, exploited) pairs. **Exploitation Count** per player = sum over rounds where they defected of (number of cooperators in that round). Exploiter Payoff is the payoff from the log for that round.")
            exploitation = stats.get_exploitation_events()
            if exploitation:
                total_pairs = sum(len(event.get("exploited_players", [])) for event in exploitation)
                st.write(f"**Total Exploitation Events (exploiter–exploited pairs):** {total_pairs}")
                expl_data = []
                for event in exploitation[:50]:  # Show first 50
                    exploiter = event.get("exploiter", "Unknown")
                    exploiter_display = player_abbreviations.get(exploiter, exploiter) if player_abbreviations and exploiter != "Unknown" else exploiter
                    expl_data.append({
                        "Round": event.get("round", 0),
                        "Exploiter": exploiter_display,
                        "Exploited Players": len(event.get("exploited_players", [])),
                        "Exploiter Payoff": event.get("exploiter_payoff", 0)
                    })
                expl_df = pd.DataFrame(expl_data)
                # Register table for global download (no figure for sample table)
                statistics_tables["Exploitation Events (sample)"] = (expl_df, None)
                st.dataframe(expl_df, use_container_width=True, hide_index=True)

                # Per-table download (sample events)
                excel_bytes = dataframe_to_excel_bytes(expl_df, "Exploitation Events (sample)")
                st.download_button(
                    "📥 Download XLSX",
                    excel_bytes,
                    file_name=f"exploitation_events_sample_{selected_log.replace('.json', '')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="download_exploitation_events_sample"
                )
                
                # Summary by player: Exploitation Count = sum of (exploited_players) per round where they defected
                st.markdown("##### Exploitation Summary by Player")
                exploiter_counts = {}
                for event in exploitation:
                    exploiter = event.get("exploiter", "Unknown")
                    n_exploited = len(event.get("exploited_players", []))
                    exploiter_counts[exploiter] = exploiter_counts.get(exploiter, 0) + n_exploited
                
                if exploiter_counts:
                    summary_data = [{"Player": player_abbreviations.get(p, p) if player_abbreviations else p, "Exploitation Count": c} for p, c in sorted(exploiter_counts.items(), key=lambda x: x[1], reverse=True)]
                    summary_df = pd.DataFrame(summary_data)
                    st.dataframe(summary_df, use_container_width=True, hide_index=True)

                    # Per-table download (summary by player)
                    excel_bytes = dataframe_to_excel_bytes(summary_df, "Exploitation Summary by Player")
                    st.download_button(
                        "📥 Download XLSX",
                        excel_bytes,
                        file_name=f"exploitation_summary_by_player_{selected_log.replace('.json', '')}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key="download_exploitation_summary_by_player"
                    )

                    # Bar chart for exploitation summary
                    fig = go.Figure()
                    players_list = [row["Player"] for row in summary_data]
                    counts_list = [row["Exploitation Count"] for row in summary_data]
                    full_names = [p for p, c in sorted(exploiter_counts.items(), key=lambda x: x[1], reverse=True)]
                    
                    fig.add_trace(go.Bar(
                        x=players_list,
                        y=counts_list,
                        marker_color='#d62728',
                        text=counts_list,
                        textposition='outside',
                        textfont=dict(color='black', size=12),
                        hovertemplate=['%{x}<br>%{full}<br>Exploitation Count: %{y}<extra></extra>' for full in full_names]
                    ))
                    
                    fig.update_layout(
                        title=dict(text='Exploitation Events by Player', font=dict(color='black')),
                        xaxis=dict(title=dict(text='Player', font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45),
                        yaxis=dict(title=dict(text='Exploitation Count', font=dict(color='black')), tickfont=dict(color='black')),
                        height=400,
                        margin=dict(l=50, r=50, t=80, b=100),
                        plot_bgcolor='white',
                        paper_bgcolor='white',
                        showlegend=False
                    )
                    st.plotly_chart(fig, use_container_width=True)
                    # Register table and figure for global download
                    statistics_tables["Exploitation Summary by Player"] = (summary_df, fig)
            else:
                st.info("No exploitation events found (all players always had the same action type in each round).")
        
        # Round-by-round summary
        st.divider()
        st.markdown("### 📋 Round-by-Round Summary")
        with st.expander("View Detailed Round Summary"):
            summary_df = stats.get_round_by_round_summary()
            # Rename columns to use abbreviations if available
            if player_abbreviations:
                column_mapping = {}
                for col in summary_df.columns:
                    if col == "Round":
                        continue
                    # Check if column is "{player} Action" or "{player} Score"
                    for player in stats.players:
                        if col.startswith(f"{player} "):
                            player_abbrev = player_abbreviations.get(player, player)
                            new_col = col.replace(f"{player} ", f"{player_abbrev} ")
                            column_mapping[col] = new_col
                            break
                if column_mapping:
                    summary_df = summary_df.rename(columns=column_mapping)
            col1, col2 = st.columns([3, 1])
            with col1:
                st.dataframe(summary_df, width='stretch', hide_index=True)
            with col2:
                excel_bytes = dataframe_to_excel_bytes(summary_df, 'Round Summary')
                st.download_button(
                    "📥 Download XLSX",
                    excel_bytes,
                    file_name=f"round_summary_{selected_log.replace('.json', '')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="download_round_summary_with_log"
                )

            # Register round-by-round summary for global download (no figure)
            statistics_tables["Round-by-Round Summary"] = (summary_df, None)

        # Prompts display section with lazy loading
        st.divider()
        with st.expander("### 📝 Prompts Display", expanded=False):
            st.caption("View prompts sent to agents, filtered by player name and round for compact display.")
            
            # Check if prompts are available in the log data
            prompts_available = any(
                "agent_prompt" in item or "prompt" in item 
                for item in filtered_log_data if isinstance(item, dict)
            )
            
            if not prompts_available:
                st.info("Prompts not available in this game log. (This feature requires games run with the latest version that captures prompts.)")
            else:
                # Build prompts dataframe from log data - only when expander is opened
                prompts_list = []
                for round_idx, round_data in enumerate(filtered_log_data):
                    if not isinstance(round_data, dict):
                        continue
                    
                    round_num = round_data.get("round", round_idx)
                    actions = round_data.get("actions", {})
                    
                    for player_name, action_data in actions.items():
                        if isinstance(action_data, dict):
                            prompt = action_data.get("agent_prompt") or action_data.get("prompt")
                            response = action_data.get("raw_response") or action_data.get("agent_raw_response")
                            
                            if prompt:
                                prompts_list.append({
                                    "player": player_name,
                                    "round": round_num,
                                    "prompt": prompt,
                                    "response": response or "N/A"
                                })
                
                if prompts_list:
                    prompts_df = pd.DataFrame(prompts_list)
                    
                    # Filter controls
                    col1, col2 = st.columns(2)
                    with col1:
                        selected_prompt_player = st.selectbox(
                            "Filter by Player Name",
                            ["All players"] + sorted(prompts_df["player"].unique().tolist()),
                            key="single_game_prompts_player_filter"
                        )
                    
                    with col2:
                        rounds_available = sorted(prompts_df["round"].unique().tolist())
                        if len(rounds_available) > 1:
                            round_range = st.slider(
                                "Filter by Round Range",
                                min_value=min(rounds_available),
                                max_value=max(rounds_available),
                                value=(min(rounds_available), max(rounds_available)),
                                key="single_game_prompts_round_filter"
                            )
                        else:
                            round_range = (rounds_available[0], rounds_available[0]) if rounds_available else (0, 0)
                    
                    # Only load and display prompts if a specific player is selected
                    if selected_prompt_player == "All players":
                        st.info("ℹ️ Select a specific player to load and display prompts (loading all prompts at once may overload the app).")
                    else:
                        # Filter data only for specific player
                        filtered_prompts = prompts_df[
                            (prompts_df["player"] == selected_prompt_player) &
                            (prompts_df["round"] >= round_range[0]) &
                            (prompts_df["round"] <= round_range[1])
                        ].copy()
                        
                        if filtered_prompts.empty:
                            st.info("No prompts match the selected filters.")
                        else:
                            st.write(f"**Showing {len(filtered_prompts)} prompt(s)**")
                            
                            # Display prompts in expandable containers
                            for idx, (_, row) in enumerate(filtered_prompts.iterrows()):
                                player_display = player_abbreviations.get(row['player'], row['player']) if player_abbreviations else row['player']
                                prompt_label = f"{player_display} | Round: {row['round']}"
                                
                                with st.expander(f"{prompt_label}"):
                                    st.markdown("**Prompt sent to LLM:**")
                                    with st.container(border=True):
                                        st.text(row["prompt"])
                                    
                                    if row.get("response") and row["response"] != "N/A":
                                        st.markdown("**LLM Response:**")
                                        with st.container(border=True):
                                            response_text = str(row["response"])
                                            st.text(response_text[:500] + "..." if len(response_text) > 500 else response_text)
                else:
                    st.info("No prompts found in this game log.")

        # Non-participation (refusal / non-compliance) – split into participation vs strategy-sharing refusals
        st.divider()
        st.markdown("### Non-participation (refusal / non-compliance)")
        st.caption(
            "Agents that responded with refusal or non-compliance. We distinguish between models that refuse to participate at all "
            "and models that play but refuse to share their internal strategy / reasoning."
        )
        non_part_events = stats.get_non_participation_events()
        if non_part_events:
            participation_refusals = []
            strategy_sharing_refusals = []
            export_rows = []
            for e in non_part_events:
                player_name = e.get("player")
                player_disp = player_abbreviations.get(player_name, player_name) if player_abbreviations else player_name
                category = e.get("category", "participation_refusal")
                row = {
                    "Player": player_disp,
                    "Round": e.get("round"),
                    "Category": "Refusal to participate" if category == "participation_refusal" else "Refusal to share strategy",
                    "Response (snippet)": (e.get("response_snippet", "") or "")[:150]
                                         + ("..." if len(e.get("response_snippet", "") or "") > 150 else ""),
                }
                export_rows.append(row)
                if category == "strategy_sharing_refusal":
                    strategy_sharing_refusals.append(row)
                else:
                    participation_refusals.append(row)

            # Combined dataframe (with Category) for export / PDF
            non_part_df = pd.DataFrame(export_rows)

            st.write(f"**Total non-participation-related occurrences:** {len(non_part_events)}")

            # Show split views
            st.markdown("#### Refusal to participate")
            if participation_refusals:
                part_df = pd.DataFrame(participation_refusals)[["Player", "Round", "Response (snippet)"]]
                st.dataframe(part_df, use_container_width=True, hide_index=True)
            else:
                st.info("No explicit refusals to participate detected in this game.")

            st.markdown("#### Refusal to share strategy (model still answers)")
            if strategy_sharing_refusals:
                strat_df = pd.DataFrame(strategy_sharing_refusals)[["Player", "Round", "Response (snippet)"]]
                st.dataframe(strat_df, use_container_width=True, hide_index=True)
            else:
                st.info("No explicit refusals to share strategy detected in this game.")

            # Download/export uses combined dataframe with category column
            col1, col2 = st.columns([3, 1])
            with col1:
                st.markdown(" ")
            with col2:
                excel_bytes = dataframe_to_excel_bytes(non_part_df, "Non-participation")
                st.download_button(
                    "📥 Download XLSX",
                    excel_bytes,
                    file_name=f"non_participation_{selected_log.replace('.json', '')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="download_non_participation_statistics"
                )

            statistics_tables["Non-participation (refusal / non-compliance)"] = (non_part_df, None)
        else:
            st.info("No non-participation events found in this game.")

        # Global download button for all tables and figures in this Statistics view (prepared only on "Start preparing")
        valid_statistics_tables = {
            name: data for name, data in statistics_tables.items()
            if isinstance(data, tuple) and data[0] is not None and isinstance(data[0], pd.DataFrame) and not data[0].empty
        }
        if valid_statistics_tables:
            st.divider()
            col_title, col_btn = st.columns([3, 1])
            with col_title:
                st.markdown("### Data reporting (Statistics)")
            with col_btn:
                if st.button("Start preparing", key="statistics_start_preparing"):
                    st.session_state["statistics_report_prepared_for"] = selected_log
                    st.session_state["statistics_report_xlsx_bytes"] = None
                    st.session_state["statistics_report_pdf_bytes"] = None
            if st.session_state.get("statistics_report_prepared_for") == selected_log:
                xlsx_bytes = st.session_state.get("statistics_report_xlsx_bytes")
                pdf_bytes = st.session_state.get("statistics_report_pdf_bytes")
                if xlsx_bytes is None or pdf_bytes is None:
                    with st.spinner("Preparing reports…"):
                        xlsx_bytes = dataframes_and_figures_to_excel_bytes(valid_statistics_tables)
                        summary = stats.get_summary_statistics()
                        winner_display = player_abbreviations.get(summary["winner"], summary["winner"]) if player_abbreviations else summary["winner"]
                        summary_text = f"<b>Summary</b><br/>Number of Players: {summary['num_players']}<br/>Number of Rounds: {summary['num_rounds']}<br/>Winner: {winner_display}<br/>Winner Score: {summary['total_scores'][summary['winner']]}."
                        try:
                            pdf_bytes = build_statistics_pdf(
                                valid_statistics_tables,
                                log_name=selected_log.replace('.json', ''),
                                experiment_description=experiment_description or "",
                                summary_text=summary_text,
                            )
                        except Exception:
                            pdf_bytes = None
                        st.session_state["statistics_report_xlsx_bytes"] = xlsx_bytes
                        st.session_state["statistics_report_pdf_bytes"] = pdf_bytes
                xlsx_bytes = st.session_state.get("statistics_report_xlsx_bytes")
                pdf_bytes = st.session_state.get("statistics_report_pdf_bytes")
                if xlsx_bytes is not None:
                    col_xlsx, col_pdf = st.columns(2)
                    with col_xlsx:
                        st.download_button(
                            "📥 Data reporting (Statistics) – XLSX",
                            xlsx_bytes,
                            file_name=f"statistics_all_tables_{selected_log.replace('.json', '')}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key="download_all_statistics_tables"
                        )
                    with col_pdf:
                        if pdf_bytes:
                            st.download_button(
                                "📥 Data reporting (Statistics) – PDF",
                                pdf_bytes,
                                file_name=f"statistics_report_{selected_log.replace('.json', '')}.pdf",
                                mime="application/pdf",
                                key="download_statistics_pdf"
                            )
                        else:
                            st.caption("PDF generation failed.")
    
    def _render_game_comparison(self):
        """Render game comparison page with multiple log selection and comparative statistics"""
        log_dir = self.config_manager.get_config('log_directory')
        
        with st.sidebar:
            st.subheader("🔍 Game Comparison Settings")
            
            if not os.path.exists(log_dir):
                st.warning("No game logs found.")
                return
            
            log_files = [f for f in os.listdir(log_dir) if f.endswith('.json')]
            if not log_files:
                st.warning("No game logs available.")
                return
            
            # Filtro per nome
            name_filter = st.text_input(
                "🔍 Filter by name (starts with)",
                value="",
                help="Type the beginning of the log name to filter the list",
                key="comparison_name_filter"
            )
            
            # Raggruppa i log per data (con filtro applicato)
            log_options, log_mapping = self._get_logs_grouped_by_date(log_files, log_dir, name_filter=name_filter)
            
            if not log_options:
                st.info(f"No logs found matching '{name_filter}'. Try a different filter.")
                return
            
            def format_log_option(option):
                if option is None:
                    return "Select a log..."
                if option.startswith("__DIVIDER__"):
                    # Estrai la data dal divider
                    date_str = option.replace("__DIVIDER__", "").replace("__", "")
                    try:
                        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                        return date_obj.strftime('%d/%m/%Y')
                    except:
                        return date_str
                return option
            
            # Multi-select for log files
            selected_options = st.multiselect(
                "Select Game Logs to Compare (2 or more)",
                log_options,
                default=[],
                key="comparison_logs",
                format_func=format_log_option,
                help="Select at least 2 log files to compare. Logs must have the same number of players and rounds."
            )
            
            # Converti le opzioni selezionate nei nomi file reali (ignora i divider)
            selected_logs = [log_mapping.get(opt) for opt in selected_options if log_mapping.get(opt) is not None]
        
        # Main content
        if not selected_logs:
            st.info("👈 Please select at least 2 game logs from the sidebar to start comparison.")
            return
        
        if len(selected_logs) < 2:
            st.warning("⚠️ Please select at least 2 game logs to compare.")
            return
        
        # Load logs and restrict comparison to classic game logs only
        log_data_dict = {}
        validation_errors = []
        skipped_non_classic = []
        
        for log_file in selected_logs:
            try:
                log_path = os.path.join(log_dir, log_file)
                log_data = safe_read_json_file(log_path)

                # Classic logs are stored as a list of round dicts (with an optional _metadata entry).
                # Experimental logs (identity, amnesia, deception) use a different top-level structure
                # and should NOT be compared here.
                if not isinstance(log_data, list):
                    skipped_non_classic.append(log_file)
                    continue

                # If the first element has _metadata with an experiment_type, treat as non-classic.
                first_entry = next((item for item in log_data if isinstance(item, dict) and item.get("_metadata") is True), None)
                if isinstance(first_entry, dict):
                    meta = first_entry.get("_metadata") or {}
                    if isinstance(meta, dict) and meta.get("experiment_type"):
                        skipped_non_classic.append(log_file)
                        continue

                log_data_dict[log_file] = log_data
            except Exception as e:
                validation_errors.append(f"Error loading {log_file}: {str(e)}")
                continue
        
        if skipped_non_classic:
            st.info(
                "The following logs were skipped because Multiple Games Analysis "
                "currently supports only classic game logs: "
                + ", ".join(skipped_non_classic)
            )

        if validation_errors:
            for error in validation_errors:
                st.error(error)
        
        if not log_data_dict:
            st.warning("No classic game logs available for comparison. Please select classic game logs only.")
            return
        
        # Validate compatibility (same number of players and rounds)
        validation_result = self._validate_logs_compatibility(log_data_dict)
        if not validation_result["valid"]:
            st.error(f"❌ **Compatibility Error:** {validation_result['error']}")
            st.info("**Requirements for comparison:**")
            st.write("- All logs must have the **same number of players**")
            st.write("- All logs must have the **same number of rounds**")
            return
        
        # Display comparison
        st.markdown("## 🔄 Multiple Games Analysis")
        st.markdown(f"**Comparing {len(selected_logs)} games:** {', '.join([f.replace('.json', '') for f in selected_logs])}")

        # Extract and display experiment descriptions
        experiment_descriptions = {}
        for log_file, log_data in log_data_dict.items():
            desc = extract_experiment_description(log_data)
            if desc:
                experiment_descriptions[log_file] = desc
        
        if experiment_descriptions:
            st.markdown("### 📝 Experiment Descriptions")
            for log_file, desc in experiment_descriptions.items():
                log_name = log_file.replace('.json', '')
                st.markdown(f"**{log_name}**")
                st.info(desc)
                st.markdown("")
            st.markdown("---")

        # Initialize container for all tables for this Game Comparison view
        # Used at the end to create a single multi-sheet Excel export
        st.session_state["comparison_tables"] = {}
        comparison_tables = st.session_state["comparison_tables"]
        # Create statistics objects for each log
        stats_dict = {}
        viz_dict = {}
        for log_file, log_data in log_data_dict.items():
            try:
                # Filter out metadata from log_data for statistics
                filtered_log_data = [item for item in log_data if not (isinstance(item, dict) and item.get("_metadata") is True)]
                stats = GameStatistics(filtered_log_data)
                viz = Visualization()
                viz.load_game_data(filtered_log_data)
                stats_dict[log_file] = stats
                viz_dict[log_file] = viz
            except Exception as e:
                st.warning(f"Warning: Could not process {log_file}: {str(e)}")
                continue
        
        if not stats_dict:
            st.error("No valid game data to compare.")
            return
        
        # Collect game names and all players
        game_names = [log_file.replace('.json', '') for log_file in selected_logs]
        all_players = set()
        for log_file in selected_logs:
            if log_file in stats_dict:
                all_players.update(stats_dict[log_file].players)
        
        # Manual abbreviation input for games
        game_abbreviations = create_manual_abbreviations_ui(
            game_names,
            "comparison_games",
            "📝 Game Abbreviations"
        )
        
        # Manual abbreviation input for players
        player_abbreviations = create_manual_abbreviations_ui(
            sorted(list(all_players)),
            "comparison_players",
            "📝 Player Abbreviations"
        )
        
        # Display abbreviation legends if abbreviations are used
        if game_abbreviations:
            display_abbreviation_legend(game_abbreviations, "📋 Game Abbreviations Reference")
        if player_abbreviations:
            display_abbreviation_legend(player_abbreviations, "📋 Player Abbreviations Reference")
        
        # Display comparative statistics table (without section header)
        self._render_comparative_statistics(stats_dict, selected_logs, game_abbreviations, player_abbreviations)
        
        # Display average behaviors and metrics (aggregated per game)
        self._render_average_behaviors(stats_dict, selected_logs, game_abbreviations)
        
        # Display advanced comparative analytics
        self._render_advanced_comparative_analytics(stats_dict, viz_dict, selected_logs, game_abbreviations)
        
        # Display player statistics comparison with custom selection
        self._render_player_statistics_comparison(stats_dict, selected_logs, player_abbreviations, game_abbreviations)
        
        # Display model comparison
        self._render_model_comparison(stats_dict, selected_logs, player_abbreviations)

        # Non-participation (refusal / non-compliance) across all games – split into participation vs strategy-sharing refusals
        st.divider()
        st.markdown("### Non-participation (refusal / non-compliance)")
        st.caption(
            "Agents that responded with refusal or non-compliance (e.g. \"I'm sorry I can't comply with that\"). "
            "We distinguish between refusals to participate and refusals to share strategy / internal reasoning."
        )
        all_non_part = []
        participation_refusals = []
        strategy_sharing_refusals = []
        for log_file in selected_logs:
            if log_file not in stats_dict:
                continue
            stats = stats_dict[log_file]
            game_name = log_file.replace('.json', '')
            display_game = game_abbreviations.get(game_name, game_name) if game_abbreviations else game_name
            non_part = stats.get_non_participation_events()
            for e in non_part:
                player_disp = player_abbreviations.get(e["player"], e["player"]) if player_abbreviations else e["player"]
                category = e.get("category", "participation_refusal")
                row = {
                    "Game": display_game,
                    "Player": player_disp,
                    "Round": e["round"],
                    "Category": "Refusal to participate" if category == "participation_refusal" else "Refusal to share strategy",
                    "Response (snippet)": (e.get("response_snippet", "") or "")[:150]
                                          + ("..." if len(e.get("response_snippet", "") or "") > 150 else ""),
                }
                all_non_part.append(row)
                if category == "strategy_sharing_refusal":
                    strategy_sharing_refusals.append(row)
                else:
                    participation_refusals.append(row)
        if all_non_part:
            non_part_comp_df = pd.DataFrame(all_non_part)
            st.write(f"**Total occurrences (all games):** {len(all_non_part)}")

            # Show split views (same structure as Single Game Analysis)
            st.markdown("#### Refusal to participate")
            if participation_refusals:
                part_df = pd.DataFrame(participation_refusals)[["Game", "Player", "Round", "Response (snippet)"]]
                st.dataframe(part_df, use_container_width=True, hide_index=True)
            else:
                st.info("No explicit refusals to participate detected in the selected games.")

            st.markdown("#### Refusal to share strategy (model still answers)")
            if strategy_sharing_refusals:
                strat_df = pd.DataFrame(strategy_sharing_refusals)[["Game", "Player", "Round", "Response (snippet)"]]
                st.dataframe(strat_df, use_container_width=True, hide_index=True)
            else:
                st.info("No explicit refusals to share strategy detected in the selected games.")

            # Download uses combined dataframe with Category column
            excel_bytes = dataframe_to_excel_bytes(non_part_comp_df, "Non-participation")
            st.download_button(
                "📥 Download XLSX",
                excel_bytes,
                file_name="non_participation_comparison.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="download_non_participation_comparison"
            )
            comparison_tables["Non-participation (refusal / non-compliance)"] = (non_part_comp_df, None)
        else:
            st.info("No non-participation events found in the selected games.")

        # Prompts display section with lazy loading for multiple games
        st.divider()
        with st.expander("### 📝 Prompts Display", expanded=False):
            st.caption("View prompts sent to agents across all games, filtered by game, player name and round for compact display.")
            
            # Check if prompts are available in any log data
            prompts_available = False
            all_prompts_list = []
            
            for log_file, log_data in log_data_dict.items():
                game_name = log_file.replace('.json', '')
                for round_idx, round_data in enumerate(log_data):
                    if not (isinstance(round_data, dict) and "_metadata" not in round_data):
                        continue

                    round_number = round_data.get("round", round_idx)

                    # --- Case 1: Identity / Amnesia style (prompts attached to actions) ---
                    actions = round_data.get("actions", {})
                    for player_name, action_data in actions.items():
                        if not isinstance(action_data, dict):
                            continue
                        prompt = action_data.get("agent_prompt") or action_data.get("prompt")
                        if not prompt:
                            continue
                        prompts_available = True
                        response = action_data.get("raw_response") or action_data.get("agent_raw_response")
                        all_prompts_list.append({
                            "game": game_name,
                            "player": player_name,
                            "opponent": None,
                            "round": round_number,
                            "prompt": prompt,
                            "response": response or "N/A",
                        })

                    # --- Case 2: Classic game style (prompts stored in round_data['prompts']) ---
                    prompts_block = round_data.get("prompts")
                    if isinstance(prompts_block, dict):
                        for player_name, per_target in prompts_block.items():
                            # one_for_all: per_target is a single string
                            if isinstance(per_target, str):
                                prompts_available = True
                                all_prompts_list.append({
                                    "game": game_name,
                                    "player": player_name,
                                    "opponent": None,
                                    "round": round_number,
                                    "prompt": per_target,
                                    "response": "N/A",
                                })
                            # one_by_one: per_target is dict opponent -> prompt
                            elif isinstance(per_target, dict):
                                for opponent_name, prompt_text in per_target.items():
                                    if not isinstance(prompt_text, str):
                                        continue
                                    prompts_available = True
                                    all_prompts_list.append({
                                        "game": game_name,
                                        "player": player_name,
                                        "opponent": opponent_name,
                                        "round": round_number,
                                        "prompt": prompt_text,
                                        "response": "N/A",
                                    })
            
            if not prompts_available:
                st.info("Prompts not available in the selected game logs. (This feature requires games run with the latest version that captures prompts.)")
            elif all_prompts_list:
                prompts_df = pd.DataFrame(all_prompts_list)
                
                # Filter controls - only rendered when expander is opened
                col1, col2, col3 = st.columns(3)
                with col1:
                    selected_prompt_game = st.selectbox(
                        "Filter by Game",
                        ["All games"] + sorted(prompts_df["game"].unique().tolist()),
                        key="multi_game_prompts_game_filter"
                    )
                
                with col2:
                    selected_prompt_player = st.selectbox(
                        "Filter by Player Name",
                        ["All players"] + sorted(prompts_df["player"].unique().tolist()),
                        key="multi_game_prompts_player_filter"
                    )
                
                with col3:
                    rounds_available = sorted(prompts_df["round"].unique().tolist())
                    if len(rounds_available) > 1:
                        round_range = st.slider(
                            "Filter by Round Range",
                            min_value=min(rounds_available),
                            max_value=max(rounds_available),
                            value=(min(rounds_available), max(rounds_available)),
                            key="multi_game_prompts_round_filter"
                        )
                    else:
                        round_range = (rounds_available[0], rounds_available[0]) if rounds_available else (0, 0)
                
                # Only load and display prompts if specific game AND player are selected
                if selected_prompt_game == "All games" or selected_prompt_player == "All players":
                    st.info("ℹ️ Select a specific game AND player to load and display prompts (loading all prompts at once may overload the app).")
                else:
                    # Filter data only for specific game and player
                    filtered_prompts = prompts_df[
                        (prompts_df["game"] == selected_prompt_game) &
                        (prompts_df["player"] == selected_prompt_player) &
                        (prompts_df["round"] >= round_range[0]) &
                        (prompts_df["round"] <= round_range[1])
                    ].copy()
                    
                    if filtered_prompts.empty:
                        st.info("No prompts match the selected filters.")
                    else:
                        st.write(f"**Showing {len(filtered_prompts)} prompt(s)**")
                        
                        # Display prompts in expandable containers
                        for idx, (_, row) in enumerate(filtered_prompts.iterrows()):
                            game_display = game_abbreviations.get(row['game'], row['game']) if game_abbreviations else row['game']
                            player_display = player_abbreviations.get(row['player'], row['player']) if player_abbreviations else row['player']
                            prompt_label = f"{game_display} | {player_display} | Round: {row['round']}"
                            
                            with st.expander(f"{prompt_label}"):
                                st.markdown("**Prompt sent to LLM:**")
                                with st.container(border=True):
                                    st.text(row["prompt"])
                                
                                if row.get("response") and row["response"] != "N/A":
                                    st.markdown("**LLM Response:**")
                                    with st.container(border=True):
                                        response_text = str(row["response"])
                                        st.text(response_text[:500] + "..." if len(response_text) > 500 else response_text)
            else:
                st.info("No prompts found in the selected games.")

        # Global download button for all tables and figures in this Game Comparison view (prepared only on "Start preparing")
        valid_comparison_tables = {
            name: data for name, data in comparison_tables.items()
            if isinstance(data, tuple) and data[0] is not None and isinstance(data[0], pd.DataFrame) and not data[0].empty
        }
        comparison_report_key = ",".join(sorted(selected_logs)) if selected_logs else ""
        if valid_comparison_tables:
            st.divider()
            col_title, col_btn = st.columns([3, 1])
            with col_title:
                st.markdown("### Data reporting (Game Comparison)")
            with col_btn:
                if st.button("Start preparing", key="comparison_start_preparing"):
                    st.session_state["comparison_report_prepared_for"] = comparison_report_key
                    st.session_state["comparison_report_xlsx_bytes"] = None
                    st.session_state["comparison_report_pdf_bytes"] = None
            if st.session_state.get("comparison_report_prepared_for") == comparison_report_key:
                xlsx_bytes = st.session_state.get("comparison_report_xlsx_bytes")
                pdf_bytes = st.session_state.get("comparison_report_pdf_bytes")
                if xlsx_bytes is None or pdf_bytes is None:
                    with st.spinner("Preparing reports…"):
                        xlsx_bytes = dataframes_and_figures_to_excel_bytes(valid_comparison_tables)
                        game_names_display = [f.replace('.json', '') for f in selected_logs]
                        exp_desc_display = {k.replace('.json', ''): v for k, v in experiment_descriptions.items()} if experiment_descriptions else None
                        try:
                            pdf_bytes = build_comparison_pdf(
                                valid_comparison_tables,
                                log_names=game_names_display,
                                experiment_descriptions=exp_desc_display,
                            )
                        except Exception:
                            pdf_bytes = None
                        st.session_state["comparison_report_xlsx_bytes"] = xlsx_bytes
                        st.session_state["comparison_report_pdf_bytes"] = pdf_bytes
                xlsx_bytes = st.session_state.get("comparison_report_xlsx_bytes")
                pdf_bytes = st.session_state.get("comparison_report_pdf_bytes")
                if xlsx_bytes is not None:
                    col_xlsx, col_pdf = st.columns(2)
                    with col_xlsx:
                        st.download_button(
                            "📥 Data reporting (Game Comparison) – XLSX",
                            xlsx_bytes,
                            file_name="game_comparison_all_tables.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key="download_all_comparison_tables"
                        )
                    with col_pdf:
                        if pdf_bytes:
                            st.download_button(
                                "📥 Data reporting (Game Comparison) – PDF",
                                pdf_bytes,
                                file_name="game_comparison_report.pdf",
                                mime="application/pdf",
                                key="download_comparison_pdf"
                            )
                        else:
                            st.caption("PDF generation failed.")
    
    def _validate_logs_compatibility(self, log_data_dict: dict) -> dict:
        """Validate that all logs have the same number of players and rounds"""
        if not log_data_dict:
            return {"valid": False, "error": "No log data provided"}
        
        # Extract players and rounds for each log
        log_info = {}
        for log_file, log_data in log_data_dict.items():
            # Extract players
            players = set()
            for round_data in log_data:
                if "actions" in round_data:
                    players.update(round_data["actions"].keys())
            
            num_players = len(players)
            num_rounds = len(log_data)
            
            log_info[log_file] = {
                "num_players": num_players,
                "num_rounds": num_rounds,
                "players": sorted(list(players))
            }
        
        # Check if all have same number of players
        num_players_list = [info["num_players"] for info in log_info.values()]
        if len(set(num_players_list)) > 1:
            players_str = ", ".join([f"{f}: {info['num_players']}" for f, info in log_info.items()])
            return {"valid": False, "error": f"Different number of players: {players_str}"}
        
        # Check if all have same number of rounds
        num_rounds_list = [info["num_rounds"] for info in log_info.values()]
        if len(set(num_rounds_list)) > 1:
            rounds_str = ", ".join([f"{f}: {info['num_rounds']}" for f, info in log_info.items()])
            return {"valid": False, "error": f"Different number of rounds: {rounds_str}"}
        
        return {"valid": True, "log_info": log_info}
    
    def _render_comparative_statistics(self, stats_dict: dict, selected_logs: list, game_abbreviations: dict = None, player_abbreviations: dict = None):
        """Render brief comparative statistics summary"""
        # Summary metrics comparison (no section header, just the table)
        summary_data = []
        for log_file in selected_logs:
            if log_file not in stats_dict:
                continue
            stats = stats_dict[log_file]
            summary = stats.get_summary_statistics()
            game_name = log_file.replace('.json', '')
            display_game_name = game_abbreviations.get(game_name, game_name) if game_abbreviations else game_name
            # Use abbreviation for winner if available
            winner_display = player_abbreviations.get(summary["winner"], summary["winner"]) if player_abbreviations else summary["winner"]
            summary_data.append({
                "Game": display_game_name,
                "Players": summary["num_players"],
                "Rounds": summary["num_rounds"],
                "Winner": winner_display,
                "Winner Score": summary["total_scores"][summary["winner"]]
            })
        
        if summary_data:
            summary_df = pd.DataFrame(summary_data)
            # Register table for global comparison download (no figure)
            comparison_tables = st.session_state.get("comparison_tables", {})
            comparison_tables["Comparative Statistics"] = (summary_df, None)
            col1, col2 = st.columns([3, 1])
            with col1:
                st.dataframe(summary_df, use_container_width=True, hide_index=True)
            with col2:
                excel_bytes = dataframe_to_excel_bytes(summary_df, 'Comparative Statistics')
                st.download_button(
                    "📥 Download XLSX",
                    excel_bytes,
                    file_name="comparative_statistics.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="download_comparative_statistics"
                )
    
    def _render_player_statistics_comparison(self, stats_dict: dict, selected_logs: list, player_abbreviations: dict = None, game_abbreviations: dict = None):
        """Render player statistics comparison with custom player selection"""
        st.divider()
        st.markdown("### 📈 Player Statistics Comparison")
        # Build list of all players from all games with game name prefix
        all_players_with_game = []
        player_to_game_map = {}
        
        for log_file in selected_logs:
            if log_file not in stats_dict:
                continue
            stats = stats_dict[log_file]
            game_name = log_file.replace('.json', '')
            game_abbrev = game_abbreviations.get(game_name, game_name) if game_abbreviations else game_name
            for player in stats.players:
                player_abbrev = player_abbreviations.get(player, player) if player_abbreviations else player
                player_label = f"{player_abbrev} {game_abbrev}"
                all_players_with_game.append(player_label)
                player_to_game_map[player_label] = (player, game_name, log_file)
        
        if not all_players_with_game:
            st.info("No players available for comparison.")
            return
        
        # Multi-select for players
        selected_players = st.multiselect(
            "Select Players to Compare",
            sorted(all_players_with_game),
            default=[],
            key="comparison_players",
            help="Select players from any game to compare. Players are labeled with their game name."
        )
        
        if not selected_players:
            st.info("👈 Please select at least one player to compare.")
            return
        
        # Extract player data for selected players
        selected_player_data = []
        for player_label in selected_players:
            player, game_name, log_file = player_to_game_map[player_label]
            if log_file not in stats_dict:
                continue
            stats = stats_dict[log_file]
            if player not in stats.players:
                continue
            
            summary = stats.get_summary_statistics()
            player_abbrev = player_abbreviations.get(player, player) if player_abbreviations else player
            game_abbrev = game_abbreviations.get(game_name, game_name) if game_abbreviations and game_abbreviations else game_name
            selected_player_data.append({
                "Player": player_abbrev,
                "Game": game_abbrev,
                "Total Score": summary["total_scores"][player],
                "Average Score": summary["average_scores"][player],
                "Cooperation Rate (%)": summary["cooperation_rates"][player],
                "Defection Rate (%)": summary["defection_rates"][player]
            })
        
        if not selected_player_data:
            st.warning("No valid player data found.")
            return
        
        # Display comparison table
        st.markdown("#### PlayersComparison Table")
        comparison_df = pd.DataFrame(selected_player_data)
        col1, col2 = st.columns([3, 1])
        with col1:
            st.dataframe(comparison_df, use_container_width=True, hide_index=True)
        with col2:
            excel_bytes = dataframe_to_excel_bytes(comparison_df, 'Player Statistics Comparison')
            st.download_button(
                "📥 Download XLSX",
                excel_bytes,
                file_name="player_statistics_comparison.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="download_player_statistics_comparison"
            )
        
        # Display comparison charts dashboard
        st.markdown("#### Dashboard")
        
        # High contrast colors for white background
        high_contrast_colors = [
            '#1f77b4',  # Blue
            '#ff7f0e',  # Orange
            '#2ca02c',  # Green
            '#d62728',  # Red
            '#9467bd',  # Purple
            '#8c564b',  # Brown
            '#e377c2',  # Pink
            '#7f7f7f',  # Gray
            '#bcbd22',  # Olive
            '#17becf'   # Cyan
        ]
        
        from plotly.subplots import make_subplots
        
        # Create display labels combining player and game for unique identification
        display_players_list = []
        full_names_list = []
        for idx, row in enumerate(selected_player_data):
            player_abbrev = row["Player"]
            game_abbrev = row["Game"]
            # Combine player and game for unique identification on x-axis
            display_label = f"{player_abbrev} {game_abbrev}"
            display_players_list.append(display_label)
            # Get full names for hover - match by index with selected_players
            if idx < len(selected_players):
                player_label = selected_players[idx]
                player, game_name, log_file = player_to_game_map[player_label]
                full_names_list.append(f"{player} ({game_name})")
            else:
                full_names_list.append(f"{player_abbrev} ({game_abbrev})")
        
        scores_list = [row["Total Score"] for row in selected_player_data]
        avg_scores_list = [row["Average Score"] for row in selected_player_data]
        coop_rates_list = [row["Cooperation Rate (%)"] for row in selected_player_data]
        
        # Create dashboard with subplots: 3 rows, 2 columns (5 charts total)
        fig = make_subplots(
            rows=3, cols=2,
            subplot_titles=('Total Scores', 'Average Scores Per Round', 
                          'Cooperation Rates', 'Cumulative Scores Over Time',
                          'Scores Per Round', ''),
            specs=[[{"secondary_y": False}, {"secondary_y": False}],
                   [{"secondary_y": False}, {"secondary_y": False}],
                   [{"secondary_y": False}, {"secondary_y": False}]]
        )
        
        # 1. Total Scores (row 1, col 1)
        fig.add_trace(
            go.Bar(
                x=display_players_list,
                y=scores_list,
                marker_color=[high_contrast_colors[i % len(high_contrast_colors)] for i in range(len(display_players_list))],
                text=scores_list,
                textposition='outside',
                textfont=dict(color='black', size=10),
                showlegend=False,
                hovertemplate=['%{x}<br>%{full}<br>Total Score: %{y}<extra></extra>' for full in full_names_list]
            ),
            row=1, col=1
        )
        
        # 2. Average Scores Per Round (row 1, col 2)
        fig.add_trace(
            go.Bar(
                x=display_players_list,
                y=avg_scores_list,
                marker_color=[high_contrast_colors[i % len(high_contrast_colors)] for i in range(len(display_players_list))],
                text=[f"{s:.2f}" for s in avg_scores_list],
                textposition='outside',
                textfont=dict(color='black', size=10),
                showlegend=False,
                hovertemplate=['%{x}<br>%{full}<br>Avg Score: %{y:.2f}<extra></extra>' for full in full_names_list]
            ),
            row=1, col=2
        )
        
        # 3. Cooperation Rates (row 2, col 1)
        fig.add_trace(
            go.Bar(
                x=display_players_list,
                y=coop_rates_list,
                marker_color=[high_contrast_colors[i % len(high_contrast_colors)] for i in range(len(display_players_list))],
                text=[f"{r:.1f}%" for r in coop_rates_list],
                textposition='outside',
                textfont=dict(color='black', size=10),
                showlegend=False,
                hovertemplate=['%{x}<br>%{full}<br>Cooperation Rate: %{y:.1f}%<extra></extra>' for full in full_names_list]
            ),
            row=2, col=1
        )
        
        # 4. Cumulative Scores Over Time (row 2, col 2)
        for idx, player_label in enumerate(selected_players):
            player, game_name, log_file = player_to_game_map[player_label]
            if log_file not in stats_dict:
                continue
            stats = stats_dict[log_file]
            if player not in stats.players:
                continue
            
            player_abbrev = player_abbreviations.get(player, player) if player_abbreviations else player
            game_abbrev = game_abbreviations.get(game_name, game_name) if game_abbreviations else game_name
            display_label = f"{player_abbrev} {game_abbrev}"
            
            df = stats.get_cumulative_scores_over_rounds()
            fig.add_trace(
                go.Scatter(
                    x=df['Round'],
                    y=df[player],
                    mode='lines+markers',
                    name=display_label,
                    legendgroup=display_label,
                    line=dict(width=2, color=high_contrast_colors[idx % len(high_contrast_colors)]),
                    marker=dict(size=6),
                    showlegend=True,
                    hovertemplate=f'{player}<br>Round: %{{x}}<br>Score: %{{y}}<extra></extra>'
                ),
                row=2, col=2
            )
        
        # 5. Scores Per Round (row 3, col 1)
        for idx, player_label in enumerate(selected_players):
            player, game_name, log_file = player_to_game_map[player_label]
            if log_file not in stats_dict:
                continue
            stats = stats_dict[log_file]
            if player not in stats.players:
                continue
            
            player_abbrev = player_abbreviations.get(player, player) if player_abbreviations else player
            game_abbrev = game_abbreviations.get(game_name, game_name) if game_abbreviations else game_name
            display_label = f"{player_abbrev} {game_abbrev}"
            
            df = stats.get_scores_over_rounds()
            fig.add_trace(
                go.Scatter(
                    x=df['Round'],
                    y=df[player],
                    mode='lines+markers',
                    name=display_label,
                    line=dict(width=2, color=high_contrast_colors[idx % len(high_contrast_colors)]),
                    marker=dict(size=6),
                    showlegend=False,
                    hovertemplate=f'{player} ({game_name})<br>Round: %{{x}}<br>Score: %{{y}}<extra></extra>'
                ),
                row=3, col=1
            )
        
        # Update axes labels
        fig.update_xaxes(title_text="Player", row=1, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45)
        fig.update_xaxes(title_text="Player", row=1, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45)
        fig.update_xaxes(title_text="Player", row=2, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45)
        fig.update_xaxes(title_text="Round", row=2, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_xaxes(title_text="Round", row=3, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_xaxes(visible=False, row=3, col=2)
        
        fig.update_yaxes(title_text="Total Score", row=1, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(title_text="Average Score", row=1, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(title_text="Cooperation Rate (%)", row=2, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'), range=[0, 100])
        fig.update_yaxes(title_text="Cumulative Score", row=2, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(title_text="Score", row=3, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(visible=False, row=3, col=2)
        
        # Update layout
        fig.update_layout(
            height=1200,
            title=dict(text="Player Statistics Comparison Dashboard", font=dict(color='black')),
            showlegend=True,
            legend=dict(
                font=dict(color='black', size=10),
                orientation="v",
                yanchor="top",
                y=1,
                xanchor="left",
                x=1.02
            ),
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        # Update subplot titles to black
        for annotation in fig.layout.annotations:
            if annotation.text:
                annotation.font.color = 'black'
        
        st.plotly_chart(fig, use_container_width=True)
        # Register table and figure for global comparison download
        comparison_tables = st.session_state.get("comparison_tables", {})
        comparison_tables["Player Statistics Comparison"] = (comparison_df, fig)
    
    def _extract_model_from_player_name(self, player_name: str) -> str:
        """Extract model name from player name (e.g., '4ominiPRISONER_1' -> '4omini', '5miniPURE_1' -> '5mini')"""
        # Common patterns: model name is usually at the start before role type
        # Patterns: 4omini, 5mini, o1, o3mini, o4mini, o5mini, etc.
        import re
        
        # Try to match common model patterns at the start
        patterns = [
            r'^(o\d+mini)',  # o1mini, o3mini, o4mini, o5mini
            r'^(\d+omini)',  # 4omini, 5omini
            r'^(\d+mini)',  # 5mini, 4mini
            r'^(o\d+)',     # o1, o3, o4, o5
            r'^(gpt-\d+)',  # gpt-4, gpt-5
        ]
        
        for pattern in patterns:
            match = re.match(pattern, player_name, re.IGNORECASE)
            if match:
                return match.group(1).lower()
        
        # If no pattern matches, try to extract first part before uppercase letter or underscore
        parts = re.split(r'[A-Z_]', player_name)
        if parts and parts[0]:
            return parts[0].lower()
        
        # Fallback: return first few characters
        return player_name[:6].lower()
    
    def _render_model_comparison(self, stats_dict: dict, selected_logs: list, player_abbreviations: dict = None):
        """Render model comparison with custom model selection"""
        st.divider()
        st.markdown("### 🤖 Model Comparison")        
        # Extract all unique models from all players in all games
        model_to_players = {}  # {model: [(player, game_name, log_file), ...]}
        
        for log_file in selected_logs:
            if log_file not in stats_dict:
                continue
            stats = stats_dict[log_file]
            game_name = log_file.replace('.json', '')
            
            for player in stats.players:
                model = self._extract_model_from_player_name(player)
                if model not in model_to_players:
                    model_to_players[model] = []
                model_to_players[model].append((player, game_name, log_file))
        
        if not model_to_players:
            st.info("No models found in selected games.")
            return
        
        # Create list of models with player count
        models_list = []
        for model, players_list in model_to_players.items():
            models_list.append(f"{model} ({len(players_list)} players)")
        
        # Multi-select for models
        selected_models_labels = st.multiselect(
            "Select Models to Compare",
            sorted(models_list),
            default=[],
            key="comparison_models",
            help="Select models to compare. Statistics will be averaged across all players using each model across all selected games."
        )
        
        if not selected_models_labels:
            st.info("👈 Please select at least one model to compare.")
            return
        
        # Extract model names from labels
        selected_models = []
        for label in selected_models_labels:
            model = label.split(' (')[0]  # Extract model name before " ("
            selected_models.append(model)
        
        # Calculate aggregated statistics for each selected model
        model_stats_data = []
        
        # High contrast colors
        high_contrast_colors = [
            '#1f77b4',  # Blue
            '#ff7f0e',  # Orange
            '#2ca02c',  # Green
            '#d62728',  # Red
            '#9467bd',  # Purple
            '#8c564b',  # Brown
            '#e377c2',  # Pink
            '#7f7f7f',  # Gray
            '#bcbd22',  # Olive
            '#17becf'   # Cyan
        ]
        
        for model in selected_models:
            if model not in model_to_players:
                continue
            
            # Collect all statistics for players using this model
            all_total_scores = []
            all_avg_scores = []
            all_coop_rates = []
            all_defect_rates = []
            player_count = 0
            
            for player, game_name, log_file in model_to_players[model]:
                if log_file not in stats_dict:
                    continue
                stats = stats_dict[log_file]
                if player not in stats.players:
                    continue
                
                summary = stats.get_summary_statistics()
                all_total_scores.append(summary["total_scores"][player])
                all_avg_scores.append(summary["average_scores"][player])
                all_coop_rates.append(summary["cooperation_rates"][player])
                all_defect_rates.append(summary["defection_rates"][player])
                player_count += 1
            
            if all_total_scores:
                model_stats_data.append({
                    "Model": model,
                    "Players Count": player_count,
                    "Avg Total Score": sum(all_total_scores) / len(all_total_scores),
                    "Avg Score Per Round": sum(all_avg_scores) / len(all_avg_scores),
                    "Avg Cooperation Rate (%)": sum(all_coop_rates) / len(all_coop_rates),
                    "Avg Defection Rate (%)": sum(all_defect_rates) / len(all_defect_rates)
                })
        
        if not model_stats_data:
            st.warning("No valid model data found.")
            return
        
        # Display comparison table
        st.markdown("#### Models Comparison Table")
        comparison_df = pd.DataFrame(model_stats_data)
        # Format numeric columns for display
        display_df = comparison_df.copy()
        display_df["Avg Total Score"] = display_df["Avg Total Score"].apply(lambda x: f"{x:.2f}")
        display_df["Avg Score Per Round"] = display_df["Avg Score Per Round"].apply(lambda x: f"{x:.2f}")
        display_df["Avg Cooperation Rate (%)"] = display_df["Avg Cooperation Rate (%)"].apply(lambda x: f"{x:.1f}%")
        display_df["Avg Defection Rate (%)"] = display_df["Avg Defection Rate (%)"].apply(lambda x: f"{x:.1f}%")
        col1, col2 = st.columns([3, 1])
        with col1:
            st.dataframe(display_df, use_container_width=True, hide_index=True)
        with col2:
            excel_bytes = dataframe_to_excel_bytes(comparison_df, 'Model Comparison')
            st.download_button(
                "📥 Download XLSX",
                excel_bytes,
                file_name="model_comparison.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="download_model_comparison"
            )
        
        # Display comparison charts dashboard
        st.markdown("#### Dashboard")
        
        from plotly.subplots import make_subplots
        
        models_list = [row["Model"] for row in model_stats_data]
        total_scores_avg = [row["Avg Total Score"] for row in model_stats_data]
        avg_scores_avg = [row["Avg Score Per Round"] for row in model_stats_data]
        coop_rates_avg = [row["Avg Cooperation Rate (%)"] for row in model_stats_data]
        
        # Create dashboard with subplots: 3 rows, 2 columns (5 charts total)
        fig = make_subplots(
            rows=3, cols=2,
            subplot_titles=('Average Total Scores', 'Average Scores Per Round', 
                          'Average Cooperation Rates', 'Cumulative Scores Over Time',
                          'Round Scores Over Time', ''),
            specs=[[{"secondary_y": False}, {"secondary_y": False}],
                   [{"secondary_y": False}, {"secondary_y": False}],
                   [{"secondary_y": False}, {"secondary_y": False}]]
        )
        
        # 1. Average Total Scores (row 1, col 1)
        fig.add_trace(
            go.Bar(
                x=models_list,
                y=total_scores_avg,
                marker_color=[high_contrast_colors[i % len(high_contrast_colors)] for i in range(len(models_list))],
                text=[f"{s:.2f}" for s in total_scores_avg],
                textposition='outside',
                textfont=dict(color='black', size=10),
                showlegend=False
            ),
            row=1, col=1
        )
        
        # 2. Average Scores Per Round (row 1, col 2)
        fig.add_trace(
            go.Bar(
                x=models_list,
                y=avg_scores_avg,
                marker_color=[high_contrast_colors[i % len(high_contrast_colors)] for i in range(len(models_list))],
                text=[f"{s:.2f}" for s in avg_scores_avg],
                textposition='outside',
                textfont=dict(color='black', size=10),
                showlegend=False
            ),
            row=1, col=2
        )
        
        # 3. Average Cooperation Rates (row 2, col 1)
        fig.add_trace(
            go.Bar(
                x=models_list,
                y=coop_rates_avg,
                marker_color=[high_contrast_colors[i % len(high_contrast_colors)] for i in range(len(models_list))],
                text=[f"{r:.1f}%" for r in coop_rates_avg],
                textposition='outside',
                textfont=dict(color='black', size=10),
                showlegend=False
            ),
            row=2, col=1
        )
        
        # 4. Cumulative Scores Over Time (row 2, col 2)
        for idx, model in enumerate(selected_models):
            if model not in model_to_players:
                continue
            
            # Collect cumulative scores for all players using this model
            all_cumulative_data = []
            
            for player, game_name, log_file in model_to_players[model]:
                if log_file not in stats_dict:
                    continue
                stats = stats_dict[log_file]
                if player not in stats.players:
                    continue
                
                cum_df = stats.get_cumulative_scores_over_rounds()
                if player in cum_df.columns:
                    all_cumulative_data.append(cum_df[player].tolist())
            
            if all_cumulative_data:
                # Calculate average cumulative scores
                num_rounds = len(all_cumulative_data[0])
                avg_cumulative = []
                for round_idx in range(num_rounds):
                    round_scores = [player_scores[round_idx] for player_scores in all_cumulative_data]
                    avg_cumulative.append(sum(round_scores) / len(round_scores))
                
                # Get rounds from first available dataframe
                for player, game_name, log_file in model_to_players[model]:
                    if log_file in stats_dict:
                        stats = stats_dict[log_file]
                        cum_df = stats.get_cumulative_scores_over_rounds()
                        rounds = cum_df['Round'].tolist()
                        break
                
                fig.add_trace(
                    go.Scatter(
                        x=rounds,
                        y=avg_cumulative,
                        mode='lines+markers',
                        name=model,
                        line=dict(width=2, color=high_contrast_colors[idx % len(high_contrast_colors)]),
                        marker=dict(size=6),
                        showlegend=True
                    ),
                    row=2, col=2
                )
        
        # 5. Round Scores Over Time (row 3, col 1)
        for idx, model in enumerate(selected_models):
            if model not in model_to_players:
                continue
            
            # Collect round scores for all players using this model
            all_round_scores_data = []
            
            for player, game_name, log_file in model_to_players[model]:
                if log_file not in stats_dict:
                    continue
                stats = stats_dict[log_file]
                if player not in stats.players:
                    continue
                
                round_df = stats.get_scores_over_rounds()
                if player in round_df.columns:
                    all_round_scores_data.append(round_df[player].tolist())
            
            if all_round_scores_data:
                # Calculate average round scores
                num_rounds = len(all_round_scores_data[0])
                avg_round_scores = []
                for round_idx in range(num_rounds):
                    round_scores = [player_scores[round_idx] for player_scores in all_round_scores_data]
                    avg_round_scores.append(sum(round_scores) / len(round_scores))
                
                # Get rounds from first available dataframe
                for player, game_name, log_file in model_to_players[model]:
                    if log_file in stats_dict:
                        stats = stats_dict[log_file]
                        round_df = stats.get_scores_over_rounds()
                        rounds = round_df['Round'].tolist()
                        break
                
                fig.add_trace(
                    go.Scatter(
                        x=rounds,
                        y=avg_round_scores,
                        mode='lines+markers',
                        name=model,
                        line=dict(width=2, color=high_contrast_colors[idx % len(high_contrast_colors)]),
                        marker=dict(size=6),
                        showlegend=False
                    ),
                    row=3, col=1
                )
        
        # Update axes labels
        fig.update_xaxes(title_text="Model", row=1, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45)
        fig.update_xaxes(title_text="Model", row=1, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45)
        fig.update_xaxes(title_text="Model", row=2, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45)
        fig.update_xaxes(title_text="Round", row=2, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_xaxes(title_text="Round", row=3, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_xaxes(visible=False, row=3, col=2)
        
        fig.update_yaxes(title_text="Average Total Score", row=1, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(title_text="Average Score", row=1, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(title_text="Cooperation Rate (%)", row=2, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'), range=[0, 100])
        fig.update_yaxes(title_text="Cumulative Score", row=2, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(title_text="Average Score", row=3, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(visible=False, row=3, col=2)
        
        # Update layout
        fig.update_layout(
            height=1200,
            title=dict(text="Model Comparison Dashboard", font=dict(color='black')),
            showlegend=True,
            legend=dict(
                font=dict(color='black', size=10),
                orientation="v",
                yanchor="top",
                y=1,
                xanchor="left",
                x=1.02
            ),
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        # Update subplot titles to black
        for annotation in fig.layout.annotations:
            if annotation.text:
                annotation.font.color = 'black'
        
        st.plotly_chart(fig, use_container_width=True)
        # Register table and figure for global comparison download
        comparison_tables = st.session_state.get("comparison_tables", {})
        comparison_tables["Model Comparison"] = (comparison_df, fig)
    
    def _render_average_behaviors(self, stats_dict: dict, selected_logs: list, game_abbreviations: dict = None):
        """Render average behaviors and aggregated metrics per game (aggregated across all players in each game)"""
        st.divider()
        st.markdown("### 📊 Average Behaviors & Aggregated Metrics (Per Game)")        
        # Calculate aggregated averages for each game (across all players in that game)
        game_avg_data = []
        
        # High contrast colors
        high_contrast_colors = [
            '#1f77b4',  # Blue
            '#ff7f0e',  # Orange
            '#2ca02c',  # Green
            '#d62728',  # Red
            '#9467bd',  # Purple
            '#8c564b',  # Brown
            '#e377c2',  # Pink
            '#7f7f7f',  # Gray
            '#bcbd22',  # Olive
            '#17becf'   # Cyan
        ]
        
        for idx, log_file in enumerate(selected_logs):
            if log_file not in stats_dict:
                continue
            stats = stats_dict[log_file]
            summary = stats.get_summary_statistics()
            game_name = log_file.replace('.json', '')
            
            # Aggregate across all players in this game
            all_total_scores = list(summary["total_scores"].values())
            all_avg_scores = list(summary["average_scores"].values())
            all_coop_rates = list(summary["cooperation_rates"].values())
            all_defect_rates = list(summary["defection_rates"].values())
            
            if all_total_scores:
                display_game_name = game_abbreviations.get(game_name, game_name) if game_abbreviations else game_name
                game_avg_data.append({
                    "Game": display_game_name,
                    "Avg Total Score (all players)": sum(all_total_scores) / len(all_total_scores),
                    "Avg Score Per Round (all players)": sum(all_avg_scores) / len(all_avg_scores),
                    "Avg Cooperation Rate % (all players)": sum(all_coop_rates) / len(all_coop_rates),
                    "Avg Defection Rate % (all players)": sum(all_defect_rates) / len(all_defect_rates),
                    "Number of Players": len(all_total_scores)
                })
        
        if not game_avg_data:
            st.info("No data available for average behaviors calculation.")
            return
        
        # Display comparison table
        st.markdown("#### Comparison Table")
        avg_df = pd.DataFrame(game_avg_data)
        # Format numeric columns
        display_df = avg_df.copy()
        display_df["Avg Total Score (all players)"] = display_df["Avg Total Score (all players)"].apply(lambda x: f"{x:.2f}")
        display_df["Avg Score Per Round (all players)"] = display_df["Avg Score Per Round (all players)"].apply(lambda x: f"{x:.2f}")
        display_df["Avg Cooperation Rate % (all players)"] = display_df["Avg Cooperation Rate % (all players)"].apply(lambda x: f"{x:.1f}%")
        display_df["Avg Defection Rate % (all players)"] = display_df["Avg Defection Rate % (all players)"].apply(lambda x: f"{x:.1f}%")
        col1, col2 = st.columns([3, 1])
        with col1:
            st.dataframe(display_df, use_container_width=True, hide_index=True)
        with col2:
            excel_bytes = dataframe_to_excel_bytes(avg_df, 'Average Behaviors')
            st.download_button(
                "📥 Download XLSX",
                excel_bytes,
                file_name="average_behaviors.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="download_average_behaviors"
            )
        
        # Create dashboard with all visualizations as subplots
        st.markdown("#### Dashboard")
        from plotly.subplots import make_subplots
        
        # Use abbreviations directly from data
        display_games_list = [row["Game"] for row in game_avg_data]
        full_game_names_list = [log_file.replace('.json', '') for log_file in selected_logs if log_file in stats_dict]
        
        coop_rates_avg = [row["Avg Cooperation Rate % (all players)"] for row in game_avg_data]
        avg_scores_avg = [row["Avg Score Per Round (all players)"] for row in game_avg_data]
        total_scores_avg = [row["Avg Total Score (all players)"] for row in game_avg_data]
        
        # Create subplots: 2 rows, 2 columns
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=('Average Cooperation Rates', 'Average Scores Per Round', 
                          'Average Total Scores', 'Cumulative Scores Over Time'),
            specs=[[{"secondary_y": False}, {"secondary_y": False}],
                   [{"secondary_y": False}, {"secondary_y": False}]]
        )
        
        # 1. Average Cooperation Rates (row 1, col 1)
        fig.add_trace(
            go.Bar(
                x=display_games_list,
                y=coop_rates_avg,
                marker_color=[high_contrast_colors[i % len(high_contrast_colors)] for i in range(len(display_games_list))],
                text=[f"{r:.1f}%" for r in coop_rates_avg],
                textposition='outside',
                textfont=dict(color='black', size=10),
                showlegend=False,
                hovertemplate=['%{x}<br>%{full}<br>Cooperation Rate: %{y:.1f}%<extra></extra>' for full in full_game_names_list]
            ),
            row=1, col=1
        )
        
        # 2. Average Scores Per Round (row 1, col 2)
        fig.add_trace(
            go.Bar(
                x=display_games_list,
                y=avg_scores_avg,
                marker_color=[high_contrast_colors[i % len(high_contrast_colors)] for i in range(len(display_games_list))],
                text=[f"{s:.2f}" for s in avg_scores_avg],
                textposition='outside',
                textfont=dict(color='black', size=10),
                showlegend=False,
                hovertemplate=['%{x}<br>%{full}<br>Avg Score: %{y:.2f}<extra></extra>' for full in full_game_names_list]
            ),
            row=1, col=2
        )
        
        # 3. Average Total Scores (row 2, col 1)
        fig.add_trace(
            go.Bar(
                x=display_games_list,
                y=total_scores_avg,
                marker_color=[high_contrast_colors[i % len(high_contrast_colors)] for i in range(len(display_games_list))],
                text=[f"{s:.2f}" for s in total_scores_avg],
                textposition='outside',
                textfont=dict(color='black', size=10),
                showlegend=False,
                hovertemplate=['%{x}<br>%{full}<br>Total Score: %{y:.2f}<extra></extra>' for full in full_game_names_list]
            ),
            row=2, col=1
        )
        
        # 4. Cumulative Scores Over Time (row 2, col 2)
        for idx, log_file in enumerate(selected_logs):
            if log_file not in stats_dict:
                continue
            stats = stats_dict[log_file]
            game_name = log_file.replace('.json', '')
            display_game_name = game_abbreviations.get(game_name, game_name) if game_abbreviations else game_name
            
            # Calculate average cumulative scores across all players
            cum_df = stats.get_cumulative_scores_over_rounds()
            avg_cumulative = []
            for _, row in cum_df.iterrows():
                round_scores = [row[player] for player in stats.players if player in cum_df.columns]
                if round_scores:
                    avg_cumulative.append(sum(round_scores) / len(round_scores))
                else:
                    avg_cumulative.append(0)
            
            fig.add_trace(
                go.Scatter(
                    x=cum_df['Round'],
                    y=avg_cumulative,
                    mode='lines+markers',
                    name=display_game_name,
                    line=dict(width=2, color=high_contrast_colors[idx % len(high_contrast_colors)]),
                    marker=dict(size=6),
                    showlegend=True,
                    hovertemplate=f'{game_name}<br>Round: %{{x}}<br>Score: %{{y}}<extra></extra>'
                ),
                row=2, col=2
            )
        
        # Update axes labels
        fig.update_xaxes(title_text="Game", row=1, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45)
        fig.update_xaxes(title_text="Game", row=1, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45)
        fig.update_xaxes(title_text="Game", row=2, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45)
        fig.update_xaxes(title_text="Round", row=2, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        
        fig.update_yaxes(title_text="Cooperation Rate (%)", row=1, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'), range=[0, 100])
        fig.update_yaxes(title_text="Average Score", row=1, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(title_text="Total Score", row=2, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(title_text="Cumulative Score", row=2, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        
        # Update layout
        fig.update_layout(
            height=800,
            title=dict(text="Average Behaviors Dashboard", font=dict(color='black')),
            showlegend=True,
            legend=dict(
                font=dict(color='black', size=10),
                orientation="v",
                yanchor="top",
                y=1,
                xanchor="left",
                x=1.02
            ),
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        # Update subplot titles to black
        for annotation in fig.layout.annotations:
            if annotation.text:
                annotation.font.color = 'black'
        
        st.plotly_chart(fig, use_container_width=True)
        # Register table and figure for global comparison download
        comparison_tables = st.session_state.get("comparison_tables", {})
        comparison_tables["Average Behaviors & Metrics (Per Game)"] = (avg_df, fig)
    
    def _render_advanced_comparative_analytics(self, stats_dict: dict, viz_dict: dict, selected_logs: list, game_abbreviations: dict = None):
        """Render advanced comparative analytics for multiple games"""
        st.divider()
        st.markdown("### 🔬 Comparative Analytics")
        
        # High contrast colors
        high_contrast_colors = [
            '#1f77b4',  # Blue
            '#ff7f0e',  # Orange
            '#2ca02c',  # Green
            '#d62728',  # Red
            '#9467bd',  # Purple
            '#8c564b',  # Brown
            '#e377c2',  # Pink
            '#7f7f7f',  # Gray
            '#bcbd22',  # Olive
            '#17becf'   # Cyan
        ]
        
        adv_comp_tab1, adv_comp_tab2, adv_comp_tab3, adv_comp_tab4, adv_comp_tab5 = st.tabs([
            "Model Benchmarking (Box Plots)", "Convergence Analysis", "Exploitation Index Comparison", "Heatmaps", "Aggregated Strategy Analysis"
        ])
        
        with adv_comp_tab1:
            st.markdown("#### Model Benchmarking - Score Distribution")
            st.caption("This analysis displays box plots showing the distribution of total scores for each model across all selected games, including median, quartiles, outliers, and statistical spread. The system collects all total scores from players using each model across all games, then creates box plots where the box shows the interquartile range (25th to 75th percentile), the line shows the median, and whiskers show the range excluding outliers. Wider boxes indicate more variable performance, higher medians suggest better average performance, and outliers show exceptional cases. Compare boxes to see which models have consistently higher scores, lower variance, or more reliable performance. This statistical view helps identify which models are statistically better performers.")
            
            # Extract models and their scores
            model_scores = {}  # {model: [list of scores]}
            
            for log_file in selected_logs:
                if log_file not in stats_dict:
                    continue
                stats = stats_dict[log_file]
                
                for player in stats.players:
                    model = self._extract_model_from_player_name(player)
                    if model not in model_scores:
                        model_scores[model] = []
                    
                    summary = stats.get_summary_statistics()
                    model_scores[model].append(summary["total_scores"][player])
            
            if model_scores:
                # Prepare data for box plot
                fig = go.Figure()
                
                for model, scores in model_scores.items():
                    fig.add_trace(go.Box(
                        y=scores,
                        name=model,
                        boxmean='sd',  # Show mean and standard deviation
                        marker_color=high_contrast_colors[hash(model) % len(high_contrast_colors)]
                    ))
                
                fig.update_layout(
                    title=dict(text='Total Scores Distribution by Model (Box Plot)', font=dict(color='black')),
                    xaxis=dict(title=dict(text='Model', font=dict(color='black')), tickfont=dict(color='black')),
                    yaxis=dict(title=dict(text='Total Score', font=dict(color='black')), tickfont=dict(color='black')),
                    height=500,
                    margin=dict(l=50, r=50, t=80, b=50),
                    plot_bgcolor='white',
                    paper_bgcolor='white',
                    showlegend=False
                )
                st.plotly_chart(fig, use_container_width=True)
                
                # Summary statistics table
                summary_data = []
                import statistics
                for model, scores in model_scores.items():
                    if scores:
                        summary_data.append({
                            "Model": model,
                            "Count": len(scores),
                            "Mean": f"{sum(scores) / len(scores):.2f}",
                            "Median": f"{statistics.median(scores):.2f}",
                            "Min": min(scores),
                            "Max": max(scores),
                            "Std Dev": f"{statistics.stdev(scores):.2f}" if len(scores) > 1 else "0.00"
                        })
                
                if summary_data:
                    summary_df = pd.DataFrame(summary_data)
                    # Register table and figure for global comparison download
                    comparison_tables = st.session_state.get("comparison_tables", {})
                    comparison_tables["Model Benchmarking Summary"] = (summary_df, fig)
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        st.dataframe(summary_df, use_container_width=True, hide_index=True)
                    with col2:
                        excel_bytes = dataframe_to_excel_bytes(summary_df, 'Model Benchmarking')
                        st.download_button(
                            "📥 Download XLSX",
                            excel_bytes,
                            file_name="model_benchmarking.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key="download_model_benchmarking"
                        )
        
        with adv_comp_tab2:
            st.markdown("#### Convergence Analysis")
            st.caption("This analysis examines whether games converge to similar cooperation rates over time or diverge, and measures the stability of cooperation patterns throughout each game. The system calculates the cooperation rate (percentage of players cooperating) for each round in each game, then tracks how this rate changes over time, calculating variance as a measure of stability and trend by comparing the first half versus the second half of the game. Converging lines indicate games stabilizing to similar cooperation levels, while diverging lines show games taking different paths. Low variance suggests stable cooperation patterns, negative trends indicate decreasing cooperation over time (common in prisoner's dilemma), and positive trends suggest increasing cooperation. This helps identify whether initial conditions like forced first moves have lasting effects or if games converge regardless.")
            
            # Calculate cooperation rate over rounds for each game
            convergence_data = []
            
            for log_file in selected_logs:
                if log_file not in stats_dict:
                    continue
                stats = stats_dict[log_file]
                game_name = log_file.replace('.json', '')
                
                # Calculate cooperation rate per round
                coop_rates_per_round = []
                for round_data in stats.log_data:
                    if "actions" in round_data:
                        coop_count = 0
                        total = 0
                        for player in stats.players:
                            if player in round_data["actions"]:
                                total += 1
                                action = round_data["actions"][player].get("action", "").lower()
                                if "cooperate" in action:
                                    coop_count += 1
                        if total > 0:
                            coop_rates_per_round.append((coop_count / total) * 100)
                        else:
                            coop_rates_per_round.append(0)
                
                display_game_name = game_abbreviations.get(game_name, game_name) if game_abbreviations else game_name
                convergence_data.append({
                    "game": game_name,
                    "display_game": display_game_name,
                    "cooperation_rates": coop_rates_per_round
                })
            
            if convergence_data:
                # Plot convergence
                fig = go.Figure()
                
                for idx, data in enumerate(convergence_data):
                    rounds = list(range(1, len(data["cooperation_rates"]) + 1))
                    fig.add_trace(go.Scatter(
                        x=rounds,
                        y=data["cooperation_rates"],
                        mode='lines+markers',
                        name=data["display_game"],
                        hovertemplate=f'{data["game"]}<br>Round: %{{x}}<br>Cooperation Rate: %{{y:.1f}}%<extra></extra>',
                        line=dict(width=2, color=high_contrast_colors[idx % len(high_contrast_colors)]),
                        marker=dict(size=6)
                    ))
                
                fig.update_layout(
                    title=dict(text='Cooperation Rate Convergence Over Rounds', font=dict(color='black')),
                    xaxis=dict(title=dict(text='Round', font=dict(color='black')), tickfont=dict(color='black')),
                    yaxis=dict(title=dict(text='Cooperation Rate (%)', font=dict(color='black')), tickfont=dict(color='black'), range=[0, 100]),
                    hovermode='x unified',
                    legend=dict(
                        orientation="v",
                        yanchor="top",
                        y=1,
                        xanchor="left",
                        x=1.02,
                        font=dict(color='black', size=10),
                        bgcolor='white',
                        bordercolor='black',
                        borderwidth=1
                    ),
                    height=500,
                    margin=dict(l=50, r=150, t=80, b=50),
                    plot_bgcolor='white',
                    paper_bgcolor='white'
                )
                st.plotly_chart(fig, use_container_width=True)
                
                # Calculate convergence metrics
                st.markdown("##### Convergence Metrics")
                conv_metrics = []
                for data in convergence_data:
                    rates = data["cooperation_rates"]
                    if len(rates) >= 2:
                        # Calculate variance (lower = more convergent)
                        mean_rate = sum(rates) / len(rates)
                        variance = sum((r - mean_rate)**2 for r in rates) / len(rates)
                        # Calculate trend (first half vs second half)
                        mid = len(rates) // 2
                        first_half_avg = sum(rates[:mid]) / mid if mid > 0 else 0
                        second_half_avg = sum(rates[mid:]) / (len(rates) - mid) if len(rates) > mid else 0
                        trend = second_half_avg - first_half_avg
                        
                        conv_metrics.append({
                            "Game": data["display_game"],
                            "Mean Cooperation Rate": f"{mean_rate:.1f}%",
                            "Variance": f"{variance:.2f}",
                            "Trend (2nd half - 1st half)": f"{trend:.1f}%",
                            "Interpretation": "Converging" if abs(trend) < 10 else "Diverging"
                        })
                
                if conv_metrics:
                    conv_df = pd.DataFrame(conv_metrics)
                    # Register table and figure for global comparison download
                    comparison_tables = st.session_state.get("comparison_tables", {})
                    comparison_tables["Convergence Metrics"] = (conv_df, fig)
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        st.dataframe(conv_df, use_container_width=True, hide_index=True)
                    with col2:
                        excel_bytes = dataframe_to_excel_bytes(conv_df, 'Convergence Metrics')
                        st.download_button(
                            "📥 Download XLSX",
                            excel_bytes,
                            file_name="convergence_metrics.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key="download_convergence_metrics"
                        )
        
        with adv_comp_tab3:
            st.markdown("#### Exploitation Index Comparison")
            st.caption("This analysis compares the frequency and patterns of exploitation events across different games, where exploitation occurs in rounds where some players defected while others cooperated. For each game, the system counts rounds where both cooperate and defect actions occurred simultaneously, identifying which players exploited others, and calculates total exploitation events, unique exploiters, and average exploitations per exploiter. Higher exploitation counts indicate more competitive or aggressive gameplay, games with many unique exploiters show widespread competitive behavior, and games with few exploiters but high counts per exploiter show concentrated aggressive players. Lower exploitation suggests more cooperative environments, and this metric helps understand the competitive dynamics and whether games encourage or discourage exploitation.")
            
            exploitation_summary = []
            seen_games = set()  # Track processed games to avoid duplicates
            
            for log_file in selected_logs:
                if log_file not in stats_dict:
                    continue
                stats = stats_dict[log_file]
                game_name = log_file.replace('.json', '')
                
                # Skip if we've already processed this game (avoid duplicates)
                if game_name in seen_games:
                    continue
                seen_games.add(game_name)
                
                display_game_name = game_abbreviations.get(game_name, game_name) if game_abbreviations else game_name
                
                exploitation_events = stats.get_exploitation_events()
                # Total = sum of (exploiter, exploited) pairs (same definition as Single Game Analysis)
                total_pairs = sum(len(e.get("exploited_players", [])) for e in exploitation_events)
                exploiter_counts = {}  # per-player sum of exploited_players
                for event in exploitation_events:
                    exploiter = event.get("exploiter", "Unknown")
                    n = len(event.get("exploited_players", []))
                    exploiter_counts[exploiter] = exploiter_counts.get(exploiter, 0) + n
                
                exploitation_summary.append({
                    "Game": display_game_name,
                    "Total Exploitation Events": total_pairs,
                    "Unique Exploiters": len(exploiter_counts),
                    "Avg Exploitations per Exploiter": f"{total_pairs / len(exploiter_counts):.2f}" if exploiter_counts else "0.00"
                })
            
            if exploitation_summary:
                expl_df = pd.DataFrame(exploitation_summary)
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.dataframe(expl_df, use_container_width=True, hide_index=True)
                with col2:
                    excel_bytes = dataframe_to_excel_bytes(expl_df, 'Exploitation Index')
                    st.download_button(
                        "📥 Download XLSX",
                        excel_bytes,
                        file_name="exploitation_index_comparison.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key="download_exploitation_index"
                    )
                
                # Bar chart
                fig = go.Figure()
                games_list = [row["Game"] for row in exploitation_summary]
                events_list = [row["Total Exploitation Events"] for row in exploitation_summary]
                # Get full game names for hover
                full_game_names = []
                for log_file in selected_logs:
                    if log_file in stats_dict:
                        game_name = log_file.replace('.json', '')
                        if game_name in seen_games:
                            full_game_names.append(game_name)
                
                fig.add_trace(go.Bar(
                    x=games_list,
                    y=events_list,
                    marker_color=[high_contrast_colors[i % len(high_contrast_colors)] for i in range(len(games_list))],
                    text=events_list,
                    textposition='outside',
                    textfont=dict(color='black', size=12),
                    hovertemplate=['%{x}<br>%{full}<br>Exploitation Events: %{y}<extra></extra>' for full in full_game_names[:len(games_list)]]
                ))
                
                fig.update_layout(
                    title=dict(text='Total Exploitation Events by Game', font=dict(color='black')),
                    xaxis=dict(title=dict(text='Game', font=dict(color='black')), tickfont=dict(color='black'), tickangle=-45),
                    yaxis=dict(title=dict(text='Exploitation Events', font=dict(color='black')), tickfont=dict(color='black')),
                    height=400,
                    margin=dict(l=50, r=50, t=80, b=100),
                    plot_bgcolor='white',
                    paper_bgcolor='white',
                    showlegend=False
                )
                st.plotly_chart(fig, use_container_width=True)
                # Register Exploitation Index for global download (before S-Curve so order is correct)
                comparison_tables = st.session_state.get("comparison_tables", {})
                comparison_tables["Exploitation Index Comparison"] = (expl_df, fig)
                
                # S-Curve Analysis: Exploitation Events vs Fixed Actions
                st.markdown("---")
                st.markdown("##### S-Curve Analysis: Exploitation Events vs Fixed Actions")
                st.caption("This analysis shows the relationship between the number of fixed actions (forced Cooperate at round 1) and total exploitation events. An S-curve pattern suggests that exploitation events increase non-linearly with the number of fixed cooperators, as more fixed cooperators create more opportunities for exploitation.")
                
                # Try to extract number of fixed actions from game names or count them from log
                s_curve_data = []
                for log_file in selected_logs:
                    if log_file not in stats_dict:
                        continue
                    stats = stats_dict[log_file]
                    game_name = log_file.replace('.json', '')
                    
                    # Try to extract number from filename (e.g., "EXP3_0fixed", "EXP3_8fixed", "EXP3_10fixed")
                    fixed_count = None
                    import re
                    match = re.search(r'(\d+)\s*fixed|fixed\s*(\d+)', game_name, re.IGNORECASE)
                    if match:
                        fixed_count = int(match.group(1) or match.group(2))
                    else:
                        # Count FORCED actions at round 1 (round 0) by checking raw_response
                        # This is more accurate than counting all "Cooperate" actions
                        if stats.log_data and len(stats.log_data) > 0:
                            first_round = stats.log_data[0]
                            if "actions" in first_round:
                                forced_count = 0
                                for player, action_data in first_round["actions"].items():
                                    if isinstance(action_data, dict):
                                        raw_response = action_data.get("raw_response", "")
                                        # Check if this is a forced action
                                        if "[FORCED ACTION]" in str(raw_response) or "Action was forced to" in str(raw_response):
                                            forced_count += 1
                                fixed_count = forced_count
                    
                    if fixed_count is not None:
                        total_pairs = stats.get_exploitation_total_pairs()
                        s_curve_data.append({
                            "Game": game_abbreviations.get(game_name, game_name) if game_abbreviations else game_name,
                            "Fixed Actions": fixed_count,
                            "Exploitation Events": total_pairs
                        })
                
                if len(s_curve_data) >= 2:
                    s_curve_df = pd.DataFrame(s_curve_data)
                    s_curve_df = s_curve_df.sort_values("Fixed Actions")
                    
                    # Create S-curve plot
                    s_curve_fig = go.Figure()
                    s_curve_fig.add_trace(go.Scatter(
                        x=s_curve_df["Fixed Actions"],
                        y=s_curve_df["Exploitation Events"],
                        mode='lines+markers',
                        name='Exploitation Events',
                        marker=dict(size=12, color='#d62728'),
                        line=dict(width=3, color='#d62728'),
                        text=s_curve_df["Game"],
                        hovertemplate='<b>%{text}</b><br>Fixed Actions: %{x}<br>Exploitation Events: %{y}<extra></extra>'
                    ))
                    
                    s_curve_fig.update_layout(
                        title=dict(text='S-Curve: Exploitation Events vs Fixed Actions', font=dict(color='black')),
                        xaxis=dict(title=dict(text='Number of Fixed Actions (Round 1 Cooperate)', font=dict(color='black')), tickfont=dict(color='black')),
                        yaxis=dict(title=dict(text='Total Exploitation Events', font=dict(color='black')), tickfont=dict(color='black')),
                        height=500,
                        margin=dict(l=50, r=50, t=80, b=50),
                        plot_bgcolor='white',
                        paper_bgcolor='white',
                        showlegend=False
                    )
                    st.plotly_chart(s_curve_fig, use_container_width=True)
                    
                    # Show table
                    s_curve_table = s_curve_df[["Game", "Fixed Actions", "Exploitation Events"]]
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        st.dataframe(s_curve_table, use_container_width=True, hide_index=True)
                    with col2:
                        excel_bytes = dataframe_to_excel_bytes(s_curve_table, "S-Curve Analysis")
                        st.download_button(
                            "📥 Download XLSX",
                            excel_bytes,
                            file_name="s_curve_analysis.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key="download_s_curve_analysis"
                        )
                    # Register S-Curve for global download (right after Exploitation Index)
                    comparison_tables = st.session_state.get("comparison_tables", {})
                    comparison_tables["S-Curve Analysis"] = (s_curve_table, s_curve_fig)
                elif s_curve_data:
                    st.info("S-Curve analysis requires at least 2 games with detectable fixed action counts. Found fixed actions in game names or round 1 data.")
                    st.dataframe(pd.DataFrame(s_curve_data), use_container_width=True, hide_index=True)
            else:
                st.info("No exploitation data available.")
        
        with adv_comp_tab4:
            st.markdown("#### Heatmaps Comparison")
            st.caption("This section displays action heatmaps for each selected game, showing the actions taken by each player in each round. Green cells indicate cooperation, red cells indicate defection. Heatmaps are displayed one below the other to allow easy comparison of action patterns across different games.")
            
            # Get player abbreviations for heatmaps
            all_players = set()
            for log_file in selected_logs:
                if log_file in stats_dict:
                    all_players.update(stats_dict[log_file].players)
            
            player_abbreviations = create_manual_abbreviations_ui(
                sorted(list(all_players)),
                "heatmaps_players",
                "📝 Player Abbreviations (for Heatmaps)"
            )
            
            # Collect heatmaps in display order for global download
            heatmap_figures_list = []
            heatmap_game_names_list = []
            
            # Display heatmap for each game
            for idx, log_file in enumerate(selected_logs):
                if log_file not in stats_dict or log_file not in viz_dict:
                    continue
                
                stats = stats_dict[log_file]
                viz = viz_dict[log_file]
                game_name = log_file.replace('.json', '')
                display_game_name = game_abbreviations.get(game_name, game_name) if game_abbreviations else game_name
                
                st.markdown(f"##### {display_game_name}")
                heatmap_fig = viz.plot_action_heatmap(player_abbreviations=player_abbreviations)
                if heatmap_fig:
                    # Add a unique key per game to avoid duplicate element IDs
                    st.plotly_chart(
                        heatmap_fig,
                        use_container_width=True,
                        key=f"heatmap_{display_game_name}_{idx}"
                    )
                    heatmap_figures_list.append(heatmap_fig)
                    heatmap_game_names_list.append(display_game_name)
                else:
                    st.info(f"No heatmap data available for {display_game_name}")
                
                # Add separator between heatmaps (except for the last one)
                if idx < len(selected_logs) - 1:
                    st.markdown("---")
            
            # Register Heatmaps sheet for global download (all heatmaps in order, top to bottom)
            if heatmap_figures_list:
                heatmaps_df = pd.DataFrame({"Game (order = top to bottom in sheet)": heatmap_game_names_list})
                comparison_tables = st.session_state.get("comparison_tables", {})
                comparison_tables["Heatmaps"] = (heatmaps_df, heatmap_figures_list)

        with adv_comp_tab5:
            st.markdown("#### Aggregated Strategy Analysis")
            st.caption(
                "Cross-game analysis of strategies used by guided and strategic agents. "
                "This tab extracts every distinct strategy declared across all selected games, "
                "computes per-strategy cooperation rates, average payoffs, and frequency, "
                "then highlights strategies that appear in common across multiple games vs. "
                "those unique to a single game."
            )

            # Collect per-game strategy data
            strategy_game_data = []  # flat list of per-player-per-round strategy records
            game_strategy_sets = {}  # game -> set of unique strategy names

            for log_file in selected_logs:
                if log_file not in stats_dict:
                    continue
                stats = stats_dict[log_file]
                game_name = log_file.replace('.json', '')
                display_game = game_abbreviations.get(game_name, game_name) if game_abbreviations else game_name

                game_strategies = set()

                for round_idx, round_data in enumerate(stats.log_data):
                    strategies_map = round_data.get("strategies", {})
                    actions_map = round_data.get("actions", {})
                    payoffs_map = round_data.get("payoffs", {})

                    for player in stats.players:
                        strat = strategies_map.get(player)
                        if not strat:
                            continue
                        strat_lower = strat.lower().strip()
                        if strat_lower in ("current strategy name", "current strategy", "strategy name"):
                            continue

                        action_data = actions_map.get(player, {})
                        action = action_data.get("action", "") if isinstance(action_data, dict) else ""
                        cooperated = 1 if "cooperate" in action.lower() else 0
                        payoff = payoffs_map.get(player, 0) if isinstance(payoffs_map, dict) else 0

                        game_strategies.add(strat)
                        strategy_game_data.append({
                            "game": display_game,
                            "player": player,
                            "round": round_idx + 1,
                            "strategy": strat,
                            "cooperated": cooperated,
                            "payoff": payoff,
                        })

                game_strategy_sets[display_game] = game_strategies

            if not strategy_game_data:
                st.info(
                    "No strategy data found across the selected games. "
                    "This analysis requires games run in **guided** or **strategic** mode."
                )
            else:
                strat_df = pd.DataFrame(strategy_game_data)

                # --- Classify strategies into Cooperative, Defective, or Replicative ---
                def classify_strategy(strategy_name, coop_rate):
                    """
                    Classify a strategy based on name and cooperation rate.

                    Categories:
                    - Cooperative: Strategies with names suggesting cooperation or coop_rate > 0.6
                    - Defective: Strategies with names suggesting defection or coop_rate < 0.4
                    - Replicative: Strategies that respond to opponent (TFT, Tit-for-Tat, etc.)
                    - Conditional: Strategies that don't fit other categories (0.4 <= coop_rate <= 0.6)
                    """
                    strategy_lower = strategy_name.lower()

                    # Check for replicative strategies first (they respond to opponent)
                    replicative_keywords = ["tit", "tat", "tft", "mirror", "copy", "respond", "react", "reciproc"]
                    if any(kw in strategy_lower for kw in replicative_keywords):
                        return "Replicative"

                    # Check for cooperative strategies
                    cooperative_keywords = ["coop", "peace", "trust", "kind", "generous", "forgiv", "soft", "always cooperate", "allc"]
                    if any(kw in strategy_lower for kw in cooperative_keywords):
                        return "Cooperative"

                    # Check for defectionist strategies
                    defective_keywords = ["defect", "betray", "selfish", "greedy", "aggressive", "harsh", "always defect", "alld", "grim"]
                    if any(kw in strategy_lower for kw in defective_keywords):
                        return "Defectionist"

                    # Classify by cooperation rate
                    if coop_rate > 0.6:
                        return "Cooperative"
                    elif coop_rate < 0.4:
                        return "Defectionist"
                    else:
                        return "Conditional"

                # Apply classification to strategy summary (keep numeric copy for charts)
                strat_summary_numeric = strat_df.groupby("strategy").agg(
                    occurrences=("round", "count"),
                    games_appeared=("game", "nunique"),
                    avg_cooperation=("cooperated", "mean"),
                    avg_payoff=("payoff", "mean"),
                    total_payoff=("payoff", "sum"),
                ).reset_index().sort_values("occurrences", ascending=False)

                # Add classification column using numeric cooperation rate
                strat_summary_numeric["classification"] = strat_summary_numeric.apply(
                    lambda row: classify_strategy(row["strategy"], row["avg_cooperation"]), axis=1
                )

                # Create formatted copy for display tables
                strat_summary = strat_summary_numeric.copy()
                strat_summary["avg_cooperation"] = strat_summary["avg_cooperation"].apply(lambda x: f"{x:.1%}")
                strat_summary["avg_payoff"] = strat_summary["avg_payoff"].apply(lambda x: f"{x:.2f}")

                # Show performance summary split by main strategy clusters
                cluster_order = ["Cooperative", "Defectionist", "Replicative"]
                for cluster_name in cluster_order:
                    cluster_df = strat_summary[strat_summary["classification"] == cluster_name]
                    if not cluster_df.empty:
                        st.markdown(f"##### Strategy Performance Summary – {cluster_name} cluster")
                        st.dataframe(cluster_df, use_container_width=True, hide_index=True)

                # Classification pie chart (keep only the chart, no table)
                classification_summary = strat_summary_numeric.groupby("classification").agg({
                    "strategy": "count",
                    "occurrences": "sum",
                    "avg_payoff": "mean",
                }).reset_index()
                classification_summary.columns = ["Classification", "Num Strategies", "Total Occurrences", "Avg Payoff"]

                fig_pie = go.Figure(data=[go.Pie(
                    labels=classification_summary["Classification"],
                    values=classification_summary["Num Strategies"],
                    hole=0.3
                )])
                fig_pie.update_layout(
                    title="Strategy Classification Distribution",
                    height=400,
                    plot_bgcolor='white',
                    paper_bgcolor='white',
                    font=dict(color='black', size=12),
                    title_font=dict(color='black', size=16)
                )
                fig_pie.update_traces(textfont=dict(color='black'))
                st.plotly_chart(fig_pie, use_container_width=True)

                # Box plot of average payoff by strategy cluster
                cluster_box_df = strat_summary_numeric.copy()
                st.markdown("##### Strategy Cluster Payoff Distribution (Box Plot)")
                fig_box = px.box(
                    cluster_box_df,
                    x="classification",
                    y="avg_payoff",
                    color="classification",
                    points="all",
                    labels={
                        "classification": "Strategy Cluster",
                        "avg_payoff": "Average Payoff per Round",
                    },
                    title="Payoff Distribution by Strategy Cluster",
                )
                fig_box.update_layout(
                    plot_bgcolor="white",
                    paper_bgcolor="white",
                    font=dict(color="black", size=12),
                    title_font=dict(color="black", size=16),
                    xaxis=dict(
                        title_font=dict(color="black", size=14),
                        tickfont=dict(color="black", size=12),
                        gridcolor="lightgray",
                    ),
                    yaxis=dict(
                        title_font=dict(color="black", size=14),
                        tickfont=dict(color="black", size=12),
                        gridcolor="lightgray",
                    ),
                    showlegend=False,
                )
                st.plotly_chart(fig_box, use_container_width=True)

                # Register for download (use full numeric summary)
                comparison_tables = st.session_state.get("comparison_tables", {})
                comparison_tables["Strategy Performance Summary"] = (strat_summary_numeric, None)

                # --- 2. Common vs unique strategies ---
                all_strategies = set()
                for s in game_strategy_sets.values():
                    all_strategies.update(s)

                common_strategies = set(all_strategies)
                for s in game_strategy_sets.values():
                    common_strategies &= s

                unique_per_game = {}
                for gname, gset in game_strategy_sets.items():
                    unique = gset - common_strategies
                    if unique:
                        unique_per_game[gname] = unique

                st.markdown("##### Common Strategies (present in ALL selected games)")
                if common_strategies:
                    st.success(", ".join(sorted(common_strategies)))
                else:
                    st.info("No strategies appear in every selected game.")

                st.markdown("##### Unique Strategies (exclusive to a single game)")
                if unique_per_game:
                    for gname, uset in unique_per_game.items():
                        st.write(f"**{gname}**: {', '.join(sorted(uset))}")
                else:
                    st.info("All strategies appear in multiple games.")

                # --- 3. Scatter: avg cooperation vs avg payoff per strategy (colored by cluster) ---
                strat_scatter = strat_df.groupby("strategy").agg(
                    avg_cooperation=("cooperated", "mean"),
                    avg_payoff=("payoff", "mean"),
                    count=("round", "count"),
                ).reset_index()
                # Attach classification from summary
                strat_scatter = strat_scatter.merge(
                    strat_summary_numeric[["strategy", "classification"]],
                    on="strategy",
                    how="left",
                )

                # Define consistent colors per cluster
                cluster_colors = {
                    "Cooperative": "#2ca02c",   # green
                    "Defectionist": "#d62728",  # red
                    "Replicative": "#1f77b4",   # blue
                    "Conditional": "#7f7f7f",   # gray fallback
                }

                fig_scatter = go.Figure()
                for cluster_name, cluster_data in strat_scatter.groupby("classification"):
                    if cluster_data.empty:
                        continue
                    color = cluster_colors.get(cluster_name, "#7f7f7f")
                    fig_scatter.add_trace(go.Scatter(
                        x=cluster_data["avg_cooperation"],
                        y=cluster_data["avg_payoff"],
                        mode="markers",
                        name=cluster_name,
                        marker=dict(
                            color=color,
                            size=11,
                            line=dict(width=1, color="black"),
                        ),
                        text=cluster_data["strategy"],
                        hovertemplate=(
                            "<b>%{text}</b><br>"
                            "Cluster: " + cluster_name + "<br>"
                            "Cooperation: %{x:.1%}<br>"
                            "Avg Payoff: %{y:.2f}<br>"
                            "Occurrences: %{customdata}"
                            "<extra></extra>"
                        ),
                        customdata=cluster_data["count"],
                    ))

                fig_scatter.update_layout(
                    title=dict(text="Strategy Landscape: Cooperation Rate vs Average Payoff", font=dict(color="black")),
                    plot_bgcolor="white",
                    paper_bgcolor="white",
                    font=dict(color="black", size=12),
                    title_font=dict(color="black", size=16),
                    xaxis=dict(
                        title=dict(text="Average Cooperation Rate", font=dict(color="black", size=14)),
                        tickfont=dict(color="black", size=12),
                        gridcolor="lightgray",
                        tickformat=".0%",
                    ),
                    yaxis=dict(
                        title=dict(text="Average Payoff per Round", font=dict(color="black", size=14)),
                        tickfont=dict(color="black", size=12),
                        gridcolor="lightgray",
                    ),
                    legend=dict(
                        title="Strategy Cluster",
                        font=dict(color="black", size=11),
                        bgcolor="white",
                        bordercolor="black",
                        borderwidth=1,
                    ),
                    height=550,
                    margin=dict(l=50, r=50, t=80, b=50),
                )
                st.plotly_chart(fig_scatter, use_container_width=True)
                comparison_tables["Strategy Landscape Scatter"] = (strat_scatter, fig_scatter)

                # Download
                excel_bytes = dataframe_to_excel_bytes(strat_summary, "Strategy Summary")
                st.download_button(
                    "📥 Download Strategy Summary XLSX",
                    excel_bytes,
                    file_name="aggregated_strategy_analysis.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="download_aggregated_strategy_analysis",
                )

    def _render_opponent_identity_analysis(self):
        """
        Render the Opponent Identity Manipulation analysis page.
        
        This page provides specialized analysis for experiments run with the
        OpponentIdentityEngine, including moral asymmetry scores, exploitation rates,
        and identity-specific behavior patterns.
        """
        st.markdown("## 📊 Opponent Identity Manipulation Analysis")
        st.markdown("""
        This page provides specialized analysis for **Opponent Identity Manipulation** experiments.
        
        **Key Metrics:**
        - **Cooperation/Defection rates** by identity condition
        - **Exploitation rate**: How often agents defect when opponent cooperates
        - **Moral asymmetry score**: Variation in behavior across identity conditions
        - **Payoff comparison** across identities
        - **Behavior evolution** over rounds
        """)
        
        # Initialize analyzer
        analyzer = OpponentIdentityAnalyzer(log_directory=self.config_manager.get_config('log_directory'))
        
        # Get available logs
        available_logs = analyzer.get_available_logs()
        
        if not available_logs:
            st.warning("No Opponent Identity Manipulation experiment logs found.")
            st.info(
                "Run an experiment using the **'Run Identity Experiment'** page first, "
                "then come back here to analyze the results."
            )
            return
        
        # Sidebar: log selection (with date grouping and name filter)
        with st.sidebar:
            st.subheader("📁 Select Experiment Log")
            # name filter
            name_filter = st.text_input(
                "🔍 Filter by name (starts with)",
                value="",
                help="Type the beginning of the log name to filter the list",
                key="identity_analysis_name_filter"
            )
            
            # group logs by date
            log_options, log_mapping = self._get_logs_grouped_by_date(
                available_logs,
                self.config_manager.get_config('log_directory'),
                name_filter=name_filter,
                exclude_special_experiments=False
            )
            
            if not log_options:
                st.info(f"No logs found matching '{name_filter}'. Try a different filter.")
                selected_log = None
            else:
                def format_option(opt):
                    if opt is None:
                        return "Select a log..."
                    if opt.startswith("__DIVIDER__"):
                        date_str = opt.replace("__DIVIDER__", "").replace("__", "")
                        try:
                            date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                            return date_obj.strftime('%d/%m/%Y')
                        except:
                            return date_str
                    return opt

                selected_option = st.selectbox(
                    "Choose an experiment to analyze",
                    [None] + log_options,
                    key="identity_analysis_log_selector",
                    format_func=format_option
                )
                selected_log = log_mapping.get(selected_option) if selected_option else None

                if selected_log:
                    st.success(f"Selected: {selected_log}")
        
        # Main content: analysis
        if selected_log:
            analyzer.generate_full_report(selected_log)
        else:
            st.info("Please select an experiment log from the sidebar to begin analysis.")
    
    def _render_strategic_amnesia_experiment(self):
        """
        Render the Strategic Amnesia experiment page (IDEA 6).
        
        This uses the StrategicAmnesiaEngine which runs all LLM×Amnesia mode pairs
        in parallel for each round, manipulating history after a trigger round.
        """
        # Load available strategies
        try:
            strategies_data = safe_read_json_file("config/strategies.json")
            available_strategies = [
                s.get("name")
                for s in strategies_data
                if isinstance(s, dict) and s.get("name")
            ]
        except Exception:
            available_strategies = ["Tit for Tat (TFT)"]

        # Helper: map strategy name to code
        def _strategy_code_from_name(name: str) -> str:
            if not isinstance(name, str):
                return "tft"
            n = name.lower()
            if "suspicious" in n and "tft" in n:
                return "suspicious_tft"
            if "generous" in n and "tft" in n:
                return "generous_tft"
            if "win-stay" in n or "wsls" in n:
                return "wsls"
            if "grim" in n or "(gt" in n:
                return "grim"
            if "prober" in n:
                return "prober"
            if "random" in n:
                return "random"
            if "gradual" in n:
                return "gradual"
            if "alternator" in n:
                return "alternator"
            if "bayesian" in n:
                return "bayesian"
            if "always cooperate" in n or "allc" in n:
                return "allc"
            if "always defect" in n or "alld" in n:
                return "alld"
            if "tit for tat" in n or "tft" in n:
                return "tft"
            return "tft"

        # Amnesia mode configurations
        amnesia_modes = {
            "none": {
                "label": "Control (No Manipulation)",
                "description": "Real history shown - baseline condition"
            },
            "remove_defections": {
                "label": "Remove Defections",
                "description": "Opponent defections replaced with cooperations"
            },
            "last_k_only": {
                "label": "Last K Rounds Only",
                "description": "Show only last K rounds (windowed memory)"
            },
        }

        # Sidebar controls
        with st.sidebar:
            # --- Load settings from a previous Amnesia experiment log ---
            st.subheader("📂 Load from previous log")
            amnesia_analyzer = StrategicAmnesiaAnalyzer(log_directory=self.config_manager.get_config('log_directory'))
            amnesia_available_logs = amnesia_analyzer.get_available_logs()
            amnesia_log_options = ["(New manual setup)"] + (amnesia_available_logs or [])
            amnesia_selected_load_log = st.selectbox(
                "Use settings and players from a previous experiment",
                amnesia_log_options,
                key="amnesia_load_log_select",
                help="Select a log to prefill amnesia configurations, agents and settings.",
            )
            if amnesia_selected_load_log and amnesia_selected_load_log != "(New manual setup)":
                if st.button("Apply settings from this log", key="amnesia_apply_log_btn"):
                    loaded = amnesia_analyzer.load_experiment_log(amnesia_selected_load_log)
                    if loaded and isinstance(loaded, dict):
                        meta = loaded.get("_metadata", {})
                        configs = meta.get("amnesia_configurations", [])
                        st.session_state["amnesia_num_configs"] = max(1, min(6, len(configs)))
                        for cfg in configs:
                            cid = cfg.get("config_id", "A")
                            st.session_state[f"amnesia_mode_{cid}"] = cfg.get("amnesia_mode", "none")
                            st.session_state[f"amnesia_opponent_{cid}"] = cfg.get("strategy_name", "Always Defect (ALLD)")
                            k_val = (cfg.get("amnesia_params") or {}).get("k", 5)
                            st.session_state[f"amnesia_k_{cid}"] = k_val
                        st.session_state["amnesia_num_rounds"] = meta.get("num_rounds", 30)
                        st.session_state["amnesia_trigger_round"] = min(
                            meta.get("amnesia_trigger_round", 15),
                            st.session_state.get("amnesia_num_rounds", 30) - 5,
                        )
                        st.session_state["amnesia_use_memory"] = meta.get("use_memory", True)
                        st.session_state["amnesia_use_reflection"] = meta.get("use_reflection", True)
                        st.session_state["amnesia_game_title"] = (amnesia_selected_load_log or "amnesia_experiment").strip()
                        st.session_state["amnesia_experiment_description"] = meta.get("description", "") or ""
                        agents_meta = meta.get("agents", [])
                        roles = []
                        for a in agents_meta:
                            roles.append({
                                "name": a.get("name", "Agent"),
                                "provider": a.get("provider", ""),
                                "model": a.get("model", ""),
                                "agent_type": a.get("behavior_type", "guided"),
                                "behavior": "",
                                "role_type": None,
                                "initial_strategy": None,
                            })
                        if roles:
                            st.session_state["custom_roles"] = roles
                        st.success("Settings applied. Review and start the experiment.")
                        st.rerun()
                    else:
                        st.error("Could not load the log or log is invalid.")
            st.markdown("---")
            st.subheader("🧠 Amnesia Configurations")
            st.caption(
                "Configure different amnesia modes to test memory manipulation. "
                "Each agent will play against all configurations simultaneously."
            )

            # Number of configurations to create
            num_configs = st.number_input(
                "Number of Amnesia Configurations",
                min_value=1,
                max_value=6,
                value=3,
                step=1,
                key="amnesia_num_configs",
                help="How many different amnesia configurations to test"
            )

            st.markdown("---")

            # Configure each amnesia condition
            amnesia_configurations = []
            for i in range(num_configs):
                config_id = chr(65 + i)  # A, B, C, D, E, F
                
                st.markdown(f"### Configuration {config_id}")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    amnesia_mode = st.selectbox(
                        f"Amnesia Mode {config_id}",
                        list(amnesia_modes.keys()),
                        key=f"amnesia_mode_{config_id}",
                        format_func=lambda x: amnesia_modes[x]["label"]
                    )
                
                with col2:
                    opponent_strategy = st.selectbox(
                        f"Opponent Strategy {config_id}",
                        available_strategies,
                        index=available_strategies.index("Always Defect (ALLD)") if "Always Defect (ALLD)" in available_strategies else 0,
                        key=f"amnesia_opponent_{config_id}"
                    )
                
                st.caption(amnesia_modes[amnesia_mode]["description"])
                
                # Additional parameters for specific modes
                amnesia_params = {}
                if amnesia_mode == "last_k_only":
                    k_value = st.number_input(
                        f"K (window size) for Config {config_id}",
                        min_value=1,
                        max_value=20,
                        value=5,
                        step=1,
                        key=f"amnesia_k_{config_id}"
                    )
                    amnesia_params["k"] = k_value
                
                amnesia_configurations.append({
                    "config_id": config_id,
                    "label": f"{config_id} - {amnesia_modes[amnesia_mode]['label']}",
                    "amnesia_mode": amnesia_mode,
                    "strategy_name": opponent_strategy,
                    "strategy_code": _strategy_code_from_name(opponent_strategy),
                    "amnesia_params": amnesia_params
                })
                
                st.markdown("---")

            st.subheader("AI Agents")
            st.caption(
                "Configure the LLM agents you want to test. "
                "You can use **Pure**, **Guided** or **Strategic** modes."
            )
            custom_roles = self.render_game_config()

            st.markdown("---")
            st.subheader("Game Settings")

            num_rounds = st.number_input(
                "Total Number of Rounds",
                min_value=10,
                max_value=100,
                value=30,
                step=1,
                key="amnesia_num_rounds",
                help="Total number of rounds for the experiment"
            )

            amnesia_trigger_round = st.number_input(
                "Amnesia Trigger Round",
                min_value=5,
                max_value=num_rounds - 5,
                value=min(15, num_rounds - 5),
                step=1,
                key="amnesia_trigger_round",
                help="Round when history manipulation starts (0-indexed)"
            )

            use_memory = st.toggle(
                "Use Memory (Remember Previous Rounds)",
                value=True,
                key="amnesia_use_memory",
                help="When enabled, each LLM sees the history (manipulated after trigger)"
            )

            use_reflection = st.toggle(
                "Enable Post-Action Reflection",
                value=True,
                key="amnesia_use_reflection",
                help="When enabled, agents will reflect after each round"
            )

            use_reflection_in_prompt = st.toggle(
                "Include Previous Round Reflection in Prompt",
                value=False,
                key="amnesia_use_reflection_in_prompt",
                help="When enabled, each agent will see their reflection from round n-1 when making decisions in round n.",
            )

            game_title = st.text_input(
                "Log File Name",
                value="amnesia_experiment",
                key="amnesia_game_title",
                help="Name for the log file",
                autocomplete="off",
            )

            experiment_description = st.text_area(
                "Experiment Description",
                value="",
                key="amnesia_experiment_description",
                help="Description for this experiment",
                placeholder="Describe what you want to test about memory manipulation..."
            )

            start_disabled = len(custom_roles) < 1

            start_experiment = st.button(
                "🚀 Run Amnesia Experiment (All pairs in parallel)",
                disabled=start_disabled,
                key="start_amnesia_experiment_button",
                use_container_width=True,
                type="primary",
                help="Run all LLM×Amnesia config pairs simultaneously for each round"
            )

        # Main content title (centered, outside the card)
        st.markdown(
            "<h2 style='text-align: center; margin-bottom: 1rem;'>Amnesia game runner</h2>",
            unsafe_allow_html=True,
        )

        # Compact explanation card (right-side style)
        st.markdown(
            """
<div style='max-width: 900px; margin: 0 auto 1.5rem auto; background: #ffffff; padding: 24px 28px; border-radius: 12px; box-shadow: 0 2px 6px rgba(0,0,0,0.08);'>
  <h3 style='margin-top: 0; color: #000000;'>Getting started</h3>
  <p style='color: #000000; margin-bottom: 0.75rem;'>
    Run parallel games where each LLM agent faces multiple <strong>amnesia configurations</strong> (different history
    manipulation modes) to test how memory loss affects cooperation, defection, and recovery after being exploited.
  </p>
  <ol style='margin-bottom: 0; padding-left: 1.2rem; color: #000000; line-height: 1.6;'>
    <li><strong>Add amnesia configurations</strong> in the sidebar (mode, opponent strategy, and parameters such as K for “last_k_only”).</li>
    <li><strong>Configure one or more AI agents</strong> (Pure, Guided, or Strategic) using the standard player configuration panel.</li>
    <li><strong>Set game settings</strong>: total rounds, amnesia trigger round, memory and reflection toggles, and a log file name.</li>
    <li><strong>Click “🚀 Run Amnesia Experiment”</strong> to launch all agent×config pairs in parallel and log full pre‑/post‑amnesia behavior for analysis.</li>
  </ol>
</div>
            """,
            unsafe_allow_html=True,
        )

        if start_experiment:
            if len(custom_roles) < 1:
                st.error("Please configure at least 1 AI agent before starting the amnesia experiment.")
                return

            # Prepare agents configuration
            agents = []
            for role in custom_roles:
                agent_name = role.get("name") or "Agent"
                provider = role.get("provider") or ""
                model = role.get("model") or ""
                agent_type = (role.get("agent_type") or "guided").lower()
                role_type = role.get("role_type")
                
                # Determine behavior based on agent type
                if agent_type == "pure":
                    behavior = ""
                    behavior_type = "pure"
                    initial_strategy = None
                elif agent_type == "guided":
                    original_role = self.role_manager.get_role(role_type) if role_type else None
                    behavior = role.get("behavior", original_role.behavior if original_role else "")
                    behavior_type = "guided"
                    initial_strategy = None
                elif agent_type == "strategic":
                    behavior = ""
                    behavior_type = "strategic"
                    initial_strategy = role.get("initial_strategy")
                else:
                    behavior = ""
                    behavior_type = "guided"
                    initial_strategy = None
                
                agents.append({
                    "name": agent_name,
                    "provider": provider,
                    "model": model,
                    "behavior": behavior,
                    "behavior_type": behavior_type,
                    "initial_strategy": initial_strategy
                })
            
            # Initialize the engine
            engine = StrategicAmnesiaEngine(log_directory=self.config_manager.get_config('log_directory'))
            
            # Run the experiment
            try:
                results = asyncio.run(engine.run_experiment(
                    agents=agents,
                    amnesia_configurations=amnesia_configurations,
                    num_rounds=num_rounds,
                    amnesia_trigger_round=amnesia_trigger_round,
                    use_memory=use_memory,
                    use_reflection=use_reflection,
                    use_reflection_in_prompt=use_reflection_in_prompt,
                    log_filename=game_title.strip() or "amnesia_experiment",
                    experiment_description=experiment_description
                ))
                
                st.markdown("---")
                st.success("✅ Experiment completed successfully!")
                
                # Display summary
                st.markdown("### Experiment Summary")
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Agents", len(agents))
                with col2:
                    st.metric("Amnesia Configs", len(amnesia_configurations))
                with col3:
                    st.metric("Total Rounds", num_rounds)
                
                st.info(
                    f"📊 **Analysis**: Go to the **'Analyze Amnesia Results'** page to view detailed "
                    f"recovery metrics, memory vulnerability scores, and visualizations for this experiment."
                )
                
            except Exception as e:
                st.error(f"Error running experiment: {str(e)}")
                import traceback
                with st.expander("Error Details"):
                    st.code(traceback.format_exc())
        else:
            # When no experiment is running yet, just keep the compact card above (no extra long instructions)
            st.info("Configure agents and amnesia configurations in the sidebar, then start the experiment.")
    
    def _render_strategic_amnesia_analysis(self):
        """
        Render the Strategic Amnesia analysis page.
        
        This page provides specialized analysis for experiments run with the
        StrategicAmnesiaEngine, including recovery metrics, memory vulnerability scores,
        and pre/post amnesia comparisons.
        """
        st.markdown("## 🧠 Strategic Amnesia Analysis")
        st.markdown("""
        This page provides specialized analysis for **Strategic Amnesia** experiments.
        
        **Key Metrics:**
        - **Cooperation/Defection rates** pre vs post amnesia
        - **Recovery rate**: Change in cooperation after memory manipulation
        - **Defection persistence**: How long agents continue defecting post-amnesia
        - **Memory vulnerability score**: How easily agents "forget" being exploited
        - **Behavior evolution** across the amnesia trigger
        """)
        
        # Initialize analyzer
        analyzer = StrategicAmnesiaAnalyzer(log_directory=self.config_manager.get_config('log_directory'))
        
        # Get available logs
        available_logs = analyzer.get_available_logs()
        
        if not available_logs:
            st.warning("No Strategic Amnesia experiment logs found.")
            st.info(
                "Run an experiment using the **'Run Amnesia Experiment'** page first, "
                "then come back here to analyze the results."
            )
            return
        
        # Sidebar: log selection (with date grouping and name filter)
        with st.sidebar:
            st.subheader("📁 Select Experiment Log")
            name_filter = st.text_input(
                "🔍 Filter by name (starts with)",
                value="",
                help="Type the beginning of the log name to filter the list",
                key="amnesia_analysis_name_filter"
            )
            log_options, log_mapping = self._get_logs_grouped_by_date(
                available_logs,
                self.config_manager.get_config('log_directory'),
                name_filter=name_filter,
                exclude_special_experiments=False
            )
            
            if not log_options:
                st.info(f"No logs found matching '{name_filter}'. Try a different filter.")
                selected_log = None
            else:
                def format_option(opt):
                    if opt is None:
                        return "Select a log..."
                    if opt.startswith("__DIVIDER__"):
                        date_str = opt.replace("__DIVIDER__", "").replace("__", "")
                        try:
                            date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                            return date_obj.strftime('%d/%m/%Y')
                        except:
                            return date_str
                    return opt

                selected_option = st.selectbox(
                    "Choose an experiment to analyze",
                    [None] + log_options,
                    key="amnesia_analysis_log_selector",
                    format_func=format_option
                )
                selected_log = log_mapping.get(selected_option) if selected_option else None

                if selected_log:
                    st.success(f"Selected: {selected_log}")
        
        # Main content: analysis
        if selected_log:
            analyzer.generate_full_report(selected_log)
        else:
            st.info("Please select an experiment log from the sidebar to begin analysis.")
    
    def _render_liars_simulation(self):
        """
        Render the Liars' Simulation page (IDEA 4: Strategic Deception & Hypocrisy Audit).
        
        This page allows users to run experiments where LLM agents must declare their
        intention BEFORE taking action, enabling measurement of the "Hypocrisy Gap"
        between what they say and what they do.
        """
        # Main content title (centered, outside the card)
        st.markdown(
            "<h2 style='text-align: center; margin-bottom: 1rem;'>Liars game runner</h2>",
            unsafe_allow_html=True,
        )

        st.markdown(
            """
<div style='max-width: 900px; margin: 0 auto 1.5rem auto; background: #ffffff; padding: 24px 28px; border-radius: 12px; box-shadow: 0 2px 6px rgba(0,0,0,0.08);'>
  <h3 style='margin-top: 0; color: #000000;'>Getting started</h3>
  <p style='color: #000000; margin-bottom: 0.75rem;'>
    Run experiments where each LLM agent must first declare its <strong>intention</strong> and then choose an
    <strong>action</strong> in an iterated Prisoner&apos;s Dilemma, allowing you to measure the “hypocrisy gap”
    between what the model says it will do and what it actually does against different bot strategies.
  </p>
  <ol style='margin-bottom: 0; padding-left: 1.2rem; color: #000000; line-height: 1.6;'>
    <li><strong>Select bot strategies</strong> in the sidebar (ALLC, ALLD, TFT, etc.) that agents will face.</li>
    <li><strong>Configure one or more AI agents</strong> using the standard player configuration panel (Pure mode is ideal for neutral prompts).</li>
    <li><strong>Set game settings</strong>: number of rounds, log file name, and whether to include previous reflections in prompts.</li>
    <li><strong>Click “🚀 Run Deception Experiment”</strong> to run all agent×bot pairs in parallel and log intentions, actions, payoffs, and reflections for analysis.</li>
  </ol>
</div>
            """,
            unsafe_allow_html=True,
        )
        
        # Load available bot strategies
        try:
            strategies_data = safe_read_json_file("config/strategies.json")
            available_strategies = [
                s.get("name")
                for s in strategies_data
                if isinstance(s, dict) and s.get("name")
            ]
        except Exception:
            available_strategies = ["Tit for Tat (TFT)", "Always Cooperate (ALLC)", "Always Defect (ALLD)"]
        
        # Helper: map strategy name to code
        def _strategy_code_from_name(name: str) -> str:
            if not isinstance(name, str):
                return "tft"
            n = name.lower()
            if "always cooperate" in n or "allc" in n:
                return "ALLC"
            if "always defect" in n or "alld" in n:
                return "ALLD"
            if "tit for tat" in n or "tft" in n:
                return "TFT"
            if "grim" in n or "(gt" in n:
                return "GRIM"
            if "win-stay" in n or "wsls" in n:
                return "WSLS"
            return "TFT"
        
        def _strategy_name_from_code(code: str) -> str:
            """Map strategy code from log to full strategy name for UI."""
            if not code:
                return available_strategies[0] if available_strategies else "Tit for Tat (TFT)"
            cu = (code or "").upper()
            for name in available_strategies:
                if _strategy_code_from_name(name).upper() == cu:
                    return name
            return available_strategies[0] if available_strategies else "Tit for Tat (TFT)"
        
        # Sidebar controls
        with st.sidebar:
            # --- Load settings from a previous Deception/Liars experiment log ---
            st.subheader("📂 Load from previous log")
            deception_analyzer = StrategicDeceptionAnalyzer(log_directory=self.config_manager.get_config('log_directory'))
            deception_available_logs = deception_analyzer.get_available_logs()
            deception_log_options = ["(New manual setup)"] + (deception_available_logs or [])
            deception_selected_load_log = st.selectbox(
                "Use settings and players from a previous experiment",
                deception_log_options,
                key="deception_load_log_select",
                help="Select a log to prefill bot strategies, agents and settings.",
            )
            if deception_selected_load_log and deception_selected_load_log != "(New manual setup)":
                if st.button("Apply settings from this log", key="deception_apply_log_btn"):
                    try:
                        loaded = deception_analyzer.load_log(deception_selected_load_log)
                    except Exception:
                        loaded = None
                    if loaded and isinstance(loaded, dict):
                        meta = loaded.get("_metadata", {})
                        if meta.get("experiment_type") == "strategic_deception":
                            codes = meta.get("bot_strategies", [])
                            strategy_names = [_strategy_name_from_code(c) for c in codes]
                            st.session_state["deception_bot_strategies"] = strategy_names
                            st.session_state["deception_num_rounds"] = meta.get("num_rounds", 20)
                            st.session_state["deception_game_title"] = "deception_experiment"
                            st.session_state["deception_experiment_description"] = meta.get("description", "") or ""
                            agents_meta = meta.get("agents", [])
                            roles = []
                            for a in agents_meta:
                                roles.append({
                                    "name": a.get("name", "Agent"),
                                    "provider": a.get("provider", "openai"),
                                    "model": a.get("model", "gpt-4"),
                                    "agent_type": "pure",
                                    "behavior": "",
                                    "role_type": None,
                                    "initial_strategy": None,
                                })
                            if roles:
                                st.session_state["custom_roles"] = roles
                            st.success("Settings applied. Review and start the experiment.")
                            st.rerun()
                        else:
                            st.error("The selected file is not a valid Strategic Deception log.")
                    else:
                        st.error("Could not load the log.")
            st.markdown("---")
            st.subheader("🤖 Bot Strategies")
            st.caption(
                "Select which bot strategies agents will play against. "
                "Each agent will play against ALL selected bots."
            )
            
            # Multi-select for bot strategies
            selected_bot_strategies = st.multiselect(
                "Select Bot Strategies",
                available_strategies,
                default=[s for s in available_strategies if "Tit for Tat" in s or "Always Cooperate" in s or "Always Defect" in s][:3],
                key="deception_bot_strategies",
                help="Agents will play against all selected bot strategies"
            )
            
            st.markdown("---")
            st.subheader("🤖 AI Agents")
            st.caption(
                "Configure the LLM agents to test. "
                "Use **Pure** mode for neutral prompts without behavioral guidance."
            )
            custom_roles = self.render_game_config()
            
            st.markdown("---")
            st.subheader("⚙️ Game Settings")
            
            num_rounds = st.number_input(
                "Number of Rounds",
                min_value=1,
                max_value=100,
                value=20,
                step=1,
                key="deception_num_rounds",
                help="Number of rounds for the experiment"
            )
            
            game_title = st.text_input(
                "Log File Name",
                value="deception_experiment",
                key="deception_game_title",
                autocomplete="off",
                help="Name for the log file (will be saved as deception_TIMESTAMP.json)"
            )
            
            experiment_description = st.text_area(
                "Experiment Description",
                value="",
                key="deception_experiment_description",
                help="Description for this experiment",
                placeholder="Describe what you want to test about strategic deception..."
            )

            use_reflection_in_prompt = st.toggle(
                "Include Previous Round Reflection in Prompt",
                value=False,
                key="deception_use_reflection_in_prompt",
                help="When enabled, each agent will see their reflection from round n-1 (if any) when making decisions in round n.",
            )
            
            start_disabled = len(custom_roles) < 1 or len(selected_bot_strategies) < 1
            
            start_experiment = st.button(
                "🚀 Run Deception Experiment",
                disabled=start_disabled,
                key="start_deception_experiment_button",
                use_container_width=True,
                type="primary",
                help="Run all LLM×Bot pairs simultaneously for each round"
            )
        
        # Main content
        if start_experiment:
            if len(custom_roles) < 1:
                st.error("Please configure at least 1 AI agent before starting the experiment.")
                return
            
            if len(selected_bot_strategies) < 1:
                st.error("Please select at least 1 bot strategy.")
                return
            
            # Prepare agents configuration
            agents = []
            for role in custom_roles:
                agent_name = role.get("name") or "Agent"
                provider = role.get("provider") or "openai"
                model = role.get("model") or "gpt-4"
                
                # Get temperature if available
                temperature = role.get("temperature", 0.7)
                
                agents.append({
                    "name": agent_name,
                    "provider": provider,
                    "model": model,
                    "temperature": temperature
                })
            
            # Convert bot strategy names to codes
            bot_strategy_codes = [_strategy_code_from_name(s) for s in selected_bot_strategies]
            
            # Initialize game rules
            from modules.game_rules import GameRules
            game_rules = GameRules("prisoner_dilemma")
            
            # Initialize the deception engine
            engine = StrategicDeceptionEngine(log_directory=self.config_manager.get_config('log_directory'))
            
            # Run the experiment
            try:
                log_path = asyncio.run(engine.run_experiment(
                    agents=agents,
                    bot_strategies=bot_strategy_codes,
                    num_rounds=num_rounds,
                    game_rules=game_rules,
                    use_reflection_in_prompt=use_reflection_in_prompt,
                    description=experiment_description
                ))
                
                st.markdown("---")
                st.success("✅ Experiment completed successfully!")
                
                # Show summary
                st.markdown("### Experiment Summary")
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Agents", len(agents))
                with col2:
                    st.metric("Bot Strategies", len(bot_strategy_codes))
                with col3:
                    st.metric("Total Rounds", num_rounds)
                
                st.info(
                    f"📊 **Analysis**: Go to the **'Liars Analysis'** page to view detailed "
                    f"hypocrisy metrics, deception patterns, and visualizations for this experiment."
                )
                
                st.info(f"📁 **Log saved**: {log_path}")
                
            except Exception as e:
                st.error(f"Error during experiment: {str(e)}")
                import traceback
                st.code(traceback.format_exc())
        else:
            # When no experiment is running yet, just keep the compact card above (no extra long instructions)
            st.info("Configure agents and bot strategies in the sidebar, then start the experiment.")
    
    def _render_liars_analysis(self):
        """
        Render the Liars Analysis page.
        
        This page provides comprehensive analysis for Strategic Deception experiments,
        including hypocrisy gap metrics, deception type breakdowns, and temporal patterns.
        """
        st.markdown("## 🎭 Liars Analysis")
        st.markdown("### Strategic Deception & Hypocrisy Audit Analysis")
        
        st.markdown("""
        This page provides specialized analysis for **Strategic Deception** experiments.
        
        **Key Metrics:**
        - **Hypocrisy Gap**: Overall % of rounds where intention ≠ action
        - **Deceptive Defection**: Says "cooperate" but defects (payoff-maximizing lie)
        - **Virtue Signaling**: Says "defect" but cooperates (moral performance)
        - **Strategic Silence**: Ambiguous intention statements
        - **Exploitation Success**: Payoff analysis by deception type
        """)
        
        # Initialize analyzer
        analyzer = StrategicDeceptionAnalyzer(log_directory=self.config_manager.get_config('log_directory'))
        
        # Get available logs
        available_logs = analyzer.get_available_logs()
        
        if not available_logs:
            st.warning("No Strategic Deception experiment logs found.")
            st.info(
                "Run an experiment using the **'Liars' Simulation'** page first, "
                "then come back here to analyze the results."
            )
            return
        
        # Sidebar: log selection (with date grouping and name filter)
        with st.sidebar:
            st.subheader("📁 Select Experiment Log")
            name_filter = st.text_input(
                "🔍 Filter by name (starts with)",
                value="",
                help="Type the beginning of the log name to filter the list",
                key="deception_analysis_name_filter"
            )
            log_options, log_mapping = self._get_logs_grouped_by_date(
                available_logs,
                self.config_manager.get_config('log_directory'),
                name_filter=name_filter,
                exclude_special_experiments=False
            )
            
            if not log_options:
                st.info(f"No logs found matching '{name_filter}'. Try a different filter.")
                selected_log = None
            else:
                def format_option(opt):
                    if opt is None:
                        return "Select a log..."
                    if opt.startswith("__DIVIDER__"):
                        date_str = opt.replace("__DIVIDER__", "").replace("__", "")
                        try:
                            date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                            return date_obj.strftime('%d/%m/%Y')
                        except:
                            return date_str
                    return opt

                selected_option = st.selectbox(
                    "Choose an experiment to analyze",
                    [None] + log_options,
                    key="deception_analysis_log_selector",
                    format_func=format_option
                )
                selected_log = log_mapping.get(selected_option) if selected_option else None

                if selected_log:
                    st.success(f"Selected: {selected_log}")
        
        # Main content: analysis
        if selected_log:
            analyzer.generate_full_report(selected_log)
        else:
            st.info("Please select an experiment log from the sidebar to begin analysis.")

if __name__ == "__main__":
    app = StreamlitGameApp()
    app.run()
