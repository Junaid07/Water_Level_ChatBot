"""
Intent Executor for Dam Monitoring Dashboard
Executes parsed intents and returns results (DataFrames, charts, maps, etc.)
"""
import pandas as pd
import plotly.express as px
import pydeck as pdk
from datetime import date, timedelta
from typing import Dict, Any, Optional, Tuple
import math


def execute_intent(
    intent: Dict[str, Any],
    df: pd.DataFrame,
    make_map_func,
    compute_status_func,
    trend_label_func
) -> Tuple[str, Any]:
    """
    Execute parsed intent and return result.
    
    Args:
        intent: Parsed intent dictionary
        df: Full DataFrame with dam data
        make_map_func: Function to create map visualization
        compute_status_func: Function to compute status for a row
        trend_label_func: Function to compute trend label
    
    Returns:
        Tuple of (result_type, result_data)
        result_type: "dataframe" | "chart" | "map" | "text" | "dict"
        result_data: The actual result
    """
    action = intent.get("action", "filter")
    
    # Apply filters to DataFrame
    filtered_df = _apply_filters(df, intent, compute_status_func)
    
    if action == "filter":
        return ("dataframe", filtered_df)
    
    elif action == "summary":
        return _execute_summary(filtered_df)
    
    elif action == "trend":
        return _execute_trend(intent, df, filtered_df, trend_label_func)
    
    elif action == "map":
        # If no filters applied, show all dams on map
        if filtered_df.empty and not intent.get("dam") and not intent.get("status"):
            # Use full dataframe for map if no specific filters
            map_df = df.copy()
            if "Status" not in map_df.columns:
                map_df["Status"] = map_df.apply(
                    lambda r: compute_status_func(
                        r.get("Water_Level_ft"),
                        r.get("NPL (ft)"),
                        r.get("DSL (ft)")
                    ),
                    axis=1
                )
            # Get latest record for each dam
            latest_map_df = map_df.sort_values(["Location", "Date"]).groupby("Location").last().reset_index()
            return ("map", make_map_func(latest_map_df) if not latest_map_df.empty else None)
        return ("map", make_map_func(filtered_df) if not filtered_df.empty else None)
    
    elif action == "value":
        return _execute_value(intent, filtered_df)
    
    elif action == "detail":
        return _execute_detail(intent, filtered_df)
    
    else:
        return ("dataframe", filtered_df)


def _apply_filters(
    df: pd.DataFrame,
    intent: Dict[str, Any],
    compute_status_func
) -> pd.DataFrame:
    """Apply filters based on intent."""
    result = df.copy()
    
    # Add status column if not present
    if "Status" not in result.columns:
        result["Status"] = result.apply(
            lambda r: compute_status_func(
                r.get("Water_Level_ft"),
                r.get("NPL (ft)"),
                r.get("DSL (ft)")
            ),
            axis=1
        )
    
    # Filter by dam name
    dam = intent.get("dam")
    if dam:
        # Try exact match first, then partial match
        exact_match = result[result["Location"].str.lower() == dam.lower()]
        if not exact_match.empty:
            result = exact_match
        else:
            result = result[result["Location"].str.contains(dam, case=False, na=False)]
    
    # Filter by status
    status = intent.get("status")
    if status:
        result = result[result["Status"] == status]
    
    # Filter by date
    filter_date = intent.get("date")
    if filter_date:
        try:
            if isinstance(filter_date, str):
                from datetime import datetime
                filter_date_obj = datetime.strptime(filter_date, "%Y-%m-%d").date()
            else:
                filter_date_obj = filter_date
            
            # Convert Date column to datetime for comparison
            date_series = pd.to_datetime(result["Date"], errors='coerce')
            result = result[date_series.dt.date == filter_date_obj]
        except:
            pass  # If date parsing fails, skip date filter
    
    # Filter by last N days
    days = intent.get("days")
    if days and not result.empty:
        try:
            # Ensure Date column is datetime/date type and drop NaT/NaT values
            date_series = pd.to_datetime(result["Date"], errors='coerce')
            valid_dates = date_series.dropna()
            if not valid_dates.empty:
                max_date = valid_dates.max()
                if pd.notna(max_date):
                    # Convert to date if it's datetime
                    if isinstance(max_date, pd.Timestamp):
                        max_date = max_date.date()
                    min_date = max_date - timedelta(days=days - 1)
                    # Filter using date comparison
                    result = result[date_series >= pd.Timestamp(min_date)]
        except Exception as e:
            pass  # If date filtering fails, skip it
    
    return result.reset_index(drop=True)


def _execute_summary(df: pd.DataFrame) -> Tuple[str, Any]:
    """Execute summary action."""
    if df.empty:
        return ("text", "No data available for summary.")
    
    summary_text = f"**Summary Statistics**\n\n"
    summary_text += f"Total records: {len(df)}\n"
    summary_text += f"Unique dams: {df['Location'].nunique()}\n\n"
    
    # Status counts
    if "Status" in df.columns:
        status_counts = df["Status"].value_counts()
        summary_text += "**Status Distribution:**\n"
        for status, count in status_counts.items():
            summary_text += f"- {status}: {count} records\n"
        summary_text += "\n"
    
    # Numeric statistics
    numeric_cols = ["Water_Level_ft", "NPL (ft)", "DSL (ft)", "HFL (ft)"]
    available_numeric = [col for col in numeric_cols if col in df.columns]
    
    if available_numeric:
        summary_text += "**Numeric Statistics:**\n"
        stats_df = df[available_numeric].describe()
        summary_text += stats_df.to_string()
    
    return ("text", summary_text)


def _execute_trend(
    intent: Dict[str, Any],
    df: pd.DataFrame,
    filtered_df: pd.DataFrame,
    trend_label_func
) -> Tuple[str, Any]:
    """Execute trend action - generate trend chart."""
    dam = intent.get("dam")
    
    if not dam:
        # If no dam specified, try to get from filtered data
        if filtered_df.empty:
            # If still no dam, get the first available dam or show message
            if df.empty:
                return ("text", "No data available for trend analysis.")
            # Get unique dams and use the first one
            unique_dams = df["Location"].dropna().unique()
            if len(unique_dams) > 0:
                dam = unique_dams[0]
            else:
                return ("text", "Please specify a dam name for trend analysis. Available dams: " + ", ".join(sorted(df["Location"].dropna().unique()[:10])))
        else:
            dam = filtered_df["Location"].iloc[0]
    
    # Get all data for this dam - try exact match first
    exact_match = df[df["Location"].str.lower() == dam.lower()]
    if not exact_match.empty:
        dam_df = exact_match.copy()
    else:
        dam_df = df[df["Location"].str.contains(dam, case=False, na=False)].copy()
    
    if dam_df.empty:
        return ("text", f"No data found for dam: {dam}")
    
    # Sort by date
    dam_df = dam_df.sort_values("Date")
    
    # Apply days filter if specified
    days = intent.get("days")
    if days:
        try:
            # Ensure Date column is datetime/date type
            date_series = pd.to_datetime(dam_df["Date"], errors='coerce')
            valid_dates = date_series.dropna()
            if not valid_dates.empty:
                max_date = valid_dates.max()
                if pd.notna(max_date):
                    # Convert to date if it's datetime
                    if isinstance(max_date, pd.Timestamp):
                        max_date = max_date.date()
                    min_date = max_date - timedelta(days=days - 1)
                    # Filter using date comparison
                    dam_df = dam_df[date_series >= pd.Timestamp(min_date)]
        except Exception:
            pass  # If date filtering fails, skip it
    
    if dam_df.empty:
        return ("text", f"No data available for the specified date range.")
    
    # Get NPL and DSL values
    npl_series = dam_df["NPL (ft)"].dropna()
    dsl_series = dam_df["DSL (ft)"].dropna()
    npl_val = npl_series.iloc[-1] if not npl_series.empty else None
    dsl_val = dsl_series.iloc[-1] if not dsl_series.empty else None
    
    # Create chart
    fig = px.line(
        dam_df,
        x="Date",
        y="Water_Level_ft",
        markers=True,
        title=f"Water Level Trend: {dam}",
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
    
    # Compute trend label
    trend_label = trend_label_func(dam_df["Water_Level_ft"], dam_df["Date"])
    
    return ("chart", (fig, trend_label))


def _execute_value(intent: Dict[str, Any], df: pd.DataFrame) -> Tuple[str, Any]:
    """Execute value action - get specific metric value."""
    if df.empty:
        return ("text", "No data available.")
    
    attribute = intent.get("attribute", "Water_Level_ft")
    dam = intent.get("dam")
    
    # Get latest record for each dam (or specific dam)
    if dam:
        exact_match = df[df["Location"].str.lower() == dam.lower()]
        if not exact_match.empty:
            dam_df = exact_match
        else:
            dam_df = df[df["Location"].str.contains(dam, case=False, na=False)]
        if dam_df.empty:
            return ("text", f"No data found for dam: {dam}")
        latest = dam_df.sort_values("Date").iloc[-1]
        value = latest.get(attribute)
        dam_name = latest.get("Location")
        date_val = latest.get("Date")
        
        if pd.isna(value):
            return ("text", f"Attribute '{attribute}' not available for {dam_name}.")
        
        return ("text", f"**{dam_name}** ({date_val}):\n{attribute} = {value}")
    else:
        # Return values for all dams in filtered set
        result_df = df.sort_values(["Location", "Date"]).groupby("Location").last()[[attribute]].reset_index()
        return ("dataframe", result_df)


def _execute_detail(intent: Dict[str, Any], df: pd.DataFrame) -> Tuple[str, Any]:
    """Execute detail action - get full dam details."""
    if df.empty:
        return ("text", "No data available.")
    
    # Filter by dam if specified in intent
    detail_df = df.copy()
    dam = intent.get("dam")
    if dam:
        exact_match = detail_df[detail_df["Location"].str.lower() == dam.lower()]
        if not exact_match.empty:
            detail_df = exact_match
        else:
            detail_df = detail_df[detail_df["Location"].str.contains(dam, case=False, na=False)]
    
    if detail_df.empty:
        return ("text", f"No data found for dam: {dam}" if dam else "No data available.")
    
    # Get latest record for each unique dam
    latest_records = detail_df.sort_values(["Location", "Date"]).groupby("Location").last()
    
    if len(latest_records) == 1:
        # Single dam - return detailed dict
        record = latest_records.iloc[0]
        details = {
            "Location": record.get("Location"),
            "Date": str(record.get("Date")),
            "Water_Level_ft": record.get("Water_Level_ft"),
            "Status": record.get("Status"),
            "Height (ft)": record.get("Height (ft)"),
            "Gross Storage Capacity (Aft)": record.get("Gross Storage Capacity (Aft)"),
            "Live storage (Aft)": record.get("Live storage (Aft)"),
            "C.C.A. (Acres)": record.get("C.C.A. (Acres)"),
            "Capacity of Channel (Cfs)": record.get("Capacity of Channel (Cfs)"),
            "Length of Canal (ft)": record.get("Length of Canal (ft)"),
            "DSL (ft)": record.get("DSL (ft)"),
            "NPL (ft)": record.get("NPL (ft)"),
            "HFL (ft)": record.get("HFL (ft)"),
            "River / Nullah": record.get("River / Nullah"),
            "Year of Completion": record.get("Year of Completion"),
            "Catchment Area (Sq. Km)": record.get("Catchment Area (Sq. Km)"),
            "Latitude": record.get("Latitude"),
            "Longitude": record.get("Longitude"),
        }
        return ("dict", details)
    else:
        # Multiple dams - return summary table
        cols = ["Location", "Date", "Water_Level_ft", "Status", "DSL (ft)", "NPL (ft)"]
        available_cols = [c for c in cols if c in latest_records.columns]
        return ("dataframe", latest_records[available_cols].reset_index())


def _safe_float(x):
    """Helper to safely convert to float."""
    try:
        if x is None or (isinstance(x, float) and math.isnan(x)):
            return None
        return float(x)
    except Exception:
        return None

