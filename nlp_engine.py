"""
NLP Engine for Natural Language Query Processing
Converts user prompts into structured JSON intents.
"""
import json
import os
import re
from typing import Dict, Optional, Any

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

try:
    from groq import Groq
except ImportError:
    Groq = None


# Default model - can be overridden via environment variable
# For Groq, use models like: "llama-3.1-70b-versatile", "mixtral-8x7b-32768", "gemma-7b-it"
DEFAULT_MODEL = os.getenv("NLP_MODEL", "llama-3.1-70b-versatile")


def parse_intent_from_prompt(
    user_prompt: str,
    available_dams: list[str],
    model: Optional[str] = None
) -> Dict[str, Any]:
    """
    Parse user prompt into structured intent JSON.
    
    Args:
        user_prompt: User's natural language question
        available_dams: List of available dam names for context
        model: LLM model to use (defaults to DEFAULT_MODEL)
    
    Returns:
        Dict with keys: action, dam, status, date, days, attribute
    """
    if not user_prompt or not user_prompt.strip():
        return _default_intent()
    
    model = model or DEFAULT_MODEL
    
    # Check for Groq API first (if available)
    groq_api_key = os.getenv("GROQ_API_KEY")
    openai_api_key = os.getenv("OPENAI_API_KEY")
    
    # Prepare system prompt
    system_prompt = _get_system_prompt(available_dams)
    
    try:
        # Try Groq API first if key is available
        if groq_api_key and Groq is not None:
            client = Groq(api_key=groq_api_key)
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            content = response.choices[0].message.content
            intent = json.loads(content)
            return _normalize_intent(intent, available_dams)
        
        # Fall back to OpenAI if available
        elif openai_api_key and OpenAI is not None:
            client = OpenAI(api_key=openai_api_key)
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            content = response.choices[0].message.content
            intent = json.loads(content)
            return _normalize_intent(intent, available_dams)
        
        else:
            # Fallback: simple rule-based parsing
            return _fallback_parse(user_prompt, available_dams)
        
    except json.JSONDecodeError as e:
        # Try to extract JSON from response if it's wrapped in markdown
        try:
            json_match = re.search(r'\{[^{}]*\}', content, re.DOTALL)
            if json_match:
                intent = json.loads(json_match.group())
                return _normalize_intent(intent, available_dams)
        except:
            pass
        return _default_intent()
        
    except Exception as e:
        # Fallback to rule-based parsing on any error
        return _fallback_parse(user_prompt, available_dams)


def _get_system_prompt(available_dams: list[str]) -> str:
    """Generate system prompt for LLM."""
    dams_list = ", ".join(sorted(available_dams[:20]))  # Limit to first 20 for context
    if len(available_dams) > 20:
        dams_list += f", ... (and {len(available_dams) - 20} more)"
    
    return f"""You are an assistant that converts natural language questions about dam water monitoring into structured JSON queries.

Available dam names (examples): {dams_list}

You must return ONLY a valid JSON object with the following structure:
{{
  "action": "filter | summary | trend | map | value | detail",
  "dam": "string or null",
  "status": "string or null",
  "date": "YYYY-MM-DD or null",
  "days": "number or null",
  "attribute": "Water_Level_ft | NPL | DSL | HFL | Status | etc or null"
}}

Action meanings:
- "filter": Filter and show data matching criteria (default for data queries)
- "summary": Get statistical summary/overview
- "trend": Generate trend chart/graph for water levels (use when user asks for "chart", "graph", "trend", "water level chart", "plot")
- "map": Show map visualization (use when user asks for "map", "show map", "display map", "where are dams", "location")
- "value": Get specific metric value
- "detail": Get full details of a specific dam

IMPORTANT: If user asks for "chart", "graph", "water level chart", or "trend", use action "trend".
If user asks for "map", "show map", "display map", or "where", use action "map".

Status values: "Below Dead Level", "Low Storage", "Medium Storage", "High Storage", "Spill Watch", "Spill Anytime", "Spilling", "Unknown"

Attribute values: "Water_Level_ft", "NPL", "DSL", "HFL", "Status", "Height (ft)", etc.

Examples:
- "Which dams are spilling today?" → {{"action": "filter", "dam": null, "status": "Spilling", "date": null, "days": null, "attribute": null}}
- "Show trend of Shahpur Dam for the last 10 days" → {{"action": "trend", "dam": "Shahpur", "status": null, "date": null, "days": 10, "attribute": null}}
- "Show water level chart for Dharabi" → {{"action": "trend", "dam": "Dharabi", "status": null, "date": null, "days": null, "attribute": null}}
- "Show chart" or "water level chart" → {{"action": "trend", "dam": null, "status": null, "date": null, "days": null, "attribute": null}}
- "Which dams are below DSL?" → {{"action": "filter", "dam": null, "status": "Below Dead Level", "date": null, "days": null, "attribute": null}}
- "Give me full details of Dodhial Dam" → {{"action": "detail", "dam": "Dodhial", "status": null, "date": null, "days": null, "attribute": null}}
- "What is the water level of Dharabi Dam?" → {{"action": "value", "dam": "Dharabi", "status": null, "date": null, "days": null, "attribute": "Water_Level_ft"}}
- "Show me all dams" → {{"action": "filter", "dam": null, "status": null, "date": null, "days": null, "attribute": null}}
- "Show map of all dams" or "show map" or "show dams on map" → {{"action": "map", "dam": null, "status": null, "date": null, "days": null, "attribute": null}}
- "Display map" or "where are the dams" → {{"action": "map", "dam": null, "status": null, "date": null, "days": null, "attribute": null}}

Return ONLY the JSON object, no other text."""


def _normalize_intent(intent: Dict[str, Any], available_dams: list[str]) -> Dict[str, Any]:
    """Normalize and validate intent structure."""
    normalized = {
        "action": str(intent.get("action", "filter")).lower(),
        "dam": _normalize_dam_name(intent.get("dam"), available_dams),
        "status": _normalize_status(intent.get("status")),
        "date": _normalize_date(intent.get("date")),
        "days": _normalize_days(intent.get("days")),
        "attribute": _normalize_attribute(intent.get("attribute"))
    }
    
    # Validate action
    valid_actions = ["filter", "summary", "trend", "map", "value", "detail"]
    if normalized["action"] not in valid_actions:
        normalized["action"] = "filter"
    
    return normalized


def _normalize_dam_name(dam: Any, available_dams: list[str]) -> Optional[str]:
    """Try to match dam name (case-insensitive, partial match)."""
    if not dam or not isinstance(dam, str):
        return None
    
    dam_clean = dam.strip()
    if not dam_clean:
        return None
    
    # Exact match (case-insensitive)
    for available in available_dams:
        if available.lower() == dam_clean.lower():
            return available
    
    # Partial match
    for available in available_dams:
        if dam_clean.lower() in available.lower() or available.lower() in dam_clean.lower():
            return available
    
    return dam_clean  # Return as-is if no match found


def _normalize_status(status: Any) -> Optional[str]:
    """Normalize status string."""
    if not status or not isinstance(status, str):
        return None
    
    status_clean = status.strip()
    valid_statuses = [
        "Below Dead Level", "Low Storage", "Medium Storage", "High Storage",
        "Spill Watch", "Spill Anytime", "Spilling", "Unknown"
    ]
    
    # Try exact match
    for valid in valid_statuses:
        if valid.lower() == status_clean.lower():
            return valid
    
    # Try partial match
    status_lower = status_clean.lower()
    if "spill" in status_lower and "watch" in status_lower:
        return "Spill Watch"
    if "spill" in status_lower and "anytime" in status_lower:
        return "Spill Anytime"
    if "spill" in status_lower:
        return "Spilling"
    if "below" in status_lower or "dead" in status_lower or "dsl" in status_lower:
        return "Below Dead Level"
    if "low" in status_lower:
        return "Low Storage"
    if "medium" in status_lower:
        return "Medium Storage"
    if "high" in status_lower:
        return "High Storage"
    
    return None


def _normalize_date(date_val: Any) -> Optional[str]:
    """Normalize date to YYYY-MM-DD format."""
    if not date_val:
        return None
    
    if isinstance(date_val, str):
        # Try to parse common date formats
        try:
            from datetime import datetime
            # Try ISO format first
            dt = datetime.fromisoformat(date_val.replace("Z", "+00:00"))
            return dt.strftime("%Y-%m-%d")
        except:
            pass
    
    return str(date_val) if date_val else None


def _normalize_days(days: Any) -> Optional[int]:
    """Normalize days to integer."""
    if days is None:
        return None
    
    try:
        days_int = int(float(days))
        return max(1, days_int) if days_int > 0 else None
    except:
        return None


def _normalize_attribute(attr: Any) -> Optional[str]:
    """Normalize attribute name."""
    if not attr or not isinstance(attr, str):
        return None
    
    attr_clean = attr.strip()
    # Map common variations
    attr_map = {
        "water level": "Water_Level_ft",
        "water_level": "Water_Level_ft",
        "wl": "Water_Level_ft",
        "npl": "NPL (ft)",
        "dsl": "DSL (ft)",
        "hfl": "HFL (ft)",
        "height": "Height (ft)",
        "status": "Status"
    }
    
    attr_lower = attr_clean.lower()
    if attr_lower in attr_map:
        return attr_map[attr_lower]
    
    return attr_clean


def _default_intent() -> Dict[str, Any]:
    """Return default intent when parsing fails."""
    return {
        "action": "filter",
        "dam": None,
        "status": None,
        "date": None,
        "days": None,
        "attribute": None
    }


def _fallback_parse(user_prompt: str, available_dams: list[str]) -> Dict[str, Any]:
    """
    Fallback rule-based parser when LLM is not available.
    Simple keyword matching for common queries.
    """
    prompt_lower = user_prompt.lower()
    intent = _default_intent()
    
    # Detect action - check for chart/map keywords first (most specific)
    if "map" in prompt_lower or "location" in prompt_lower or ("where" in prompt_lower and "dam" in prompt_lower):
        intent["action"] = "map"
    elif ("chart" in prompt_lower or "graph" in prompt_lower or "plot" in prompt_lower or 
          ("trend" in prompt_lower and ("water" in prompt_lower or "level" in prompt_lower)) or
          ("water level" in prompt_lower and ("chart" in prompt_lower or "graph" in prompt_lower or "show" in prompt_lower))):
        intent["action"] = "trend"
    elif "trend" in prompt_lower:
        intent["action"] = "trend"
    elif "detail" in prompt_lower or "information" in prompt_lower or "info" in prompt_lower:
        intent["action"] = "detail"
    elif "summary" in prompt_lower or "overview" in prompt_lower or "stat" in prompt_lower:
        intent["action"] = "summary"
    elif "value" in prompt_lower or ("what is" in prompt_lower and "water level" in prompt_lower):
        intent["action"] = "value"
    else:
        intent["action"] = "filter"
    
    # Detect dam name
    for dam in available_dams:
        if dam.lower() in prompt_lower:
            intent["dam"] = dam
            break
    
    # Detect status
    if "spill" in prompt_lower:
        if "watch" in prompt_lower:
            intent["status"] = "Spill Watch"
        elif "anytime" in prompt_lower:
            intent["status"] = "Spill Anytime"
        else:
            intent["status"] = "Spilling"
    elif "below" in prompt_lower or "dead" in prompt_lower or "dsl" in prompt_lower:
        intent["status"] = "Below Dead Level"
    elif "low" in prompt_lower and "storage" in prompt_lower:
        intent["status"] = "Low Storage"
    elif "high" in prompt_lower and "storage" in prompt_lower:
        intent["status"] = "High Storage"
    
    # Detect days
    import re
    days_match = re.search(r'(\d+)\s*days?', prompt_lower)
    if days_match:
        intent["days"] = int(days_match.group(1))
    elif "last" in prompt_lower or "recent" in prompt_lower:
        # Default to 7 days if "last" or "recent" mentioned
        intent["days"] = 7
    
    # Detect attribute
    if "water level" in prompt_lower or "water_level" in prompt_lower:
        intent["attribute"] = "Water_Level_ft"
    elif "npl" in prompt_lower:
        intent["attribute"] = "NPL (ft)"
    elif "dsl" in prompt_lower:
        intent["attribute"] = "DSL (ft)"
    
    return intent

