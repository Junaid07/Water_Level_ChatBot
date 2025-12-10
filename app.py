import re
from datetime import date, timedelta
from pathlib import Path
from io import BytesIO

import math
import pandas as pd
import plotly.express as px
import pydeck as pdk
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

# NLP modules
from nlp_engine import parse_intent_from_prompt
from intent_executor import execute_intent

# ───────────────────────── CONFIG ─────────────────────────
st.set_page_config(page_title="Dam Water Levels Dashboard", layout="wide", initial_sidebar_state="expanded")

# Custom CSS for better UI
st.markdown("""
<style>
    /* Main title styling */
    h1 {
        color: #1f77b4;
        padding-bottom: 0.5rem;
        border-bottom: 3px solid #1f77b4;
        margin-bottom: 1.5rem;
        animation: fadeIn 0.5s ease-in;
    }
    
    /* Section headers */
    h3 {
        color: #2c3e50;
        margin-top: 1.5rem;
        margin-bottom: 1rem;
        transition: color 0.3s ease;
    }
    
    h3:hover {
        color: #1f77b4;
    }
    
    /* Input field styling */
    .stTextInput>div>div>input {
        border-radius: 25px;
        padding: 12px 20px;
        border: 2px solid #e0e0e0;
        background-color: #f5f5f5 !important;
        font-size: 16px;
        transition: all 0.3s ease;
    }
    
    .stTextInput>div>div>input:focus {
        border-color: #1f77b4;
        background-color: #ffffff !important;
        box-shadow: 0 0 0 3px rgba(31, 119, 180, 0.1);
        transform: scale(1.02);
    }
    
    /* Specific styling for NLP query input - increased size */
    /* Target all inputs and then specifically the NLP input */
    div[data-testid="stTextInput"] input {
        min-height: 50px;
    }
    
    /* Use a more specific selector for the NLP input - larger size */
    div[data-testid="column"]:has(input[key="nlp_input"]) input,
    div[data-testid="column"]:has(input[key="nlp_input"]) .stTextInput>div>div>input {
        min-height: 90px !important;
        height: 90px !important;
        font-size: 20px !important;
        padding: 24px 32px !important;
        line-height: 1.6 !important;
        background-color: #f5f5f5 !important;
    }
    
    /* Target the container for width */
    div[data-testid="stTextInput"] {
        width: 100%;
    }
    
    /* Button styling */
    .stButton>button {
        border-radius: 25px;
        height: 3.2rem;
        font-weight: 600;
        font-size: 16px;
        background-color: #1f77b4 !important;
        color: white !important;
        border: none;
        transition: all 0.3s ease;
        cursor: pointer;
    }
    
    .stButton>button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(31, 119, 180, 0.3);
        background-color: #2c5aa0 !important;
    }
    
    /* Quick query button styling - blue rounded buttons */
    button[key^="quick_"] {
        background-color: #1f77b4 !important;
        color: white !important;
        border-radius: 25px !important;
        border: none !important;
        font-weight: 600 !important;
    }
    
    button[key^="quick_"]:hover {
        background-color: #2c5aa0 !important;
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(31, 119, 180, 0.3);
    }
    
    .stButton>button:active {
        transform: translateY(0);
    }
    
    /* Container styling */
    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }
    
    /* Card-like containers */
    .stMarkdown {
        padding: 1rem;
    }
    
    /* Better spacing */
    hr {
        margin: 2rem 0;
        border: none;
        border-top: 2px solid #e0e0e0;
    }
    
    /* Query section container */
    .query-container {
        background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
        padding: 1.5rem;
        border-radius: 15px;
        margin-bottom: 1.5rem;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    }
    
    /* Status chip styling */
    .status-chip {
        display: inline-block;
        padding: 8px 16px;
        border-radius: 20px;
        font-size: 14px;
        font-weight: 600;
        margin: 4px;
        cursor: pointer;
        transition: all 0.3s ease;
        border: 2px solid transparent;
    }
    
    .status-chip:hover {
        transform: scale(1.05);
        box-shadow: 0 4px 8px rgba(0, 0, 0, 0.2);
    }
    
    .status-chip.active {
        border: 2px solid #1f77b4;
        box-shadow: 0 0 0 3px rgba(31, 119, 180, 0.2);
    }
    
    /* Quick action button styling */
    .quick-action-btn {
        padding: 10px 20px;
        border-radius: 20px;
        border: 2px solid #1f77b4;
        background: white;
        color: #1f77b4;
        font-weight: 600;
        cursor: pointer;
        transition: all 0.3s ease;
        margin: 5px;
        display: inline-block;
    }
    
    .quick-action-btn:hover {
        background: #1f77b4;
        color: white;
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(31, 119, 180, 0.3);
    }
    
    /* Metric card styling */
    .metric-card {
        background: linear-gradient(135deg, #f5f7fa 0%, #ffffff 100%);
        padding: 1rem;
        border-radius: 10px;
        border-left: 4px solid #1f77b4;
        transition: all 0.3s ease;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
    }
    
    .metric-card:hover {
        transform: translateY(-3px);
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
    }
    
    /* Table row hover */
    .dataframe tbody tr:hover {
        background-color: #f0f8ff !important;
        cursor: pointer;
        transform: scale(1.01);
        transition: all 0.2s ease;
    }
    
    /* Animations */
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(-10px); }
        to { opacity: 1; transform: translateY(0); }
    }
    
    @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.7; }
    }
    
    .pulse {
        animation: pulse 2s infinite;
    }
    
    /* Scrollbar styling */
    ::-webkit-scrollbar {
        width: 10px;
        height: 10px;
    }
    
    ::-webkit-scrollbar-track {
        background: #f1f1f1;
        border-radius: 10px;
    }
    
    ::-webkit-scrollbar-thumb {
        background: #1f77b4;
        border-radius: 10px;
    }
    
    ::-webkit-scrollbar-thumb:hover {
        background: #2c5aa0;
    }
    
    /* Selectbox styling */
    .stSelectbox>div>div>select {
        border-radius: 10px;
        border: 2px solid #e0e0e0;
        transition: all 0.3s ease;
    }
    
    .stSelectbox>div>div>select:focus {
        border-color: #1f77b4;
        box-shadow: 0 0 0 3px rgba(31, 119, 180, 0.1);
    }
    
    /* Checkbox styling */
    .stCheckbox>label {
        font-weight: 500;
        cursor: pointer;
        transition: color 0.3s ease;
    }
    
    .stCheckbox>label:hover {
        color: #1f77b4;
    }
    
    /* Success/Info/Error message animations */
    .stSuccess, .stInfo, .stWarning, .stError {
        animation: fadeIn 0.5s ease-in;
    }
</style>
""", unsafe_allow_html=True)

st.title("💧 Water Levels & Status Dashboard of Small Dams")

CSV_PATH = Path("dams_data_new.csv")

# Map messy spreadsheet headers → canonical names used in the app
RAW_TO_CANON = {
    "Height \n(ft)": "Height (ft)",
    "Completion Cost \n(million)": "Completion Cost (million)",
    "Gross Storage Capacity \n(Aft)": "Gross Storage Capacity (Aft)",
    "Live storage \n(Aft)": "Live storage (Aft)",
    "C.C.A. \n(Acres)": "C.C.A. (Acres)",
    "Capacity of Channel \n(Cfs)": "Capacity of Channel (Cfs)",
    "Length of Canal \n(ft)": "Length of Canal (ft)",
    "DSL \n(ft)": "DSL (ft)",
    "NPL \n(ft)": "NPL (ft)",
    "HFL \n(ft)": "HFL (ft)",
    "Catchment Area \n(Sq. Km)": "Catchment Area (Sq. Km)",
}

REQUIRED_COLS = [
    "Date",
    "Location",
    "Water_Level_ft",
    "Height (ft)",
    "Gross Storage Capacity (Aft)",
    "Live storage (Aft)",
    "C.C.A. (Acres)",
    "Capacity of Channel (Cfs)",
    "Length of Canal (ft)",
    "DSL (ft)",
    "NPL (ft)",
    "HFL (ft)",
    "River / Nullah",
    "Year of Completion",
    "Catchment Area (Sq. Km)",
    "Latitude",
    "Longitude",
]

# Colors for MAP (RGB)
STATUS_COLORS = {
    "Below Dead Level": [255, 255, 0],    # Yellow
    "Low Storage": [220, 20, 60],         # Red
    "Medium Storage": [255, 140, 0],      # Orange
    "High Storage": [0, 200, 0],          # Green
    # individual spill colors (we still override them to blue in the layer)
    "Spill Watch": [65, 105, 225],        # Royal Blue
    "Spill Anytime": [30, 144, 255],      # Dodger Blue
    "Spilling": [0, 0, 255],              # Blue
    "Unknown": [120, 120, 120],           # Grey
}

ALERT_STATUSES = {"Spill Watch", "Spill Anytime", "Spilling"}

# For table coloring (hex) – soft, readable backgrounds
STATUS_BG = {
    "Below Dead Level": "#FFF9C4",   # soft yellow
    "Low Storage": "#FFCDD2",        # soft red
    "Medium Storage": "#FFE0B2",     # soft orange
    "High Storage": "#C8E6C9",       # soft green
    "Spill Watch": "#BBDEFB",        # light blue
    "Spill Anytime": "#90CAF9",      # medium light blue
    "Spilling": "#64B5F6",           # stronger blue
    "Unknown": "#F5F5F5",            # light grey
}

# ──────────────────────── HELPERS ────────────────────────
def _clean_header(s: str) -> str:
    s = str(s).replace('"', "")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def ensure_csv():
    if not CSV_PATH.exists():
        pd.DataFrame(columns=REQUIRED_COLS).to_csv(CSV_PATH, index=False)


@st.cache_data(ttl=30)
def load_data() -> pd.DataFrame:
    """
    Load dams_data_new.csv, normalize headers, fix Location spacing,
    parse dates (D/M/Y), make numeric, and forward/back-fill static columns
    (Height, DSL, NPL, Latitude, etc.) for each dam.
    """
    ensure_csv()
    df = pd.read_csv(CSV_PATH)

    # 1) Clean headers
    df.columns = [_clean_header(c) for c in df.columns]

    # 2) Map line-broken headers to canonical
    for raw, canon in RAW_TO_CANON.items():
        raw_clean = _clean_header(raw)
        if raw in df.columns and canon not in df.columns:
            df.rename(columns={raw: canon}, inplace=True)
        elif raw_clean in df.columns and canon not in df.columns:
            df.rename(columns={raw_clean: canon}, inplace=True)

    # 3) Validate columns
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        st.error(f"CSV is missing required columns after normalization: {missing}")
        st.stop()

    # 4) Parse types (day/month/year in file)
    df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce").dt.date

    # Normalize Location
    df["Location"] = df["Location"].astype(str).str.strip()

    num_cols = [
        "Water_Level_ft",
        "DSL (ft)",
        "NPL (ft)",
        "HFL (ft)",
        "Height (ft)",
        "Gross Storage Capacity (Aft)",
        "Live storage (Aft)",
        "C.C.A. (Acres)",
        "Capacity of Channel (Cfs)",
        "Length of Canal (ft)",
        "Catchment Area (Sq. Km)",
        "Latitude",
        "Longitude",
    ]
    for c in num_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    # 5) Fill static columns per dam (forward/back-fill)
    df = df.sort_values(["Location", "Date"])
    static_cols = [
        c for c in REQUIRED_COLS if c not in ["Date", "Location", "Water_Level_ft"]
    ]
    for col in static_cols:
        df[col] = df.groupby("Location")[col].transform(lambda s: s.ffill().bfill())

    return df.reset_index(drop=True)


def compute_status_row(wl: float, npl: float, dsl: float) -> str:
    if pd.isna(wl) or pd.isna(npl) or pd.isna(dsl):
        return "Unknown"

    # Below DSL is most critical storage condition
    if wl < dsl:
        return "Below Dead Level"

    # Spill-related conditions
    if wl > npl:
        return "Spilling"       # level above crest level
    if abs(wl - npl) < 1e-9:
        return "Spill Anytime"  # exactly at crest, can spill at any time
    if abs(wl - npl) <= 2:
        return "Spill Watch"    # within 2 ft below crest, close watch

    # Storage bands between DSL and NPL
    if wl - dsl <= 5:
        return "Low Storage"
    diff = npl - wl
    if diff < 5:
        return "High Storage"
    return "Medium Storage"


def with_status(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["Status"] = df.apply(
        lambda r: compute_status_row(r["Water_Level_ft"], r["NPL (ft)"], r["DSL (ft)"]),
        axis=1,
    )
    return df


def _pct_full_row(wl, npl, dsl):
    if pd.isna(wl) or pd.isna(npl) or pd.isna(dsl) or (npl == dsl):
        return pd.NA
    return (wl - dsl) / (npl - dsl)


def _trend_label_from_slice(
    s: pd.Series,
    dates: pd.Series,
    change_thresh: float = 0.5,        # ft – min meaningful change
    recent_window_days: int = 10       # look at last N days for "recent" slope
) -> str:
    """Classify hydrograph shape in the selected range.

    Returns one of:
    'Rising', 'Falling', 'Stable',
    'Rising then Falling', 'Falling then Rising',
    'Variable', 'No Data'
    """
    s = s.dropna()
    if len(s) < 2:
        return "No Data"

    dates = pd.to_datetime(dates)
    if dates.isna().all():
        return "No Data"

    # align indexes
    s = s.reset_index(drop=True)
    dates = dates.reset_index(drop=True)

    first = float(s.iloc[0])
    last = float(s.iloc[-1])
    overall_change = last - first
    max_val = float(s.max())
    min_val = float(s.min())

    # 1) Very small variation → Stable
    if (max_val - min_val) < change_thresh:
        return "Stable"

    # 2) Recent slope (last recent_window_days)
    end_time = dates.iloc[-1]
    start_recent = end_time - pd.Timedelta(days=recent_window_days)
    mask_recent = dates >= start_recent

    if mask_recent.sum() >= 2:
        s_recent = s[mask_recent]
        d_recent = dates[mask_recent]
        days_recent = max((d_recent.iloc[-1] - d_recent.iloc[0]).days, 1)
        slope_recent = (float(s_recent.iloc[-1]) - float(s_recent.iloc[0])) / days_recent
    else:
        # fallback: use whole-period average slope
        days_all = max((dates.iloc[-1] - dates.iloc[0]).days, 1)
        slope_recent = overall_change / days_all

    # 3) Decide pattern
    if overall_change >= change_thresh and slope_recent >= 0:
        return "Rising"

    if overall_change <= -change_thresh and slope_recent <= 0:
        return "Falling"

    if overall_change >= change_thresh and slope_recent < 0:
        # water rose significantly but is now dropping
        return "Rising then Falling"

    if overall_change <= -change_thresh and slope_recent > 0:
        # water fell significantly but is now recovering
        return "Falling then Rising"

    return "Variable"


def compute_trend_for_loc_asof(
    df_all: pd.DataFrame, loc: str, as_of: date, window: int = 7
) -> str:
    mask = (df_all["Location"] == loc) & (df_all["Date"] <= as_of)
    hist = df_all.loc[mask].sort_values("Date")
    if hist.empty:
        return "No Data"
    start_date = as_of - timedelta(days=window - 1)
    hist = hist[hist["Date"] >= start_date]
    return _trend_label_from_slice(hist["Water_Level_ft"], hist["Date"])


def upsert_reading(df: pd.DataFrame, d: date, loc: str, wl: float) -> pd.DataFrame:
    loc_norm = str(loc).strip()
    if loc_norm not in df["Location"].unique():
        st.error("Location not found in static data. Add one base row first.")
        st.stop()
    static_row = df[df["Location"] == loc_norm].iloc[0].to_dict()
    new_row = {k: static_row.get(k, None) for k in df.columns}
    new_row["Date"] = d
    new_row["Water_Level_ft"] = wl
    m = (df["Location"] == loc_norm) & (df["Date"] == d)
    if m.any():
        df.loc[m, "Water_Level_ft"] = wl
    else:
        df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    return df.sort_values(["Date", "Location"]).reset_index(drop=True)


def save_df(df: pd.DataFrame):
    out = df.copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.strftime("%Y-%m-%d")
    out.to_csv(CSV_PATH, index=False)
    st.cache_data.clear()


def generate_pdf_report(df_view: pd.DataFrame, df_all: pd.DataFrame) -> bytes:
    """
    Generate a comprehensive PDF report from the current view.
    
    Args:
        df_view: Filtered DataFrame to include in report
        df_all: Full DataFrame for context
    
    Returns:
        bytes: PDF file as bytes
    """
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=0.5*inch, bottomMargin=0.5*inch)
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1f77b4'),
        spaceAfter=30,
        alignment=TA_CENTER
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=12,
        spaceBefore=12
    )
    
    # Title Page
    story.append(Spacer(1, 2*inch))
    story.append(Paragraph("💧 Water Levels & Status Dashboard", title_style))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("Report of Small Dams", styles['Heading2']))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph(f"Generated on: {date.today().strftime('%B %d, %Y')}", styles['Normal']))
    story.append(PageBreak())
    
    # Executive Summary
    story.append(Paragraph("Executive Summary", heading_style))
    
    if not df_view.empty:
        total_dams = df_view["Location"].nunique()
        total_records = len(df_view)
        
        # Get latest date
        latest_date = df_view["Date"].max() if not df_view["Date"].isna().all() else "N/A"
        
        summary_text = f"""
        <b>Report Date:</b> {date.today().strftime('%B %d, %Y')}<br/>
        <b>Data Date Range:</b> {latest_date}<br/>
        <b>Total Dams in Report:</b> {total_dams}<br/>
        <b>Total Records:</b> {total_records}<br/>
        """
        story.append(Paragraph(summary_text, styles['Normal']))
        story.append(Spacer(1, 0.3*inch))
        
        # Status Distribution
        if "Status" in df_view.columns:
            story.append(Paragraph("Status Distribution", heading_style))
            status_counts = df_view["Status"].value_counts()
            
            status_data = [["Status", "Count", "Percentage"]]
            for status, count in status_counts.items():
                pct = (count / total_records) * 100
                status_data.append([str(status), str(count), f"{pct:.1f}%"])
            
            status_table = Table(status_data, colWidths=[3*inch, 1.5*inch, 1.5*inch])
            status_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f77b4')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey])
            ]))
            story.append(status_table)
            story.append(Spacer(1, 0.3*inch))
        
        # Alert Summary
        if "Status" in df_view.columns:
            alert_df = df_view[df_view["Status"].isin(ALERT_STATUSES)]
            below_dead_df = df_view[df_view["Status"] == "Below Dead Level"]
            
            if not alert_df.empty or not below_dead_df.empty:
                story.append(Paragraph("Alert Summary", heading_style))
                alert_text = f"""
                <b>Dams in Spill Alert Status:</b> {alert_df['Location'].nunique() if not alert_df.empty else 0}<br/>
                <b>Dams Below Dead Level:</b> {below_dead_df['Location'].nunique() if not below_dead_df.empty else 0}<br/>
                """
                story.append(Paragraph(alert_text, styles['Normal']))
                story.append(Spacer(1, 0.3*inch))
        
        # Key Metrics
        story.append(Paragraph("Key Metrics", heading_style))
        if "Water_Level_ft" in df_view.columns and not df_view["Water_Level_ft"].isna().all():
            wl_stats = df_view["Water_Level_ft"].describe()
            metrics_text = f"""
            <b>Water Level Statistics (ft):</b><br/>
            Mean: {wl_stats.get('mean', 0):.2f}<br/>
            Minimum: {wl_stats.get('min', 0):.2f}<br/>
            Maximum: {wl_stats.get('max', 0):.2f}<br/>
            Standard Deviation: {wl_stats.get('std', 0):.2f}<br/>
            """
            story.append(Paragraph(metrics_text, styles['Normal']))
            story.append(Spacer(1, 0.3*inch))
        
        # Data Table
        story.append(Paragraph("Detailed Data", heading_style))
        
        # Prepare table data
        display_cols = ["Date", "Location", "Water_Level_ft", "DSL (ft)", "NPL (ft)", "Status"]
        available_cols = [col for col in display_cols if col in df_view.columns]
        
        if available_cols:
            table_df = df_view[available_cols].copy()
            
            # Format numeric columns
            for col in ["Water_Level_ft", "DSL (ft)", "NPL (ft)"]:
                if col in table_df.columns:
                    table_df[col] = table_df[col].apply(
                        lambda v: f"{v:.2f}" if pd.notna(v) else "N/A"
                    )
            
            # Format date
            if "Date" in table_df.columns:
                table_df["Date"] = table_df["Date"].apply(
                    lambda v: str(v) if pd.notna(v) else "N/A"
                )
            
            # Limit rows for PDF (to avoid huge files)
            max_rows = 100
            if len(table_df) > max_rows:
                table_df = table_df.head(max_rows)
                story.append(Paragraph(f"<i>Showing first {max_rows} of {len(df_view)} records</i>", styles['Normal']))
                story.append(Spacer(1, 0.2*inch))
            
            # Create table
            table_data = [available_cols]  # Header
            for _, row in table_df.iterrows():
                table_data.append([str(row[col]) if pd.notna(row[col]) else "N/A" for col in available_cols])
            
            # Calculate column widths
            num_cols = len(available_cols)
            col_width = 6*inch / num_cols if num_cols > 0 else 1*inch
            
            data_table = Table(table_data, colWidths=[col_width] * num_cols, repeatRows=1)
            data_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f77b4')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ]))
            story.append(data_table)
    else:
        story.append(Paragraph("No data available for the selected filters.", styles['Normal']))
    
    # Footer
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph(f"<i>Report generated by Dam Water Levels Dashboard - Developer: Junaid Ahmad, PhD</i>", 
                          ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER)))
    
    # Build PDF
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


# ───────────────────────── MAP ─────────────────────────
def _safe_float(x):
    try:
        if x is None or (isinstance(x, float) and math.isnan(x)):
            return None
        return float(x)
    except Exception:
        return None


def make_map(deck_df: pd.DataFrame):
    df_map = deck_df.copy()
    df_map["lat"] = df_map["Latitude"].apply(_safe_float)
    df_map["lon"] = df_map["Longitude"].apply(_safe_float)
    df_map = df_map[df_map["lat"].notnull() & df_map["lon"].notnull()]
    if df_map.empty:
        return None

    def _row_to_record(r):
        wl = _safe_float(r["Water_Level_ft"])
        npl = _safe_float(r["NPL (ft)"])
        dsl = _safe_float(r["DSL (ft)"])
        status = str(r["Status"]) if r["Status"] is not None else "Unknown"
        is_alert = status in ALERT_STATUSES
        label = ("⚠ " if is_alert else "") + (
            str(r["Location"]) if r["Location"] is not None else ""
        )

        # color: alerts forced to BLUE balloon, others use storage color
        if is_alert:
            color = [30, 144, 255]  # blue balloon for Spill Watch / Anytime / Spilling
        else:
            color = STATUS_COLORS.get(status, [120, 120, 120])

        # slightly larger size for alert balloons
        size = 28 if is_alert else 22

        return {
            "LocationLabel": label,
            "Status": status,
            "WL_ft": round(wl, 2) if wl is not None else None,
            "NPL_ft": round(npl, 2) if npl is not None else None,
            "DSL_ft": round(dsl, 2) if dsl is not None else None,
            "Date_str": str(r["Date"]),
            "Latitude": float(r["lat"]),
            "Longitude": float(r["lon"]),
            "color": color,
            "icon": "alert",
            "size": size,
        }

    records = [_row_to_record(r) for _, r in df_map.iterrows()]
    if not records:
        return None

    view_state = pdk.ViewState(
        latitude=sum(rec["Latitude"] for rec in records) / len(records),
        longitude=sum(rec["Longitude"] for rec in records) / len(records),
        zoom=6,
    )

    # Single IconLayer: all dams as balloons, colors by status
    icon_url = (
        "https://raw.githubusercontent.com/visgl/deck.gl-data/master/website/"
        "icon-atlas.png"
    )
    icon_mapping = {
        "alert": {
            "x": 128,
            "y": 0,
            "width": 128,
            "height": 128,
            "anchorY": 128,
            "mask": True,
        }
    }

    layer = pdk.Layer(
        "IconLayer",
        data=records,
        get_icon="icon",
        get_size="size",
        size_scale=2,  # overall scaling (keeps balloons nicely sized)
        get_position="[Longitude, Latitude]",
        get_color="color",
        pickable=True,
        icon_atlas=icon_url,
        icon_mapping=icon_mapping,
    )

    tooltip = {
        "html": "<b>{LocationLabel}</b><br/>Status: {Status}"
        "<br/>WL: {WL_ft} ft<br/>NPL: {NPL_ft} ft<br/>DSL: {DSL_ft} ft"
        "<br/>Date: {Date_str}",
        "style": {"backgroundColor": "white", "color": "black"},
    }

    return pdk.Deck(layers=[layer], initial_view_state=view_state, tooltip=tooltip)


# ──────────────────────── NLP QUERY SECTION ────────────────────────
@st.cache_data(ttl=30)
def get_available_dams(df: pd.DataFrame) -> list:
    """Get list of available dam names for NLP context."""
    return sorted(df["Location"].dropna().unique().tolist())


def compute_status_for_row(wl: float, npl: float, dsl: float) -> str:
    """Wrapper for compute_status_row to match intent_executor signature."""
    return compute_status_row(wl, npl, dsl)


def compute_trend_label(water_levels: pd.Series, dates: pd.Series) -> str:
    """Wrapper for trend label computation."""
    return _trend_label_from_slice(water_levels, dates)


# NLP Query Interface
st.markdown("---")

# Initialize session state for query
if "nlp_query" not in st.session_state:
    st.session_state.nlp_query = ""
if "nlp_result" not in st.session_state:
    st.session_state.nlp_result = None
if "nlp_intent" not in st.session_state:
    st.session_state.nlp_intent = None
if "selected_status_filter" not in st.session_state:
    st.session_state.selected_status_filter = None
if "quick_query" not in st.session_state:
    st.session_state.quick_query = None
if "selected_dam_from_table" not in st.session_state:
    st.session_state.selected_dam_from_table = None

# Load data for NLP context
df_for_nlp = load_data()
available_dams_list = get_available_dams(df_for_nlp)

# Query section with improved design
st.markdown("""
<div style="background: linear-gradient(135deg, #1f77b4 0%, #2c5aa0 100%); padding: 1.5rem; border-radius: 15px; margin-bottom: 1.5rem; box-shadow: 0 4px 15px rgba(0,0,0,0.1);">
    <h2 style="color: white; margin: 0 0 0.3rem 0; font-size: 1.8rem; font-weight: 700;">DamGPT – Smart Query Panel</h2>
    <p style="color: rgba(255,255,255,0.95); margin: 0; font-size: 15px; font-weight: 400;">Intelligent natural language interface for dam monitoring and analytics</p>
</div>
""", unsafe_allow_html=True)

# Query input with proper alignment - using a better approach
st.markdown("""
<style>
    /* Fix button alignment with input field */
    div[data-testid="column"]:last-child {
        display: flex;
        align-items: flex-end;
    }
    div[data-testid="stTextInput"] {
        margin-bottom: 0 !important;
    }
    div[data-testid="column"]:last-child button {
        height: 3.2rem !important;
        margin-top: 0 !important;
        margin-bottom: 0 !important;
    }
    /* Ensure both columns align at bottom */
    div[data-testid="column"] {
        display: flex;
        flex-direction: column;
    }
    div[data-testid="column"]:first-child {
        justify-content: flex-end;
    }
</style>
""", unsafe_allow_html=True)

# Quick query suggestions
quick_queries = [
    "Show map of all dams",
    "Which dams are spilling?",
    "Show dams below dead level",
    "Show all dams with high storage",
    "Show latest water levels"
]

st.markdown("""
<div style="margin-bottom: 1rem;">
    <h3 style="color: #ffd700; font-size: 1.2rem; font-weight: 600; margin: 0; display: flex; align-items: center; gap: 0.5rem;">
        <span style="font-size: 1.4rem;">💡</span> Quick Queries:
    </h3>
</div>
""", unsafe_allow_html=True)
quick_cols = st.columns(len(quick_queries))
for idx, query in enumerate(quick_queries):
    with quick_cols[idx]:
        if st.button(f"🔹 {query}", key=f"quick_{idx}", use_container_width=True):
            st.session_state.quick_query = query
            st.session_state.nlp_query = query

# Query input with perfect alignment - increased width
col1, col2, col3 = st.columns([5.5, 0.7, 0.7], gap="small")
with col1:
    # Add custom styling wrapper for larger input
    st.markdown("""
    <style>
        /* Target the NLP input field specifically - increased height */
        div[data-baseweb="input"]:has(input[aria-label*="nlp_input"]),
        div[data-baseweb="input"] input[aria-label*="nlp_input"],
        input[data-testid*="nlp_input"],
        div:has(> input[key="nlp_input"]) input,
        .stTextInput:has(input[key="nlp_input"]) input,
        .stTextInput:has(input[key="nlp_input"]) > div > div > input {
            min-height: 90px !important;
            height: 90px !important;
            font-size: 20px !important;
            padding: 24px 32px !important;
            line-height: 1.6 !important;
            background-color: #f5f5f5 !important;
            border-radius: 25px !important;
        }
        
        /* Ensure the input container takes full width */
        div[data-testid="stTextInput"] {
            width: 100% !important;
        }
        
        /* Make the input container itself taller */
        .stTextInput:has(input[key="nlp_input"]) {
            min-height: 90px !important;
        }
    </style>
    """, unsafe_allow_html=True)
    
    user_query = st.text_input(
        label="",
        value=st.session_state.quick_query if st.session_state.quick_query else st.session_state.nlp_query,
        key="nlp_input",
        placeholder="💬 Ask about dams, water level, alerts, or trends… (e.g., 'Show map of all dams', 'Which dams are spilling?')",
        label_visibility="collapsed"
    )
    if st.session_state.quick_query:
        st.session_state.quick_query = None  # Reset after use
with col2:
    query_button = st.button("📤 Send", use_container_width=True, type="primary")
with col3:
    if st.button("🔄 Refresh", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# Process query on button click
if query_button:
    if user_query.strip():
        st.session_state.nlp_query = user_query
        
        with st.spinner("Processing your query..."):
            try:
                # Parse intent
                intent = parse_intent_from_prompt(user_query, available_dams_list)
                st.session_state.nlp_intent = intent
                
                # Execute intent
                df_with_status = with_status(df_for_nlp)
                result_type, result_data = execute_intent(
                    intent,
                    df_with_status,
                    make_map,
                    compute_status_for_row,
                    compute_trend_label
                )
                st.session_state.nlp_result = (result_type, result_data)
                
            except Exception as e:
                st.session_state.nlp_result = ("error", str(e))
                st.error(f"Error processing query: {e}")
    else:
        st.warning("Please enter a query.")

# Display results
if st.session_state.nlp_result:
    st.markdown("---")
    result_type, result_data = st.session_state.nlp_result
    
    if result_type == "error":
        st.markdown(f"""
        <div style="background-color: #ffebee; border-left: 4px solid #f44336; padding: 1rem; border-radius: 5px; margin: 1rem 0;">
            <strong style="color: #c62828;">❌ Error:</strong> <span style="color: #424242;">{result_data}</span>
        </div>
        """, unsafe_allow_html=True)
    
    elif result_type == "dataframe":
        if result_data.empty:
            st.info("ℹ️ No data matches your query. Try adjusting your filters.")
        else:
            st.markdown("""
            <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 1rem; border-radius: 10px; margin: 1rem 0;">
                <h3 style="color: white; margin: 0;">📊 Query Results</h3>
            </div>
            """, unsafe_allow_html=True)
            # Format numeric columns for display
            display_df = result_data.copy()
            numeric_cols = ["Water_Level_ft", "DSL (ft)", "NPL (ft)", "HFL (ft)"]
            for col in numeric_cols:
                if col in display_df.columns:
                    display_df[col] = display_df[col].apply(
                        lambda v: f"{v:.2f}" if pd.notna(v) else ""
                    )
            
            # Apply styling if Status column exists
            if "Status" in display_df.columns:
                try:
                    styled = display_df.style.map(
                        lambda val: f"background-color: {STATUS_BG.get(val, '#F5F5F5')}; color: #000000; font-weight: 600;" if val in STATUS_BG else "",
                        subset=["Status"]
                    )
                    st.dataframe(styled, use_container_width=True, height=400)
                except:
                    st.dataframe(display_df, use_container_width=True, height=400)
            else:
                st.dataframe(display_df, use_container_width=True, height=400)
    
    elif result_type == "chart":
        st.markdown("""
        <div style="background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); padding: 1rem; border-radius: 10px; margin: 1rem 0;">
            <h3 style="color: white; margin: 0;">📈 Water Level Trend Chart</h3>
        </div>
        """, unsafe_allow_html=True)
        fig, trend_label = result_data
        st.plotly_chart(fig, use_container_width=True)
        if trend_label:
            ARROWS = {
                "Rising": "▲ Rising",
                "Falling": "▼ Falling",
                "Stable": "▬ Stable",
                "Rising then Falling": "▲▼ Rise then Fall",
                "Falling then Rising": "▼▲ Fall then Rise",
                "Variable": "≈ Variable",
                "No Data": "—",
            }
            st.markdown(f"""
            <div style="background-color: #e3f2fd; padding: 0.75rem; border-radius: 8px; margin-top: 0.5rem;">
                <strong>📊 Trend Analysis:</strong> {ARROWS.get(trend_label, trend_label)}
            </div>
            """, unsafe_allow_html=True)
    
    elif result_type == "map":
        st.markdown("""
        <div style="background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%); padding: 1rem; border-radius: 10px; margin: 1rem 0;">
            <h3 style="color: white; margin: 0;">🗺️ Dams Location Map</h3>
        </div>
        """, unsafe_allow_html=True)
        if result_data is not None:
            try:
                st.pydeck_chart(result_data)
                st.markdown("""
                <div style="background-color: #f5f5f5; padding: 1rem; border-radius: 8px; margin-top: 1rem;">
                    <strong>Legend:</strong><br>
                    🟡 Below Dead Level &nbsp;&nbsp;&nbsp; 
                    🟥 Low Storage &nbsp;&nbsp;&nbsp; 
                    🟧 Medium Storage &nbsp;&nbsp;&nbsp; 
                    🟩 High Storage &nbsp;&nbsp;&nbsp; 
                    🔵 Blue Balloon: Spill Watch / Anytime / Spilling
                </div>
                """, unsafe_allow_html=True)
            except Exception as e:
                st.error(f"❌ Map rendering failed: {e}")
        else:
            st.info("ℹ️ No valid coordinates available to display the map.")
    
    elif result_type == "text":
        st.markdown("""
        <div style="background: linear-gradient(135deg, #fa709a 0%, #fee140 100%); padding: 1rem; border-radius: 10px; margin: 1rem 0;">
            <h3 style="color: white; margin: 0;">📋 Summary</h3>
        </div>
        """, unsafe_allow_html=True)
        st.markdown(f"""
        <div style="background-color: #fafafa; padding: 1.5rem; border-radius: 8px; margin: 1rem 0; border-left: 4px solid #4caf50;">
            {result_data}
        </div>
        """, unsafe_allow_html=True)
    
    elif result_type == "dict":
        st.markdown("""
        <div style="background: linear-gradient(135deg, #30cfd0 0%, #330867 100%); padding: 1rem; border-radius: 10px; margin: 1rem 0;">
            <h3 style="color: white; margin: 0;">🏗️ Dam Details</h3>
        </div>
        """, unsafe_allow_html=True)
        st.json(result_data)
    
    # Debug: Show parsed intent (collapsible)
    with st.expander("🔧 Debug: Parsed Intent"):
        st.json(st.session_state.nlp_intent)

st.markdown("---")

# ────────────────────── SIDEBAR ──────────────────────
with st.sidebar:
    st.header("➕ Add / Update Daily Reading")
    df_all = load_data()
    sel_loc = st.selectbox(
        "Dam",  # label for users
        sorted(df_all["Location"].dropna().unique())
    )
    sel_date = st.date_input("Date", value=date.today())
    wl = st.number_input("Water Level (ft)", step=0.1, format="%.2f")
    if st.button("Save Reading", use_container_width=True):
        df_new = upsert_reading(df_all, sel_date, sel_loc, wl)
        save_df(df_new)
        st.success(f"Saved {sel_loc} @ {sel_date} = {wl:.2f} ft")
    
    st.markdown("---")
    st.header("⚙️ Quick Actions")
    
    # Export data button - will be available after data loads
    st.caption("💡 Export functionality available in main dashboard")
    
    # Clear filters button
    if st.button("🗑️ Clear All Filters", use_container_width=True):
        st.session_state.selected_status_filter = None
        st.rerun()
    
    st.markdown("---")
    st.header("ℹ️ About")
    st.caption("**Dam Water Levels Dashboard**\n\nMonitor and analyze water levels of small dams with intelligent querying and real-time updates.")

# ───────────────────── MAIN DASHBOARD ─────────────────────
df = with_status(load_data())

# Interactive Filters Section
st.markdown("### 🔍 Interactive Filters")

# Status filter chips - using two rows for better spacing
st.markdown("**Filter by Status:**")
status_options = ["All", "Below Dead Level", "Low Storage", "Medium Storage", "High Storage", "Spill Watch", "Spill Anytime", "Spilling"]
selected_status = st.session_state.selected_status_filter

# First row: All, Below Dead Level, Low Storage, Medium Storage
status_row1 = st.columns(4)
for idx, status in enumerate(status_options[:4]):
    with status_row1[idx]:
        is_active = (selected_status == status) or (selected_status is None and status == "All")
        button_type = "primary" if is_active else "secondary"
        if st.button(status, key=f"status_{idx}", use_container_width=True, type=button_type):
            if status == "All":
                st.session_state.selected_status_filter = None
            else:
                st.session_state.selected_status_filter = status
            st.rerun()

# Second row: High Storage, Spill Watch, Spill Anytime, Spilling
status_row2 = st.columns(4)
for idx, status in enumerate(status_options[4:]):
    with status_row2[idx]:
        is_active = (selected_status == status)
        button_type = "primary" if is_active else "secondary"
        if st.button(status, key=f"status_{idx+4}", use_container_width=True, type=button_type):
            st.session_state.selected_status_filter = status
            st.rerun()

# Main filters - better layout with two rows
st.markdown("**Main Filters:**")
f1, f2 = st.columns(2)
with f1:
    if df.empty or df["Date"].isna().all():
        default_day = date.today()
    else:
        _dates = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
        default_day = (
            _dates.dropna().max().date() if not _dates.dropna().empty else date.today()
        )
    show_date = st.date_input("📅 Show date", value=default_day)

with f2:
    filt_locs = st.multiselect(
        "🏗️ Filter dams", sorted(df["Location"].dropna().unique())
    )

f3, f4 = st.columns(2)
with f3:
    only_latest = st.checkbox("⚡ Quick: only latest date for each dam", value=False)
with f4:
    # Search functionality
    search_term = st.text_input("🔎 Search dam", placeholder="Type to search...", key="dam_search")

view = df.copy()
if only_latest and not view.empty:
    idx = view.groupby("Location")["Date"].transform("max") == view["Date"]
    view = view[idx]
else:
    view = view[view["Date"] == show_date]
if filt_locs:
    view = view[view["Location"].isin(filt_locs)]
if search_term:
    view = view[view["Location"].str.contains(search_term, case=False, na=False)]
if st.session_state.selected_status_filter:
    view = view[view["Status"] == st.session_state.selected_status_filter]

# Add fraction-full for KPIs
view = view.copy()
view["Frac_Full"] = (
    view.apply(
        lambda r: _pct_full_row(
            r["Water_Level_ft"], r["NPL (ft)"], r["DSL (ft)"]
        ),
        axis=1,
    ).astype("Float64")
)
view["Frac_Full_Clip"] = view["Frac_Full"].clip(lower=0, upper=1)

# Add Trend per row (last ≤7 days up to row Date)
def _trend_row(r):
    return compute_trend_for_loc_asof(df, r["Location"], r["Date"], window=7)


view["Trend"] = view.apply(_trend_row, axis=1)
ARROWS = {
    "Rising": "▲ Rising",
    "Falling": "▼ Falling",
    "Stable": "▬ Stable",
    "Rising then Falling": "▲▼ Rise then Fall",
    "Falling then Rising": "▼▲ Fall then Rise",
    "Variable": "≈ Variable",
    "No Data": "—",
}

view["TrendDisp"] = view["Trend"].map(ARROWS).fillna("—")

# ───────── KPIs IN TABS (with smaller dam names) ─────────
st.markdown("### 🔍 Overview & Spill Alerts")
tab_overview, tab_spill = st.tabs(
    ["📊 Storage Overview", "⚠️ Spill Alerts"]
)

if not view.empty:
    # Common values
    max_val = view["Frac_Full_Clip"].max()
    min_val = view["Frac_Full_Clip"].min()
    max_names = ", ".join(
        sorted(view.loc[view["Frac_Full_Clip"] == max_val, "Location"].unique())
    )
    min_names = ", ".join(
        sorted(view.loc[view["Frac_Full_Clip"] == min_val, "Location"].unique())
    )

    alert_df = view[view["Status"].isin(ALERT_STATUSES)]
    below_dead_df = view[view["Status"] == "Below Dead Level"]
    below_dead_names = ", ".join(sorted(below_dead_df["Location"].unique()))

    with tab_overview:
        # 4 KPIs across the top: Dams shown, Max Storage, Lowest Storage, Below DSL
        c1, c2, c3, c4 = st.columns([1, 2, 2, 2])

        with c1:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            st.metric("Dams shown", view["Location"].nunique())
            st.markdown('</div>', unsafe_allow_html=True)

        with c2:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            st.markdown(
                "<span style='font-weight:600; color:#1f4e79;'>Dam(s) with Max Storage</span>",
                unsafe_allow_html=True,
            )
            if max_names:
                st.markdown(
                    f"<small style='color:#1f4e79;'>{max_names}</small>",
                    unsafe_allow_html=True,
                )
                # Make clickable to filter
                if st.button("🔍 View", key="view_max", use_container_width=True):
                    st.session_state.selected_status_filter = None
                    st.session_state.quick_query = f"Show details of {max_names.split(',')[0]}"
                    st.rerun()
            else:
                st.markdown("—")
            st.markdown('</div>', unsafe_allow_html=True)

        with c3:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            st.markdown(
                "<span style='font-weight:600; color:#7f0000;'>Dam(s) with Lowest Storage</span>",
                unsafe_allow_html=True,
            )
            if min_names:
                st.markdown(
                    f"<small style='color:#7f0000;'>{min_names}</small>",
                    unsafe_allow_html=True,
                )
                if st.button("🔍 View", key="view_min", use_container_width=True):
                    st.session_state.selected_status_filter = None
                    st.session_state.quick_query = f"Show details of {min_names.split(',')[0]}"
                    st.rerun()
            else:
                st.markdown("—")
            st.markdown('</div>', unsafe_allow_html=True)

        with c4:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            st.markdown(
                "<span style='font-weight:600; color:#8b0000;'>Dam(s) Below Dead Level</span>",
                unsafe_allow_html=True,
            )
            if below_dead_names:
                st.markdown(
                    f"<small style='color:#8b0000;'>{below_dead_names}</small>",
                    unsafe_allow_html=True,
                )
                st.metric("Number of Dams Below DSL", int(below_dead_df["Location"].nunique()))
                if st.button("🔍 View All", key="view_below", use_container_width=True):
                    st.session_state.selected_status_filter = "Below Dead Level"
                    st.rerun()
            else:
                st.markdown("<small>None</small>", unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)

    with tab_spill:
        c1, c2 = st.columns([1, 3])
        with c1:
            st.metric(
                "Spill Watch / Anytime / Spilling",
                int(alert_df["Location"].nunique()),
            )
        with c2:
            if alert_df.empty:
                st.success("No dams currently in Spill Watch / Spill Anytime / Spilling.")
            else:
                alert_names = ", ".join(sorted(alert_df["Location"].unique()))
                st.markdown(
                    f"<small style='color:#b00020; font-weight:600;'>⚠ {alert_names}</small>",
                    unsafe_allow_html=True,
                )
else:
    with tab_overview:
        st.info("No data to show.")
    with tab_spill:
        st.info("No data to show.")

# Short explanation of alert statuses
st.caption(
    "⚠ **Spill Watch**: water level within about 2 ft below NPL (crest level); "
    "**Spill Anytime**: water level is at NPL and can start spilling at any moment; "
    "**Spilling**: water level is above NPL and water is overtopping the crest."
)

# ───────── Data Table (Status color-coded) + Trend ─────────
table_col1, table_col2, table_col3 = st.columns([3, 1, 1])
with table_col1:
    st.markdown("### 📋 Data")
with table_col2:
    # Export CSV button for current view
    if not view.empty:
        csv = view.to_csv(index=False)
        st.download_button(
            label="📥 Export CSV",
            data=csv,
            file_name=f"dam_data_{date.today()}.csv",
            mime="text/csv",
            use_container_width=True
        )
with table_col3:
    # Export PDF report button
    if not view.empty:
        pdf_bytes = generate_pdf_report(view, df)
        st.download_button(
            label="📄 Download PDF Report",
            data=pdf_bytes,
            file_name=f"dam_report_{date.today()}.pdf",
            mime="application/pdf",
            use_container_width=True
        )

st.caption(
    "🔎 **Trend** (in the table) is based on the **last 7 days** of water levels for each dam."
)

cols_show = [
    "Date",
    "Location",
    "Water_Level_ft",
    "DSL (ft)",
    "NPL (ft)",
    "Status",
    "TrendDisp",
]

df_display = (
    view[cols_show]
    .rename(columns={
        "Location": "Dam",
        "TrendDisp": "Trend"
    })
    .sort_values(["Dam"])
    .reset_index(drop=True)
)

# Format key numeric columns to 2 decimals as strings (for display only)
for col in ["Water_Level_ft", "DSL (ft)", "NPL (ft)"]:
    if col in df_display.columns:
        df_display[col] = df_display[col].apply(
            lambda v: f"{v:.2f}" if pd.notna(v) else ""
        )


def _style_status(val):
    bg = STATUS_BG.get(val, "#F5F5F5")
    # always dark text on light backgrounds for readability
    return f"background-color: {bg}; color: #000000; font-weight: 600;"


def _style_trend(val):
    if isinstance(val, str) and "▲" in val:
        color = "#006400"  # dark green
    elif isinstance(val, str) and "▼" in val:
        color = "#b00020"  # dark red
    else:
        color = "#555555"
    return f"color: {color}; font-weight: 600;"


# Add interactive selection
if not df_display.empty:
    # Add row selection capability
    st.markdown("**💡 Tip:** Click on a dam name in the table to view its details")
    
    # Create a selectbox from table data for interaction
    dam_options = ["Select a dam to view details..."] + sorted(df_display["Dam"].unique().tolist())
    selected_dam = st.selectbox(
        "Or select from dropdown:",
        dam_options,
        key="table_dam_selector"
    )
    
    if selected_dam and selected_dam != "Select a dam to view details...":
        st.session_state.selected_dam_from_table = selected_dam
        st.session_state.quick_query = f"Show details of {selected_dam}"
        st.rerun()

try:
    styled = (
        df_display.style.map(_style_status, subset=["Status"]).map(
            _style_trend, subset=["Trend"]
        )
    )
    st.dataframe(styled, use_container_width=True, height=400)
except Exception:
    st.dataframe(df_display, use_container_width=True, height=400)

# ───── Trend Chart with Custom Date Range ─────
trend_tab1, trend_tab2 = st.tabs(["📈 Single Dam Trend", "📊 Compare Multiple Dams"])

with trend_tab1:
    if not df.empty:
        eligible = (
            sorted(view["Location"].unique())
            if not view.empty
            else sorted(df["Location"].unique())
        )
        
        # Pre-select dam if selected from table
        default_dam_idx = 0
        if st.session_state.selected_dam_from_table and st.session_state.selected_dam_from_table in eligible:
            default_dam_idx = eligible.index(st.session_state.selected_dam_from_table)
            st.session_state.selected_dam_from_table = None  # Reset after use
        
        col_trend1, col_trend2 = st.columns([2, 1])
        with col_trend1:
            dam_for_trend = st.selectbox("Select a dam for trend", eligible, index=default_dam_idx)
        with col_trend2:
            # Quick date range presets
            date_preset = st.selectbox("Quick Range", ["Last 7 days", "Last 14 days", "Last 30 days", "Last 90 days", "Custom"])

        dam_df = df[df["Location"] == dam_for_trend].dropna(subset=["Date"])
        if dam_df.empty:
            st.info("No readings available for the selected dam.")
        else:
            dam_min_date = dam_df["Date"].min()
            dam_max_date = dam_df["Date"].max()
            
            # Apply preset if selected
            if date_preset == "Last 7 days":
                default_start = max(dam_min_date, dam_max_date - timedelta(days=6))
            elif date_preset == "Last 14 days":
                default_start = max(dam_min_date, dam_max_date - timedelta(days=13))
            elif date_preset == "Last 30 days":
                default_start = max(dam_min_date, dam_max_date - timedelta(days=29))
            elif date_preset == "Last 90 days":
                default_start = max(dam_min_date, dam_max_date - timedelta(days=89))
            else:
                default_start = max(dam_min_date, dam_max_date - timedelta(days=6))

            if date_preset == "Custom":
                date_range = st.date_input(
                    "Select date range",
                    value=(default_start, dam_max_date),
                    min_value=dam_min_date,
                    max_value=dam_max_date,
                )
            else:
                date_range = (default_start, dam_max_date)

            # date_input for ranges returns a tuple (start, end)
            if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
                start_date, end_date = date_range
            else:
                # fallback if single date is returned
                start_date = dam_min_date
                end_date = dam_max_date

            if start_date > end_date:
                st.error("Start date must be on or before end date.")
            else:
                win = dam_df[
                    (dam_df["Date"] >= start_date) & (dam_df["Date"] <= end_date)
                ].sort_values("Date")

                if win.empty:
                    st.info("No readings available in the selected date range.")
                else:
                    trend_now = _trend_label_from_slice(
                        win["Water_Level_ft"], win["Date"]
                    )

                    # Get representative NPL & DSL for this dam (assumed static per location)
                    npl_series = dam_df["NPL (ft)"].dropna()
                    dsl_series = dam_df["DSL (ft)"].dropna()
                    npl_val = npl_series.iloc[-1] if not npl_series.empty else None
                    dsl_val = dsl_series.iloc[-1] if not dsl_series.empty else None

                    fig = px.line(
                        win,
                        x="Date",
                        y="Water_Level_ft",
                        markers=True,
                        title=f"{dam_for_trend} • {start_date} to {end_date}",
                        hover_data=["Water_Level_ft", "Status"],
                    )
                    
                    # Enhance chart interactivity
                    fig.update_traces(
                        hovertemplate="<b>Date:</b> %{x}<br>" +
                                      "<b>Water Level:</b> %{y:.2f} ft<extra></extra>",
                        line=dict(width=3),
                        marker=dict(size=8)
                    )
                    
                    fig.update_layout(
                        hovermode='x unified',
                        xaxis=dict(
                            showgrid=True,
                            gridwidth=1,
                            gridcolor='lightgray'
                        ),
                        yaxis=dict(
                            showgrid=True,
                            gridwidth=1,
                            gridcolor='lightgray'
                        ),
                        plot_bgcolor='rgba(0,0,0,0)',
                        paper_bgcolor='rgba(0,0,0,0)',
                    )

                    # Add horizontal lines for NPL and DSL
                    if npl_val is not None:
                        fig.add_hline(
                            y=npl_val,
                            line_dash="dash",
                            line_color="green",
                            annotation_text="NPL",
                            annotation_position="top left",
                        )
                    if dsl_val is not None:
                        fig.add_hline(
                            y=dsl_val,
                            line_dash="dot",
                            line_color="red",
                            annotation_text="DSL",
                            annotation_position="bottom left",
                        )

                    st.plotly_chart(fig, use_container_width=True)
                    st.caption(f"Trend over selected range: {ARROWS.get(trend_now, trend_now)}")
    else:
        st.info("No data available for trend analysis.")

with trend_tab2:
    st.markdown("**Compare water levels of multiple dams**")
    if not df.empty:
        eligible_comparison = sorted(df["Location"].dropna().unique())
        comparison_dams = st.multiselect(
            "Select dams to compare (up to 5)",
            eligible_comparison,
            max_selections=5
        )
        
        if comparison_dams:
            col_comp1, col_comp2 = st.columns([2, 1])
            with col_comp2:
                comp_date_preset = st.selectbox("Date Range", ["Last 7 days", "Last 14 days", "Last 30 days", "Last 90 days", "All"], key="comp_preset")
            
            # Get date range
            all_dates = df[df["Location"].isin(comparison_dams)]["Date"].dropna()
            if not all_dates.empty:
                max_date = all_dates.max()
                if comp_date_preset == "Last 7 days":
                    min_date = max_date - timedelta(days=6)
                elif comp_date_preset == "Last 14 days":
                    min_date = max_date - timedelta(days=13)
                elif comp_date_preset == "Last 30 days":
                    min_date = max_date - timedelta(days=29)
                elif comp_date_preset == "Last 90 days":
                    min_date = max_date - timedelta(days=89)
                else:
                    min_date = all_dates.min()
                
                comp_df = df[
                    (df["Location"].isin(comparison_dams)) &
                    (df["Date"] >= min_date) &
                    (df["Date"] <= max_date)
                ].sort_values(["Location", "Date"])
                
                if not comp_df.empty:
                    fig_comp = px.line(
                        comp_df,
                        x="Date",
                        y="Water_Level_ft",
                        color="Location",
                        markers=True,
                        title=f"Water Level Comparison: {', '.join(comparison_dams)}",
                        hover_data=["Status"],
                    )
                    
                    # Add NPL/DSL lines for each dam
                    for dam in comparison_dams:
                        dam_data = comp_df[comp_df["Location"] == dam]
                        if not dam_data.empty:
                            npl_val = dam_data["NPL (ft)"].dropna()
                            dsl_val = dam_data["DSL (ft)"].dropna()
                            if not npl_val.empty:
                                fig_comp.add_hline(
                                    y=npl_val.iloc[0],
                                    line_dash="dash",
                                    line_color="green",
                                    annotation_text=f"{dam} NPL",
                                    opacity=0.5
                                )
                            if not dsl_val.empty:
                                fig_comp.add_hline(
                                    y=dsl_val.iloc[0],
                                    line_dash="dot",
                                    line_color="red",
                                    annotation_text=f"{dam} DSL",
                                    opacity=0.5
                                )
                    
                    fig_comp.update_traces(
                        line=dict(width=3),
                        marker=dict(size=6)
                    )
                    
                    fig_comp.update_layout(
                        hovermode='x unified',
                        xaxis=dict(showgrid=True, gridwidth=1, gridcolor='lightgray'),
                        yaxis=dict(showgrid=True, gridwidth=1, gridcolor='lightgray'),
                        plot_bgcolor='rgba(0,0,0,0)',
                        paper_bgcolor='rgba(0,0,0,0)',
                        legend=dict(
                            orientation="h",
                            yanchor="bottom",
                            y=1.02,
                            xanchor="right",
                            x=1
                        )
                    )
                    
                    st.plotly_chart(fig_comp, use_container_width=True)
                else:
                    st.info("No data available for the selected date range.")
            else:
                st.info("No date data available for selected dams.")
        else:
            st.info("Select at least one dam to compare.")
    else:
        st.info("No data available for comparison.")

# Map
map_col1, map_col2 = st.columns([3, 1])
with map_col1:
    st.markdown("### 🗺️ Dams on Map (colored by Status)")
with map_col2:
    map_view_option = st.radio(
        "Map View",
        ["Current Filter", "All Dams"],
        horizontal=True,
        key="map_view"
    )

map_view_df = df if map_view_option == "All Dams" else view
deck = make_map(map_view_df)
if deck is not None:
    try:
        st.pydeck_chart(deck, use_container_width=True)
        # Interactive Legend
        st.markdown("""
        <div style="background: linear-gradient(135deg, #f5f7fa 0%, #ffffff 100%); padding: 1rem; border-radius: 10px; margin-top: 1rem;">
            <strong>🗺️ Map Legend:</strong><br>
            🟡 <strong>Below Dead Level</strong> &nbsp;&nbsp;&nbsp; 
            🟥 <strong>Low Storage</strong> &nbsp;&nbsp;&nbsp; 
            🟧 <strong>Medium Storage</strong> &nbsp;&nbsp;&nbsp; 
            🟩 <strong>High Storage</strong> &nbsp;&nbsp;&nbsp; 
            🔵 <strong>Blue Balloon:</strong> Spill Watch / Anytime / Spilling<br>
            <small>💡 Click on markers to see detailed information</small>
        </div>
        """, unsafe_allow_html=True)
    except Exception as e:
        st.error(f"Map rendering failed: {e}")
else:
    st.info("No valid coordinates available to display the map for current filter.")

# Details
st.markdown("### 🏗️ Dam Details")
c1, c2 = st.columns([1, 2])
with c1:
    pick = st.selectbox("Select a dam", sorted(df["Location"].unique()))
with c2:
    details = (
        df[df["Location"] == pick].sort_values("Date").iloc[-1]
        if (df["Location"] == pick).any()
        else None
    )
    if details is not None:
        st.write(
            {
                "Height (ft)": details.get("Height (ft)"),
                "Gross Storage (Aft)": details.get("Gross Storage Capacity (Aft)"),
                "Live Storage (Aft)": details.get("Live storage (Aft)"),
                "C.C.A. (Acres)": details.get("C.C.A. (Acres)"),
                "Capacity of Channel (Cfs)": details.get(
                    "Capacity of Channel (Cfs)"
                ),
                "Length of Canal (ft)": details.get("Length of Canal (ft)"),
                "DSL (ft)": details.get("DSL (ft)"),
                "NPL (ft)": details.get("NPL (ft)"),
                "HFL (ft)": details.get("HFL (ft)"),
                "River / Nullah": details.get("River / Nullah"),
                "Year of Completion": details.get("Year of Completion"),
                "Catchment Area (Sq. Km)": details.get(
                    "Catchment Area (Sq. Km)"
                ),
                "Latitude": details.get("Latitude"),
                "Longitude": details.get("Longitude"),
                "Latest WL (ft)": details.get("Water_Level_ft"),
                "Status": details.get("Status"),
            }
        )
    else:
        st.info("No details available.")

st.caption("Developer: **Junaid Ahmad, PhD**")
