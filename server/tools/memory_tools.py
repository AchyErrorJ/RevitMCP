"""
Memory Tools for LLM
====================
Allows the LLM to explicitly store and retrieve context.
Keeps the main conversation clean while maintaining memory.
"""

from mcp.server.fastmcp import Context
from .registry import mcp, register_tool
import json

# Import memory system
try:
    from llm_memory import get_memory, remember as mem_remember, recall as mem_recall
    MEMORY_AVAILABLE = True
except ImportError:
    MEMORY_AVAILABLE = False


@mcp.tool()
@register_tool
async def remember_context(key: str, value: str, category: str = "fact", ctx: Context = None) -> str:
    """
    Store something in memory for later recall.

    Use this to remember important context without cluttering the conversation.

    Args:
        key: Short identifier (e.g., "building_size", "user_preference")
        value: What to remember (e.g., "40x30 residential", "prefers brick walls")
        category: One of: project, preference, fact, result

    Examples:
        - remember_context("building_type", "2-story residential", "project")
        - remember_context("wall_style", "user prefers brick exterior", "preference")
    """
    if not MEMORY_AVAILABLE:
        return json.dumps({"status": "error", "message": "Memory system not available"})

    try:
        mem_remember(category, key, value)
        return json.dumps({
            "status": "success",
            "message": f"Remembered: {key} = {value}",
            "category": category
        })
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


@mcp.tool()
@register_tool
async def recall_memory(category: str = None, key: str = None, ctx: Context = None) -> str:
    """
    Retrieve stored memories.

    Use this to recall context from previous conversations.

    Args:
        category: Filter by category (project, preference, fact, result) - optional
        key: Search for specific key (partial match) - optional

    Examples:
        - recall_memory("project")  # Get all project context
        - recall_memory(key="wall")  # Find anything about walls
        - recall_memory()  # Get all recent memories
    """
    if not MEMORY_AVAILABLE:
        return json.dumps({"status": "error", "message": "Memory system not available"})

    try:
        memories = mem_recall(category, key, limit=10)

        if not memories:
            return json.dumps({
                "status": "success",
                "message": "No memories found",
                "memories": []
            })

        # Format for easy reading
        formatted = []
        for m in memories:
            formatted.append({
                "category": m["memory_type"],
                "key": m["key"],
                "value": m["value"],
                "updated": m["updated_at"]
            })

        return json.dumps({
            "status": "success",
            "count": len(formatted),
            "memories": formatted
        })
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


@mcp.tool()
@register_tool
async def clear_memory(category: str = None, ctx: Context = None) -> str:
    """
    Clear stored memories.

    Args:
        category: Clear only this category (project, preference, fact, result)
                  If not specified, clears ALL memories.
    """
    if not MEMORY_AVAILABLE:
        return json.dumps({"status": "error", "message": "Memory system not available"})

    try:
        memory = get_memory()
        memory.forget(memory_type=category)

        msg = f"Cleared {category} memories" if category else "Cleared all memories"
        return json.dumps({"status": "success", "message": msg})
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


@mcp.tool()
@register_tool
async def get_context_summary(ctx: Context = None) -> str:
    """
    Get a summary of all stored context.

    Useful to understand what the system remembers about the current project.
    """
    if not MEMORY_AVAILABLE:
        return json.dumps({"status": "error", "message": "Memory system not available"})

    try:
        memory = get_memory()
        context = memory.get_context_for_llm("")

        return json.dumps({
            "status": "success",
            "project": context.get("project", {}),
            "recent_results": context.get("recent_results", []),
            "summary": context.get("memory", "No context stored yet")
        })
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


# Register tools when module loads
def register_memory_tools():
    """Register all memory tools with the MCP server."""
    mcp.tools_map["remember_context"] = remember_context
    mcp.tools_map["recall_memory"] = recall_memory
    mcp.tools_map["clear_memory"] = clear_memory
    mcp.tools_map["get_context_summary"] = get_context_summary
    print("  - memory_tools loaded: 4 tools")


# Auto-register on import
try:
    register_memory_tools()
except:
    pass
