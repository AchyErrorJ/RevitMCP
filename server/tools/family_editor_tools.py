import httpx
import json
from typing import List, Optional, Union, Any
from mcp.server.fastmcp import Context
from .registry import mcp, register_tool

# --- Configuration ---
REVIT_API_URL = "http://localhost:48884/revit_mcp"

# --- Helper Functions ---
async def revit_post(endpoint: str, payload: Any, ctx: Context = None) -> dict:
    """Standard helper to send requests to the C# Revit Server."""
    url = f"{REVIT_API_URL}{endpoint}"
    if not url.endswith("/"):
        url += "/"  # Ensure trailing slash for consistency
        
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(url, json=payload, timeout=60.0)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"status": "error", "message": f"Connection failed to {endpoint}: {str(e)}"}

def format_response(response: Any) -> str:
    if isinstance(response, dict):
        return json.dumps(response, indent=2)
    return str(response)

# --- FAMILY EDITOR TOOLS ---

@mcp.tool()
@register_tool
async def list_family_templates(ctx: Context = None) -> str:
    """
    Lists the available Family Templates (.rft files) installed on the system.
    
    Use this FIRST to find the correct template path before creating a new family.
    """
    # Note: Using POST here because your C# router handles everything via the main handler usually, 
    # but if your C# logic for this is GET, change to client.get(). 
    # Based on your router, it's under the main switch, so POST is safer.
    response = await revit_post("/family/list_templates", {}, ctx)
    return format_response(response)

@mcp.tool()
@register_tool
async def create_new_family_document(
    template_name: str,
    family_name: str,
    category_name: str = "Generic Models",
    ctx: Context = None
) -> str:
    """
    Creates a NEW Family Document (.rfa) from a template.
    
    Args:
        template_name: The file name of the template (e.g., "Metric Generic Model.rft").
                       Use 'list_family_templates' to find this.
        family_name: The name to save the new family as (e.g., "CustomTable").
        category_name: The Revit Category (e.g., "Furniture", "Doors").
    """
    payload = {
        "template_name": template_name,
        "family_name": family_name,
        "category_name": category_name
    }
    response = await revit_post("/family/create_new", payload, ctx)
    return format_response(response)

@mcp.tool()
@register_tool
async def create_family_extrusion(
    points: List[List[float]],
    height: float,
    ctx: Context = None
) -> str:
    """
    Creates a solid Extrusion form inside the current Family Document.
    
    WARNING: This tool ONLY works when a Family Document is active. 
    Do not use in a Project (.rvt).
    
    Args:
        points: List of [x, y, z] defining the 2D profile loop on the Reference Level.
        height: The extrusion height (positive or negative).
    """
    payload = {
        "points": points,
        "height": height
    }
    response = await revit_post("/family/create_extrusion", payload, ctx)
    return format_response(response)

@mcp.tool()
@register_tool
async def load_family_into_project(
    family_name: str,
    ctx: Context = None
) -> str:
    """
    Loads the currently open Family Document into the active Project.
    
    Args:
        family_name: The name of the family to load/overwrite.
    """
    payload = {"family_name": family_name}
    response = await revit_post("/load_family", payload, ctx)
    return format_response(response)

@mcp.tool()
@register_tool
async def create_reference_plane_family(
    start_point: List[float],
    end_point: List[float],
    name: str = "Ref Plane",
    is_strong: bool = False,
    ctx: Context = None
) -> str:
    """
    Creates a Reference Plane inside a Family Document.
    
    Args:
        start_point: [x,y,z]
        end_point: [x,y,z]
        name: Name of the reference (e.g., "Left Offset").
        is_strong: If True, defines the origin or structural reference.
    """
    payload = {
        "start_point": start_point,
        "end_point": end_point,
        "name": name,
        "is_strong": is_strong
    }
    # Matches C# route: /revit_mcp/family/create_ref_plane
    response = await revit_post("/family/create_ref_plane", payload, ctx)
    return format_response(response)
