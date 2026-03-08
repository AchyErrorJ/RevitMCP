import uvicorn
import uuid
import logging
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
import asyncio
import httpx
import json

from config import SERVER_PORT, ALLOWED_ORIGINS, AUTH_TOKEN, REVIT_API_URL
from logging_config import setup_logging, new_request_id

# Initialize logging before anything else
setup_logging()
logger = logging.getLogger("revitmcp.server")

from version import __version__

# Connect to your Orchestrator
from client_orchestrator import create_orchestrator

# Import all registered MCP tools
from tools import TOOL_FUNCTIONS

# Import QBD Interview for design conversations
from qbd_interview import QBDInterview, InterviewPhase


# =============================================================================
# PYDANTIC MODELS FOR WORKFLOW API
# =============================================================================

class WorkflowProcessRequest(BaseModel):
    """Request model for /workflow/process"""
    query: str
    mode: str = "standard"  # fast, standard, full, debug
    context: Dict[str, Any] = {}
    revit_state: Dict[str, Any] = {}


class WorkflowTransparentRequest(BaseModel):
    """Request model for /workflow/transparent"""
    query: str
    generate_tools: bool = True
    enable_reflection: bool = True
    context: Dict[str, Any] = {}
    revit_state: Dict[str, Any] = {}


# =============================================================================
# CHAT RESPONSE FORMATTING
# =============================================================================

def format_results_for_chat(execution_results: Dict) -> Dict:
    """
    Format execution results for chat display.
    Returns summary text and structured data for expandable display.
    """
    if not execution_results:
        return {"summary": "No results", "items": [], "has_data": False}

    results = execution_results.get("results", [])
    variables = execution_results.get("variables", {})

    summary_parts = []
    all_items = []

    for step_result in results:
        tool_name = step_result.get("tool", "unknown")
        result_data = step_result.get("result", {})
        success = step_result.get("success", False)

        # Handle list_available_tools specially (before generic list_ check)
        if tool_name == "list_available_tools":
            if isinstance(result_data, dict) and result_data.get("status") == "success":
                categories = result_data.get("categories", {})
                total = result_data.get("total_tools", 0)
                summary_parts.append(f"Available Tools: {total} total")
                for cat_name, tools in categories.items():
                    all_items.append({
                        "type": "tool_category",
                        "name": cat_name,
                        "tools": tools,
                        "count": len(tools)
                    })

        # Handle mode commands
        elif tool_name == "list_modes":
            if isinstance(result_data, dict):
                current = result_data.get("current_mode", "all")
                modes = result_data.get("modes", {})
                active_count = result_data.get("active_tool_count", 0)
                summary_parts.append(f"Tool Modes (current: {current}, {active_count} tools active)")
                for mode_name, mode_info in modes.items():
                    all_items.append({
                        "type": "mode",
                        "name": mode_name,
                        "display_name": mode_info.get("name", mode_name),
                        "description": mode_info.get("description", ""),
                        "tool_count": mode_info.get("tool_count", 0),
                        "is_active": mode_info.get("is_active", False)
                    })

        elif tool_name == "set_mode":
            if isinstance(result_data, dict) and result_data.get("status") == "success":
                mode_name = result_data.get("name", result_data.get("mode", "unknown"))
                tool_count = result_data.get("tool_count", 0)
                summary_parts.append(f"Switched to {mode_name} ({tool_count} tools)")
                if result_data.get("tools"):
                    all_items.append({
                        "type": "mode_tools",
                        "mode": mode_name,
                        "tools": result_data.get("tools", [])[:20]  # Limit display
                    })

        # Handle list operations - these should show data
        elif tool_name.startswith("list_"):
            items = format_list_result(tool_name, result_data)
            if items:
                all_items.extend(items)
                summary_parts.append(f"Found {len(items)} {tool_name.replace('list_', '').replace('_', ' ')}")

        # Handle creation operations
        elif "create" in tool_name or "place" in tool_name:
            if isinstance(result_data, dict):
                if result_data.get("status") == "batch_complete":
                    count = len(result_data.get("results", []))
                    summary_parts.append(f"Created {count} {tool_name.replace('create_', '').replace('_batch', 's')}")
                elif result_data.get("status") == "success":
                    element_id = result_data.get("id", "?")
                    summary_parts.append(f"Created {tool_name.replace('create_', '')} (ID: {element_id})")

        # Handle discovery/analysis
        elif tool_name == "analyze_geometry_bounds":
            if isinstance(result_data, dict) and result_data.get("status") == "success":
                bounds = result_data.get("bounds", {})
                width = bounds.get("width", 0)
                depth = bounds.get("depth", 0)
                area = bounds.get("area", 0)
                summary_parts.append(f"Bounds: {width:.1f}' x {depth:.1f}' ({area:.0f} sqft)")
                all_items.append({
                    "type": "bounds",
                    "data": bounds
                })

        # Handle status
        elif tool_name in ["get_revit_status", "get_status"]:
            if isinstance(result_data, dict):
                status = result_data.get("status", "unknown")
                model = result_data.get("model_name", result_data.get("document", ""))
                summary_parts.append(f"Revit: {status}" + (f" - {model}" if model else ""))
                all_items.append({
                    "type": "status",
                    "data": result_data
                })

        # Handle QBD layout tools
        elif tool_name.startswith("qbd_"):
            if isinstance(result_data, dict):
                if result_data.get("status") == "success":
                    # Use the summary from the result
                    summary_text = result_data.get("summary", "QBD layout created")
                    summary_parts.append(summary_text)
                    # Add rooms as displayable items
                    rooms = result_data.get("rooms", [])
                    if rooms:
                        for room in rooms:
                            all_items.append({
                                "type": "room",
                                "name": room.get("name", "Unknown"),
                                "area": room.get("area", 0),
                                "width": room.get("width", 0),
                                "depth": room.get("depth", 0)
                            })
                    # Add reasoning
                    reasoning = result_data.get("reasoning", [])
                    if reasoning:
                        all_items.append({
                            "type": "reasoning",
                            "steps": reasoning
                        })
                else:
                    error_msg = result_data.get("error", result_data.get("message", "QBD failed"))
                    summary_parts.append(f"QBD Error: {error_msg}")

    # Build final summary
    if summary_parts:
        summary = " | ".join(summary_parts)
    else:
        success_count = sum(1 for r in results if r.get("success"))
        summary = f"Executed {len(results)} steps ({success_count} successful)"

    return {
        "summary": summary,
        "items": all_items,
        "has_data": len(all_items) > 0,
        "variables": {k: v for k, v in variables.items() if not k.startswith("_")}
    }


def format_list_result(tool_name: str, result_data: Any) -> List[Dict]:
    """Format list operation results into displayable items"""
    items = []

    if not isinstance(result_data, list):
        return items

    for item in result_data:
        if isinstance(item, dict):
            formatted = {
                "id": str(item.get("id", "")),
                "name": item.get("name", item.get("type_name", "")),
            }

            # Add type-specific fields
            if tool_name == "list_levels":
                formatted["elevation"] = item.get("elevation", 0)
                formatted["type"] = "level"
            elif tool_name == "list_walls":
                formatted["start"] = item.get("start", "")
                formatted["end"] = item.get("end", "")
                formatted["type"] = "wall"
            elif tool_name in ["list_wall_types", "list_door_types", "list_window_types"]:
                formatted["type"] = tool_name.replace("list_", "").replace("_types", "")
            elif tool_name == "list_views":
                formatted["view_type"] = item.get("type", "")
                formatted["type"] = "view"
            elif tool_name == "list_families":
                formatted["category"] = item.get("category", "")
                formatted["type"] = "family"

            items.append(formatted)

    return items


def format_items_as_markdown(items: List[Dict], item_type: str = "") -> str:
    """Format items as markdown for chat display"""
    if not items:
        return ""

    lines = []

    # Group by type if mixed
    for item in items[:30]:  # Limit to 30 items
        if item.get("type") == "level":
            lines.append(f"- **{item['name']}** (ID: {item['id']}) - Elevation: {item.get('elevation', 0):.1f}'")
        elif item.get("type") == "wall":
            lines.append(f"- Wall {item['id']}: {item.get('start', '')} → {item.get('end', '')}")
        elif item.get("type") == "view":
            lines.append(f"- **{item['name']}** ({item.get('view_type', '')}) - ID: {item['id']}")
        elif item.get("type") == "family":
            lines.append(f"- **{item['name']}** [{item.get('category', '')}]")
        elif item.get("type") == "tool_category":
            cat_name = item.get("name", "unknown").replace("_", " ").title()
            tools = item.get("tools", [])
            lines.append(f"\n**{cat_name}** ({len(tools)})")
            for tool in tools:
                lines.append(f"  - {tool}")
        elif item.get("type") == "mode":
            mode_name = item.get("display_name", item.get("name", "unknown"))
            desc = item.get("description", "")
            count = item.get("tool_count", 0)
            active = " [ACTIVE]" if item.get("is_active") else ""
            lines.append(f"- **{mode_name}**{active} ({count} tools)")
            if desc:
                lines.append(f"  {desc}")
        elif item.get("type") == "mode_tools":
            tools = item.get("tools", [])
            lines.append(f"\nActive tools ({len(tools)} shown):")
            for tool in tools[:15]:
                lines.append(f"  - {tool}")
            if len(tools) > 15:
                lines.append(f"  ... and {len(tools) - 15} more")
        elif item.get("type") == "room":
            name = item.get("name", "Unknown")
            area = item.get("area", 0)
            width = item.get("width", 0)
            depth = item.get("depth", 0)
            lines.append(f"- **{name}**: {area:.0f} sqft ({width:.1f}' x {depth:.1f}')")
        elif item.get("type") == "reasoning":
            steps = item.get("steps", [])
            if steps:
                lines.append(f"\n**Design Reasoning:**")
                for step in steps:
                    lines.append(f"  {step}")
        else:
            name = item.get("name", item.get("id", "?"))
            if "id" in item:
                lines.append(f"- {name} (ID: {item['id']})")
            else:
                lines.append(f"- {name}")

    if len(items) > 30:
        lines.append(f"... and {len(items) - 30} more")

    return "\n".join(lines)

app = FastAPI()

# --- 1. NEW: Global Log Queue ---
# This holds messages waiting to be sent to the UI
log_queue = asyncio.Queue()


# =============================================================================
# STRUCTURED LOGGING
# =============================================================================

from dataclasses import dataclass, asdict
from datetime import datetime
from enum import Enum


class LogLevel(Enum):
    """Log severity levels"""
    DEBUG = "debug"
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


class LogCategory(Enum):
    """Log event categories"""
    SYSTEM = "system"
    TEMPLATE = "template"
    EXECUTION = "execution"
    VALIDATION = "validation"
    TOOL = "tool"


@dataclass
class LogEvent:
    """
    Structured log event for transparency and debugging.
    """
    level: LogLevel
    category: LogCategory
    message: str
    execution_id: Optional[str] = None
    step: Optional[int] = None
    tool: Optional[str] = None
    duration_ms: Optional[int] = None
    template_name: Optional[str] = None
    score: Optional[float] = None
    details: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        d = {
            "timestamp": datetime.now().isoformat(),
            "level": self.level.value,
            "category": self.category.value,
            "message": self.message
        }
        # Add optional fields if present
        if self.execution_id:
            d["execution_id"] = self.execution_id
        if self.step is not None:
            d["step"] = self.step
        if self.tool:
            d["tool"] = self.tool
        if self.duration_ms is not None:
            d["duration_ms"] = self.duration_ms
        if self.template_name:
            d["template_name"] = self.template_name
        if self.score is not None:
            d["score"] = round(self.score, 3)
        if self.details:
            d["details"] = self.details
        return d


async def broadcast_log(message: str, type: str = "info"):
    """Push a log message to the UI (legacy format)"""
    payload = json.dumps({"type": type, "message": message})
    await log_queue.put(f"data: {payload}\n\n")

    # Also print to terminal so you don't lose that visibility
    print(f"[{type.upper()}] {message}")


async def broadcast_log_event(event: LogEvent):
    """Push a structured log event to the UI"""
    payload = json.dumps(event.to_dict())
    await log_queue.put(f"data: {payload}\n\n")

    # Also print to terminal
    prefix = f"[{event.level.value.upper()}][{event.category.value}]"
    if event.execution_id:
        prefix += f"[{event.execution_id}]"
    if event.step is not None:
        prefix += f"[Step {event.step}]"
    print(f"{prefix} {event.message}")


def log_template_match(template_name: str, score: float, confidence: str,
                       matched_triggers: List[str], alternatives: int = 0):
    """Log template match event"""
    import asyncio
    event = LogEvent(
        level=LogLevel.INFO,
        category=LogCategory.TEMPLATE,
        message=f"Matched template '{template_name}' with {confidence} confidence ({score:.0%})",
        template_name=template_name,
        score=score,
        details={
            "confidence": confidence,
            "matched_triggers": matched_triggers,
            "alternatives_count": alternatives
        }
    )
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.create_task(broadcast_log_event(event))
        else:
            loop.run_until_complete(broadcast_log_event(event))
    except RuntimeError:
        # If no event loop, just print
        print(f"[TEMPLATE] Matched '{template_name}' ({confidence}, {score:.0%})")


def log_execution_step(execution_id: str, step: int, tool: str,
                       status: str, duration_ms: int):
    """Log execution step event"""
    import asyncio
    level = LogLevel.SUCCESS if status == "success" else LogLevel.WARNING
    event = LogEvent(
        level=level,
        category=LogCategory.EXECUTION,
        message=f"Step {step}: {tool} - {status}",
        execution_id=execution_id,
        step=step,
        tool=tool,
        duration_ms=duration_ms
    )
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.create_task(broadcast_log_event(event))
        else:
            loop.run_until_complete(broadcast_log_event(event))
    except RuntimeError:
        print(f"[EXECUTION][{execution_id}] Step {step}: {tool} - {status} ({duration_ms}ms)")

# 1. CORS Setup - restricted to localhost origins (configurable via REVITMCP_CORS_ORIGINS env var)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. Request-ID middleware for tracing
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    rid = new_request_id()
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    return response

# 3. Auth token middleware - if REVITMCP_AUTH_TOKEN is set, require it on all requests
if AUTH_TOKEN:
    @app.middleware("http")
    async def verify_auth_token(request: Request, call_next):
        # Skip auth for OPTIONS (CORS preflight) and health check
        if request.method == "OPTIONS" or request.url.path == "/health":
            return await call_next(request)
        token = request.headers.get("X-Auth-Token", "")
        if token != AUTH_TOKEN:
            from fastapi.responses import JSONResponse
            logger.warning("Rejected request with invalid auth token to %s", request.url.path)
            return JSONResponse(status_code=401, content={"error": "Invalid or missing auth token"})
        return await call_next(request)
    logger.info("Auth token protection enabled")
else:
    logger.info("No auth token set (set REVITMCP_AUTH_TOKEN env var to enable)")

# Initialize the Brain
logger.info("Initializing Orchestrator...")
orchestrator = create_orchestrator()

@app.get("/health")
async def health_check():
    """Health check endpoint - exempt from auth token"""
    import httpx as _httpx
    revit_ok = False
    try:
        async with _httpx.AsyncClient() as client:
            resp = await client.get(f"{REVIT_API_URL}/status/", timeout=3.0)
            revit_ok = resp.status_code == 200
    except Exception:
        pass
    return {
        "status": "ok",
        "version": __version__,
        "revit_connected": revit_ok,
        "auth_enabled": bool(AUTH_TOKEN),
    }

class ChatRequest(BaseModel):
    message: str
    history: Optional[List[Dict[str, Any]]] = []
    image: Optional[str] = None

@app.post("/chat")
async def chat_endpoint(request: ChatRequest):
    logger.info("Chat request: %.120s", request.message)
    if request.image:
        logger.info("Image attached (%d bytes)", len(request.image))

    try:
        # Pass the image data to execute
        result = await orchestrator.execute(request.message, image_data=request.image)

        logger.debug("Result keys: %s", list(result.keys()))
        if result.get("strategy"):
            logger.info("Strategy: %s", result.get("strategy"))

        # Format response with summary + data
        if result.get("success"):
            # Check if this is a conversational response (has reply but no execution_results)
            if result.get("reply") and not result.get("execution_results"):
                response = {
                    "reply": result["reply"],
                    "data": [],
                    "strategy": result.get("strategy", "conversational"),
                    "success": True
                }
                # Include session_id for QBD sessions
                if result.get("session_id"):
                    response["session_id"] = result["session_id"]
                return response

            execution_results = result.get("execution_results", {})
            display_data = format_results_for_chat(execution_results)

            # Build reply with summary and optional detailed data
            reply_parts = []

            if result.get("strategy") == "workflow_chain":
                chain_name = result.get("chain_name", "Workflow Chain")
                phases = execution_results.get("phases", [])
                completed = execution_results.get("completed", 0)
                total = execution_results.get("total_phases", len(phases))
                reply_parts.append(f"**{chain_name}**")
                reply_parts.append(f"Completed {completed}/{total} phases")
                status_icons = {"done": "[done]", "failed": "[FAIL]", "skipped": "[skip]"}
                phase_lines = []
                for j, ph in enumerate(phases):
                    icon = status_icons.get(ph.get("status", ""), "[??]")
                    phase_lines.append(f"  {icon} Phase {j+1}: {ph.get('label', ph.get('key', ''))}")
                if phase_lines:
                    reply_parts.append("\n".join(phase_lines))
            elif result.get("strategy") == "template":
                reply_parts.append(f"**{result.get('template_name', 'Template')}**")
            elif result.get("strategy") == "llm_plan":
                reply_parts.append("**Plan Executed**")
            elif result.get("strategy") == "direct":
                reply_parts.append("**Direct Command**")
            elif result.get("strategy") in ("refinement_undo", "refinement_redo"):
                reply_parts.append(f"**{result.get('strategy').replace('_', ' ').title()}**")

            # Add summary
            if display_data.get("summary"):
                reply_parts.append(display_data["summary"])

            # Add formatted data if available
            if display_data.get("has_data") and display_data.get("items"):
                markdown_data = format_items_as_markdown(display_data["items"])
                if markdown_data:
                    reply_parts.append("\n" + markdown_data)

            reply = "\n\n".join(reply_parts) if reply_parts else "Command executed."

            return {
                "reply": reply,
                "data": display_data.get("items", []),
                "strategy": result.get("strategy"),
                "success": True
            }
        else:
            # Check for error reply from LLM fallback
            if result.get("reply"):
                return {
                    "reply": result["reply"],
                    "data": [],
                    "strategy": result.get("strategy", "error"),
                    "success": False
                }
            return {
                "reply": f"**Error:** {result.get('error', 'Unknown failure')}",
                "success": False
            }

    except Exception as e:
        logger.exception("Chat endpoint error: %s", e)
        return {"reply": f"Critical Server Error: {str(e)}", "success": False}


# =============================================================================
# TEMPLATE PREVIEW ENDPOINT
# =============================================================================

class TemplatePreviewRequest(BaseModel):
    """Request model for template preview"""
    message: str


@app.post("/template/preview")
async def preview_template(request: TemplatePreviewRequest):
    """
    Preview template match WITHOUT executing.
    Returns matched template, confidence score, plan steps, and alternatives.
    """
    from templates import match_all_templates, get_best_match, list_templates

    try:
        # Get all matches for the query
        matches = match_all_templates(request.message)

        if not matches:
            return {
                "matched": False,
                "message": "No template matched this query",
                "available_templates": list_templates()[:10],  # Show some available templates
                "suggestion": "Try using keywords like 'house', 'room layout', 'dimension', 'schedule', etc."
            }

        # Get the best match
        best = matches[0]

        # Validate the plan before returning
        validation = validate_plan_preview(best.plan)

        # Add validation warnings to match
        best.validation_warnings = validation.get("warnings", [])

        return {
            "matched": True,
            "template_id": best.template_id,
            "template_name": best.name,
            "description": best.description,
            "confidence": best.confidence.value,
            "score": round(best.score, 3),
            "matched_triggers": best.matched_triggers,
            "inferred_params": best.inferred_params,
            "steps": [
                {
                    "step": i + 1,
                    "tool": step.get("tool", "unknown"),
                    "description": step.get("description", f"Execute {step.get('tool', 'unknown')}"),
                    "args_preview": {k: str(v)[:50] for k, v in step.get("args", {}).items()}
                }
                for i, step in enumerate(best.plan)
            ],
            "step_count": len(best.plan),
            "validation": validation,
            "alternatives": [
                {
                    "template_id": alt.template_id,
                    "name": alt.name,
                    "confidence": alt.confidence.value,
                    "score": round(alt.score, 3),
                    "matched_triggers": alt.matched_triggers
                }
                for alt in best.alternatives[:3]
            ]
        }

    except Exception as e:
        print(f"Template preview error: {e}")
        import traceback
        traceback.print_exc()
        return {
            "matched": False,
            "error": str(e)
        }


def validate_plan_preview(plan: List[Dict]) -> Dict[str, Any]:
    """
    Validate a plan before execution.
    Returns validation status and any warnings.
    """
    warnings = []
    errors = []

    # Get available tools
    from tools import TOOL_FUNCTIONS

    # Check each step
    for i, step in enumerate(plan):
        tool_name = step.get("tool", "")
        args = step.get("args", {})

        # Check if tool exists
        if tool_name and tool_name not in TOOL_FUNCTIONS:
            # Check for common tool name variations
            if not any(tool_name in tf for tf in TOOL_FUNCTIONS.keys()):
                warnings.append(f"Step {i+1}: Tool '{tool_name}' may not exist")

        # Check for unresolved variables in args
        for key, value in args.items():
            if isinstance(value, str) and "${" in value:
                var_name = value.replace("${", "").replace("}", "")
                # Warn about variables that need runtime resolution
                if "default_" not in var_name and "_batch_" not in var_name:
                    warnings.append(f"Step {i+1}: Variable '${{{var_name}}}' will be resolved at runtime")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "step_count": len(plan)
    }


@app.get("/templates")
async def get_templates():
    """List all available templates"""
    from templates import list_templates, TEMPLATE_REGISTRY
    return {
        "templates": list_templates(),
        "count": len(TEMPLATE_REGISTRY)
    }


# =============================================================================
# TOOL DISCOVERY ENDPOINT
# =============================================================================

TOOL_REGISTRY = {
    "categories": {
        "creation": {
            "description": "Create geometry and elements",
            "tools": [
                {"name": "create_wall", "description": "Create a single wall"},
                {"name": "create_walls_batch", "description": "Create multiple walls at once"},
                {"name": "create_floor", "description": "Create a floor from boundary points"},
                {"name": "create_roof_footprint", "description": "Create a roof from boundary"},
                {"name": "create_level", "description": "Create a new level"},
                {"name": "create_levels_batch", "description": "Create multiple levels"},
                {"name": "create_room", "description": "Create a room"},
                {"name": "create_dimension", "description": "Create a dimension"},
                {"name": "create_tag", "description": "Create element tags"},
            ]
        },
        "placement": {
            "description": "Place families and hosted elements",
            "tools": [
                {"name": "place_family", "description": "Place a family instance"},
                {"name": "place_door", "description": "Place a door in a wall"},
                {"name": "place_window", "description": "Place a window in a wall"},
                {"name": "place_hosted_batch", "description": "Place multiple hosted elements"},
                {"name": "load_family", "description": "Load a family into the project"},
            ]
        },
        "listing": {
            "description": "Query model information",
            "tools": [
                {"name": "list_levels", "description": "List all levels"},
                {"name": "list_walls", "description": "List all walls with geometry"},
                {"name": "list_wall_types", "description": "List available wall types"},
                {"name": "list_door_types", "description": "List available door types"},
                {"name": "list_window_types", "description": "List available window types"},
                {"name": "list_views", "description": "List all views"},
                {"name": "list_families", "description": "List loaded families"},
                {"name": "list_elements", "description": "List elements by category"},
            ]
        },
        "discovery": {
            "description": "Analyze and discover geometry",
            "tools": [
                {"name": "analyze_geometry_bounds", "description": "Calculate bounding box from walls"},
                {"name": "get_revit_status", "description": "Check Revit connection status"},
                {"name": "get_revit_model_info", "description": "Get current model information"},
            ]
        },
        "generation": {
            "description": "Generate complex layouts",
            "tools": [
                {"name": "generate_floor_plan_walls", "description": "Generate room layout with walls"},
                {"name": "generate_layout_from_image", "description": "Create layout from sketch image"},
                {"name": "create_family_from_photo", "description": "Create family from photo"},
            ]
        },
        "deletion": {
            "description": "Remove elements",
            "tools": [
                {"name": "delete_element", "description": "Delete a single element"},
                {"name": "delete_elements", "description": "Delete multiple elements"},
            ]
        },
        "schedules": {
            "description": "Create and manage schedules",
            "tools": [
                {"name": "create_schedule", "description": "Create a new schedule"},
                {"name": "list_schedules", "description": "List all schedules in project"},
                {"name": "get_schedulable_fields", "description": "Get available fields for a schedule"},
                {"name": "add_schedule_fields", "description": "Add columns to a schedule"},
                {"name": "set_schedule_filter", "description": "Filter schedule by field value"},
                {"name": "set_schedule_grouping", "description": "Group schedule by field"},
                {"name": "set_schedule_sorting", "description": "Sort schedule by field"},
                {"name": "get_schedule_data", "description": "Get all rows from schedule"},
                {"name": "remove_schedule_field", "description": "Remove a column from schedule"},
                {"name": "delete_schedule", "description": "Delete a schedule"},
            ]
        },
        "assemblies": {
            "description": "Wall types and assembly views",
            "tools": [
                {"name": "list_wall_types", "description": "List available wall types"},
                {"name": "list_wall_type_layers", "description": "Get layer structure of wall type"},
                {"name": "create_wall_type", "description": "Create new wall type with layers"},
                {"name": "duplicate_wall_type", "description": "Duplicate wall type with modifications"},
                {"name": "create_assembly_view", "description": "Generate assembly views for element"},
            ]
        },
        "physics_structural": {
            "description": "Structural analysis - beams, columns, floors",
            "tools": [
                {"name": "analyze_beam", "description": "Analyze beam for bending/deflection"},
                {"name": "analyze_column", "description": "Analyze column for buckling"},
                {"name": "analyze_floor_system", "description": "Analyze floor joist system"},
            ]
        },
        "physics_thermal": {
            "description": "Thermal analysis - R-values, heat loss, condensation",
            "tools": [
                {"name": "analyze_thermal_assembly", "description": "Get R-value, U-factor, condensation risk"},
                {"name": "calculate_heat_loss", "description": "Calculate building heat loss (Manual J)"},
                {"name": "list_assembly_presets", "description": "List wall/floor/roof assembly presets"},
                {"name": "get_assembly_details", "description": "Get layer-by-layer assembly breakdown"},
            ]
        },
        "physics_lighting": {
            "description": "Lighting analysis - daylighting, electric lighting",
            "tools": [
                {"name": "analyze_daylighting", "description": "Calculate daylight factor"},
                {"name": "calculate_electric_lighting", "description": "Calculate fixture requirements"},
            ]
        },
        "physics_acoustic": {
            "description": "Acoustic analysis - STC, reverberation",
            "tools": [
                {"name": "analyze_wall_stc", "description": "Estimate wall STC rating"},
                {"name": "calculate_reverberation_time", "description": "Calculate room RT60"},
            ]
        },
        "physics_materials": {
            "description": "Materials and construction takeoff",
            "tools": [
                {"name": "list_materials", "description": "List material thermal properties"},
                {"name": "estimate_fasteners", "description": "Estimate fastener quantities"},
                {"name": "check_ifc_support", "description": "Check IFC import availability"},
            ]
        }
    }
}


@app.get("/list-tools")
async def list_tools():
    """Return all available tools organized by category"""
    # Combine static registry with dynamically registered tools
    result = dict(TOOL_REGISTRY)

    # Add all MCP tools count
    result["mcp_tools_count"] = len(TOOL_FUNCTIONS)
    result["mcp_tools"] = sorted(TOOL_FUNCTIONS.keys())

    return result


@app.get("/tools/{category}")
async def list_tools_by_category(category: str):
    """Return tools for a specific category"""
    cat_data = TOOL_REGISTRY["categories"].get(category)
    if not cat_data:
        return {"error": f"Unknown category: {category}", "available": list(TOOL_REGISTRY["categories"].keys())}
    return cat_data


# =============================================================================
# TOOL MODE ENDPOINTS
# =============================================================================

try:
    from tool_modes import get_mode_manager, TOOL_MODES
    MODES_AVAILABLE = True
except ImportError:
    MODES_AVAILABLE = False

@app.get("/modes")
async def get_modes():
    """Get all available tool modes"""
    if not MODES_AVAILABLE:
        return {"error": "Tool modes not available"}
    return get_mode_manager().get_modes()

@app.post("/modes/{mode_name}")
async def set_mode(mode_name: str):
    """Set the active tool mode"""
    if not MODES_AVAILABLE:
        return {"error": "Tool modes not available"}
    return get_mode_manager().set_mode(mode_name)

@app.get("/modes/current")
async def get_current_mode():
    """Get the current active mode"""
    if not MODES_AVAILABLE:
        return {"error": "Tool modes not available"}
    modes = get_mode_manager().get_modes()
    return {
        "current_mode": modes["current_mode"],
        "active_tool_count": modes["active_tool_count"]
    }

@app.get("/modes/{mode_name}/tools")
async def get_mode_tools(mode_name: str):
    """Get tools for a specific mode"""
    if not MODES_AVAILABLE:
        return {"error": "Tool modes not available"}
    if mode_name not in TOOL_MODES:
        return {"error": f"Unknown mode: {mode_name}", "available": list(TOOL_MODES.keys())}
    return {
        "mode": mode_name,
        "tools": TOOL_MODES[mode_name]["tools"],
        "count": len(TOOL_MODES[mode_name]["tools"])
    }


# =============================================================================
# MCP TOOL ENDPOINTS
# =============================================================================

class MCPToolRequest(BaseModel):
    """Request model for MCP tool calls"""
    tool_name: str
    arguments: Dict[str, Any] = {}


@app.post("/mcp/call")
async def call_mcp_tool(request: MCPToolRequest):
    """Call an MCP tool directly"""
    tool_name = request.tool_name
    arguments = request.arguments

    if tool_name not in TOOL_FUNCTIONS:
        return {
            "status": "error",
            "message": f"Unknown tool: {tool_name}",
            "available_tools": sorted(TOOL_FUNCTIONS.keys())
        }

    try:
        tool_func = TOOL_FUNCTIONS[tool_name]
        # Call the async tool function
        result = await tool_func(**arguments)
        
        # Try to parse as JSON, but don't fail if it's not valid JSON
        if isinstance(result, str):
            try:
                parsed_result = json.loads(result)
            except json.JSONDecodeError:
                parsed_result = {"raw": result}
        else:
            parsed_result = result
            
        return {
            "status": "success",
            "tool": tool_name,
            "result": parsed_result
        }
    except TypeError as e:
        # Handle missing required arguments
        import inspect
        sig = inspect.signature(tool_func)
        params = [p for p in sig.parameters.values() if p.default == inspect.Parameter.empty and p.name != 'ctx']
        return {
            "status": "error",
            "tool": tool_name,
            "message": f"Missing required arguments: {[p.name for p in params]}. {str(e)}",
            "required_params": [p.name for p in params],
            "provided_args": list(arguments.keys())
        }
    except Exception as e:
        return {
            "status": "error",
            "tool": tool_name,
            "message": str(e),
            "type": type(e).__name__
        }


@app.get("/mcp/tools")
async def list_mcp_tools():
    """List all MCP tools with their docstrings"""
    tools = {}
    for name, func in TOOL_FUNCTIONS.items():
        tools[name] = {
            "name": name,
            "description": (func.__doc__ or "").split("\n")[0].strip()
        }
    return {
        "count": len(tools),
        "tools": tools
    }


# =============================================================================
# CONFIG ENDPOINTS
# =============================================================================

class ThresholdUpdateRequest(BaseModel):
    """Request to update vector matching threshold"""
    threshold: float = Field(ge=0.0, le=1.0, description="Matching threshold (0.0-1.0)")


@app.get("/config")
async def get_config():
    """Get current configuration, especially vector matching settings"""
    from config import load_config
    config = load_config()
    return {
        "vector_matching": config.get("vector_matching", {
            "enabled": True,
            "threshold": 0.4,
            "threshold_min": 0.1,
            "threshold_max": 0.8
        }),
        "llm_provider": config.get("llm_provider", "lmstudio")
    }


@app.post("/config/threshold")
async def update_threshold(request: ThresholdUpdateRequest):
    """
    Update the vector matching threshold.

    Lower = more matches (may include false positives)
    Higher = fewer matches (more strict, only high confidence)

    Returns the updated config.
    """
    from config import load_config, DEFAULT_CONFIG_PATH
    import json

    # Load current config
    config = load_config()

    # Update threshold
    if "vector_matching" not in config:
        config["vector_matching"] = {}

    config["vector_matching"]["threshold"] = request.threshold

    # Save to file
    try:
        with open(DEFAULT_CONFIG_PATH, 'w') as f:
            json.dump(config, f, indent=4)
    except Exception as e:
        return {"error": f"Failed to save config: {e}"}

    # Update the global vector matcher if loaded
    try:
        from templates import _get_vector_matcher
        matcher = _get_vector_matcher()
        if matcher:
            matcher.set_threshold(request.threshold)
    except:
        pass  # Vector matcher may not be loaded yet

    await broadcast_log(f"Vector matching threshold updated to {request.threshold:.2f}", "info")

    return {
        "status": "updated",
        "threshold": request.threshold,
        "vector_matching": config["vector_matching"]
    }


@app.post("/config/threshold/suggest")
async def suggest_threshold(query: str):
    """
    Test a query against different thresholds to suggest optimal setting.

    Returns match results at low, medium, and high thresholds.
    """
    try:
        from vector_template_matcher import create_matcher_with_defaults
        matcher = create_matcher_with_defaults()

        result = {}
        for threshold_name, threshold_value in [("low", 0.3), ("medium", 0.5), ("high", 0.7)]:
            match = matcher.match(query, threshold=threshold_value)
            result[threshold_name] = {
                "threshold": threshold_value,
                "matched": match is not None,
                "result": match if match else None
            }

        return {"query": query, "suggestions": result}
    except Exception as e:
        return {"error": str(e)}


# --- 3. UPDATED: Real Log Stream ---
@app.get("/log-stream")
async def log_stream():
    async def event_generator():
        while True:
            # Wait for a new message in the queue
            data = await log_queue.get()
            yield data
            # No sleep needed here; queue.get() waits automatically
            
    return StreamingResponse(event_generator(), media_type="text/event-stream")



# =============================================================================
# INTERVIEW ENDPOINTS - Design conversation through chat
# =============================================================================

# In-memory session storage (simple dict for now)
interview_sessions: Dict[str, QBDInterview] = {}


class InterviewAnswerRequest(BaseModel):
    answer: str


@app.post("/interview/start")
async def start_interview():
    """Start a new design interview session"""
    interview = QBDInterview()
    greeting = interview.start()

    # Generate session ID
    session_id = str(uuid.uuid4())[:8]
    interview_sessions[session_id] = interview

    await broadcast_log(f"Started design interview: {session_id}", "info")

    return {
        "session_id": session_id,
        "message": greeting,
        "phase": interview.context.phase.value,
        "progress": 0,
        "requirements": {}
    }


@app.post("/interview/{session_id}/answer")
async def process_interview_answer(session_id: str, request: InterviewAnswerRequest):
    """Process an answer in the interview"""
    interview = interview_sessions.get(session_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview session not found")

    # Process the answer
    response = interview.process_input(request.answer)

    # Calculate progress (rough estimate based on phase)
    phase_progress = {
        InterviewPhase.GREETING: 0,
        InterviewPhase.BUILDING_TYPE: 15,
        InterviewPhase.SIZE_SCOPE: 30,
        InterviewPhase.ROOM_REQUIREMENTS: 50,
        InterviewPhase.SPECIAL_FEATURES: 65,
        InterviewPhase.STYLE_PREFERENCES: 80,
        InterviewPhase.REVIEW: 90,
        InterviewPhase.GENERATING: 95,
        InterviewPhase.COMPLETE: 100,
    }
    progress = phase_progress.get(interview.context.phase, 50)

    # Get current requirements
    req = interview.context.requirements
    requirements = {
        "building_type": req.building_type,
        "sqft": req.target_sqft,
        "bedrooms": req.bedrooms,
        "bathrooms": req.bathrooms,
        "garage": req.garage,
        "style": req.style,
    }

    return {
        "session_id": session_id,
        "message": response,
        "phase": interview.context.phase.value,
        "progress": progress,
        "requirements": requirements,
        "is_complete": interview.context.phase == InterviewPhase.COMPLETE
    }


@app.get("/interview/{session_id}/state")
async def get_interview_state(session_id: str):
    """Get current interview state"""
    interview = interview_sessions.get(session_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview session not found")

    req = interview.context.requirements
    return {
        "session_id": session_id,
        "phase": interview.context.phase.value,
        "requirements": {
            "building_type": req.building_type,
            "sqft": req.target_sqft,
            "bedrooms": req.bedrooms,
            "bathrooms": req.bathrooms,
            "garage": req.garage,
            "style": req.style,
            "special_rooms": req.special_rooms,
        },
        "history": interview.context.history
    }


@app.post("/interview/{session_id}/generate")
async def generate_from_interview(session_id: str, creative_mode: bool = False):
    """Generate floor plan from completed interview"""
    interview = interview_sessions.get(session_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview session not found")

    # Get QBD answers from interview
    from qbd_layout_generator import generate_floor_plan_from_qbd, OutputFormat

    answers = interview.context.requirements.to_qbd_answers()

    await broadcast_log(f"Generating floor plan from interview {session_id}", "info")

    try:
        result = generate_floor_plan_from_qbd(
            answers,
            output_format=OutputFormat.ARCHENGINE,
            creative_mode=creative_mode
        )

        if result["success"]:
            await broadcast_log(
                f"Generated {result['summary']['rooms_placed']}/{result['summary']['rooms_requested']} rooms",
                "success"
            )
        else:
            await broadcast_log(f"Generation failed: {result.get('error', 'Unknown')}", "error")

        return result

    except Exception as e:
        await broadcast_log(f"Generation error: {str(e)}", "error")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/interview/{session_id}")
async def end_interview(session_id: str):
    """End and cleanup an interview session"""
    if session_id in interview_sessions:
        del interview_sessions[session_id]
        return {"status": "ended", "session_id": session_id}
    raise HTTPException(status_code=404, detail="Interview session not found")


# =============================================================================
# STATIC UI FILES - Mounted last to not conflict with API routes
# =============================================================================

import os
ui_path = os.path.join(os.path.dirname(__file__), "ui")

# =============================================================================
# UNIFIED WORKFLOW ENDPOINTS (New - Integrates HF + Hybrid + Transparency)
# =============================================================================

try:
    from unified_workflow import (
        get_workflow, 
        process_revit_query, 
        WorkflowMode,
        WorkflowResult
    )
    UNIFIED_WORKFLOW_AVAILABLE = True
except ImportError as e:
    logger.warning(f"Unified workflow not available: {e}")
    UNIFIED_WORKFLOW_AVAILABLE = False


@app.post("/workflow/process")
async def workflow_process(request: Request):
    """
    Process query through unified workflow (HF + Hybrid Matching + Transparency).
    
    Request body:
    {
        "query": "create a 40x30 house",
        "mode": "standard",  // fast, standard, full, debug
        "context": {},
        "revit_state": {}
    }
    """
    if not UNIFIED_WORKFLOW_AVAILABLE:
        raise HTTPException(status_code=503, detail="Unified workflow not available")
    
    try:
        data = await request.json()
        query = data.get("query", "")
        mode = data.get("mode", "standard")
        context = data.get("context", {})
        revit_state = data.get("revit_state", {})
        
        if not query:
            return {"success": False, "error": "No query provided"}
        
        result = await process_revit_query(
            query=query,
            mode=mode,
            context=context,
            revit_state=revit_state
        )
        
        return result
        
    except Exception as e:
        logger.error(f"Workflow process error: {e}")
        return {"success": False, "error": str(e)}


@app.post("/workflow/transparent")
async def workflow_transparent(request: Request):
    """
    Execute with full transparency and optional tool generation.
    
    Returns complete reasoning chain, tool executions, and generated tools.
    """
    if not UNIFIED_WORKFLOW_AVAILABLE:
        raise HTTPException(status_code=503, detail="Unified workflow not available")
    
    try:
        data = await request.json()
        query = data.get("query", "")
        generate_tools = data.get("generate_tools", True)
        enable_reflection = data.get("enable_reflection", True)
        
        if not query:
            return {"success": False, "error": "No query provided"}
        
        workflow = await get_workflow()
        
        result = await workflow.process_query(
            query=query,
            mode=WorkflowMode.FULL,
            context=data.get("context", {}),
            revit_state=data.get("revit_state", {})
        )
        
        return result.to_dict()
        
    except Exception as e:
        logger.error(f"Workflow transparent error: {e}")
        return {"success": False, "error": str(e)}


@app.get("/workflow/stream")
async def workflow_stream(
    query: str,
    mode: str = "standard"
):
    """
    Stream workflow execution in real-time.
    
    Query params:
    - query: User's natural language query
    - mode: fast, standard, full, debug
    
    Returns SSE stream of JSON updates.
    """
    if not UNIFIED_WORKFLOW_AVAILABLE:
        raise HTTPException(status_code=503, detail="Unified workflow not available")
    
    async def event_generator():
        workflow = await get_workflow()
        workflow_mode = WorkflowMode(mode) if mode in [m.value for m in WorkflowMode] else WorkflowMode.STANDARD
        
        async for update in workflow.stream_process(query, workflow_mode):
            yield f"data: {update}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream"
    )


@app.get("/workflow/status")
async def workflow_status():
    """Get unified workflow status and component health."""
    if not UNIFIED_WORKFLOW_AVAILABLE:
        return {
            "available": False,
            "error": "Unified workflow not available"
        }
    
    try:
        workflow = await get_workflow()
        status = workflow.get_status()
        status["available"] = True
        return status
    except Exception as e:
        return {
            "available": False,
            "error": str(e)
        }


@app.get("/workflow/modes")
async def workflow_modes():
    """List available workflow modes and their descriptions."""
    return {
        "modes": [
            {
                "id": "fast",
                "name": "Fast",
                "description": "Keyword matching only, minimal API calls",
                "use_case": "Simple queries, quick responses",
                "features": ["Keyword template matching", "Basic LLM"],
                "api_calls": 1
            },
            {
                "id": "standard",
                "name": "Standard",
                "description": "Hybrid matching with basic transparency",
                "use_case": "Most queries, balanced performance",
                "features": ["Semantic + keyword matching", "Model reasoning", "Self-reflection"],
                "api_calls": 4
            },
            {
                "id": "full",
                "name": "Full",
                "description": "Complete transparency with tool generation",
                "use_case": "Complex queries, debugging, novel tasks",
                "features": ["All standard features", "Dynamic tool generation", "Complete reasoning chain"],
                "api_calls": 8
            },
            {
                "id": "debug",
                "name": "Debug",
                "description": "Maximum detail for troubleshooting",
                "use_case": "Debugging, development",
                "features": ["All features", "Detailed logging", "Alternative approaches"],
                "api_calls": 8
            }
        ]
    }


@app.get("/workflow/thoughts/{query_id}")
async def workflow_thoughts(query_id: str):
    """
    Retrieve thought process for a previous query.
    (Requires query tracking to be implemented)
    """
    # This would retrieve from a cache/database
    return {"error": "Query history not yet implemented"}


# =============================================================================
# LEGACY ENDPOINTS (Maintained for backwards compatibility)
# =============================================================================

@app.get("/")
async def serve_index():
    """Serve the main UI HTML file"""
    index_file = os.path.join(ui_path, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"error": "UI not found"}

# Mount static files directory for assets (CSS, JS, etc.)
if os.path.exists(ui_path):
    app.mount("/static", StaticFiles(directory=ui_path), name="static")

if __name__ == "__main__":
    from logging_config import LOG_DIR
    logger.info("RevitMCP v%s starting on http://localhost:%d", __version__, SERVER_PORT)
    logger.info("Logs: %s", LOG_DIR)
    uvicorn.run(app, host="0.0.0.0", port=SERVER_PORT)